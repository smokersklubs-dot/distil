"""Private, sequential comparison on a Linux VPS. Not a qualification or a deployment."""
import argparse
import fcntl
import hashlib
import json
import os
import shutil
import statistics
import sys
import tempfile
import time
import uuid
from collections import Counter
from pathlib import Path

from distil_engine.core import canonical, check_text, digest
from scripts.business_feedback import supplement
from scripts.business_model import valid_receipt
from scripts.business_review import REVIEW, review_key, review_prompt
from scripts.business_revision5 import clarification_for, needs_rewrite_for
from scripts.business_schema import schema_for
from scripts.business_text import text_checks
from scripts.check_business_references import check_references
from scripts.qualification_runner_v1 import FIXTURES, ROOT, execute_trial, prompt_for, strict_json
from scripts.qwen_campaign_v10 import PROTOCOL
from scripts.verify_business_reports import (MODEL_FILE, PRIVATE, QUALIFICATION, load_skills,
                                             read_json, require, valid_hash, verify_trial)
from scripts.vps_precheck import ADVICE, check_environment

ROLES = ("qwen", "venus", "muse")
REVISION = 5
N = 84
TOTAL = N * len(ROLES)
FIXTURE_SHA = "b5d22414e00c69457c58409f08f9a40a36a8c45821d52d16b0a93e9f1bf9cbd3"
PLAN_SHA = "3da7d773af44853a34223d8147e54ac2a0478ede1b044ba8fbd6919231fd1e02"


def slot(f):
    return f["skill_id"] + "-" + str(f["trial"])


def prepare():
    fixtures = json.loads(FIXTURES.read_text())
    plan = json.loads((ROOT / "docs/qualification-plan-all.json").read_text())
    refs = check_references(fixtures, plan)
    require(refs["fixtures_sha256"] == FIXTURE_SHA and refs["plan_sha256"] == PLAN_SHA
            and refs["distinct_task_contract_inputs"] == N, "Jeu de situations modifié")
    skills = load_skills(PROTOCOL)
    require(len(skills) == 28 and len(fixtures) == N and
            {(f["skill_id"], f["trial"]) for f in fixtures} ==
            {(sid, t) for sid in skills for t in (1, 2, 3)}, "Couverture incomplète")
    # Bind a resumed run to the complete local evaluation and inference code.
    sources = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
               for folder in ("scripts", "distil_engine") for p in (ROOT / folder).rglob("*.py")}
    policy = {"fixtures": FIXTURE_SHA, "plan": PLAN_SHA, "skills": digest(skills),
              "code": digest(sources), "business_revision": REVISION, "catalogue": PROTOCOL,
              "target": TOTAL, "kind": "local-gguf-comparison-v1"}
    return fixtures, skills, policy


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="wb", delete=False) as stream:
        stream.write((canonical(data) + "\n").encode())
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stream.name, path)


def hashes(folder):
    require(folder.is_dir() and not folder.is_symlink(), "Livrables absents")
    files = {}
    for p in folder.iterdir():
        require(p.is_file() and not p.is_symlink(), "Livrable inattendu")
        files[p.name] = hashlib.sha256(p.read_bytes()).hexdigest()
    return files


def validate_models(models):
    require(set(models) == set(ROLES), "Trois modèles requis")
    for item in models.values():
        require(set(item) == {"sha256", "binary_sha256", "bytes", "files"} and
                valid_hash(item["sha256"]) and valid_hash(item["binary_sha256"]) and
                all(type(item[k]) is int and item[k] > 0 for k in ("bytes", "files")),
                "Empreinte de modèle incomplète")
    require(len({m["sha256"] for m in models.values()}) == 3 and
            len({m["binary_sha256"] for m in models.values()}) == 1, "Poids identiques ou moteur différent")


def manifest(out, policy, models=None):
    target = out / "run.json"
    if not target.exists():
        require(models is not None and not any(out.iterdir()), "Campagne absente ou dossier occupé")
        validate_models(models)
        atomic(target, {"id": uuid.uuid4().hex, "policy": policy, "models": models})
    run = read_json(target)
    require(set(run) == {"id", "policy", "models"} and uuid.UUID(run["id"]).hex == run["id"]
            and run["policy"] == policy, "Révision différente, choisir un nouveau dossier")
    validate_models(run["models"])
    if models is not None:
        require(run["models"] == models, "Changement de modèle, choisir un nouveau dossier")
    return run


def review_revision(run, f):
    revision = run["policy"]["business_revision"]
    require(type(revision) is int and (revision == REVISION or
            (revision in (6, 8) and f["skill_id"] == "data-analytics-tracking") or
            (revision == 7 and f.get("executor") == "backup")),
            "Révision non autorisée pour ce cas")
    return revision


def record(out, run, role, f, skills, model):
    # A row, the local replies and the corresponding files are committed together.
    name = slot(f)
    root = out / role
    root.mkdir(exist_ok=True, mode=0o700)
    require(not root.is_symlink() and not (root / name).exists(), "Essai déjà enregistré")
    answers = []
    first = len(model.calls)

    def invoke(prompt, response_format):
        raw = model(prompt, response_format=response_format)
        invoke.receipt = model.receipt
        answers.append(raw)
        return raw

    with tempfile.TemporaryDirectory(dir=root, prefix=".work-") as directory:
        stage = Path(directory) / "trial"
        folder = stage / "artifacts" / name
        folder.mkdir(parents=True)
        started = time.monotonic_ns()
        row = execute_trial(f, skills[f["skill_id"]], invoke, folder, review_revision(run, f))
        elapsed = time.monotonic_ns() - started
        row.update(qualification=QUALIFICATION, artifact_hashes=hashes(folder))
        evidence = {"run": digest(run), "role": role, "weights": run["models"][role]["sha256"],
                    "calls": model.calls[first:], "wall_ns": elapsed, "row": row}
        atomic(stage / "answers.json", answers)
        atomic(stage / "receipt.json", evidence)
        verify_record(stage, run, role, f, skills)
        stage.rename(root / name)
    return evidence


def verify_record(stage, run, role, f, skills):
    require(not stage.is_symlink() and not stage.parent.is_symlink() and
            {p.name for p in stage.iterdir()} == {"answers.json", "receipt.json", "artifacts"},
            "Dossier d’essai invalide")
    entry = read_json(stage / "receipt.json")
    require(set(entry) == {"run", "role", "weights", "calls", "wall_ns", "row"}
            and entry["run"] == digest(run) and entry["role"] == role
            and entry["weights"] == run["models"][role]["sha256"]
            and type(entry["wall_ns"]) is int and entry["wall_ns"] > 0, "Provenance incohérente")
    row, calls = entry["row"], entry["calls"]
    answers = read_json(stage / "answers.json")
    artifacts = stage / "artifacts"
    folder = artifacts / slot(f)
    require(not artifacts.is_symlink() and list(artifacts.iterdir()) == [folder]
            and hashes(folder) == row["artifact_hashes"], "Fichiers modifiés")
    revision = review_revision(run, f)
    passed = verify_trial(row, f, artifacts, skills, revision)
    require(type(calls) is list and type(answers) is list and len(calls) == len(answers) <= 2,
            "Nombre de réponses incohérent")
    expected = prompt_for(skills[f["skill_id"]], f, revision)
    schema = digest(schema_for(f))
    key = review_key(f)
    for i, (call, raw) in enumerate(zip(calls, answers)):
        if i:
            draft = strict_json(check_text(answers[0], 100_000))
            require(key in REVIEW and needs_rewrite_for(revision, key, f["input"], draft)
                    and row.get("revision_action") == "rewrite" and row["draft_hash"] == digest(draft)
                    and row["draft_inference"] == calls[0]["receipt"], "Relecture non justifiée")
            expected = (review_prompt(f, draft) + supplement(key, f["input"], draft)
                        + clarification_for(revision, key, f["input"], draft))
            require(digest(expected) == row["review_prompt_hash"], "Relecture différente")
        require(valid_receipt(call["receipt"]) and call == {
            "receipt": call["receipt"], "prompt_hash": digest(expected),
            "schema_hash": schema, "raw_hash": digest(raw)}, "Reçu de génération invalide")
    if row["model_completed"]:
        require(len(calls) == 1 + (row.get("revision_action") == "rewrite")
                and calls[-1]["receipt"] == row["inference"], "Inférence absente")
    if "output_hash" in row:
        require(bool(answers), "Réponse source absente")
        output = strict_json(check_text(answers[-1], 100_000))
        require(digest(output) == row["output_hash"], "Sortie sans rapport avec la réponse")
        if row.get("revision_action") == "retain":
            require(not needs_rewrite_for(revision, key, f["input"], output), "Relecture obligatoire")
    if passed and f.get("executor") in PRIVATE:
        field = "draft" if f["executor"] == "copy" else "message"
        text = check_text(output[field], 1800)
        require(digest(read_json(folder / MODEL_FILE)) == digest(output) and
                {k: v for k, v in output.items() if k != field} == f["expected"] and
                (folder / "draft.txt").read_bytes() == (text + "\n").encode() and
                len(text) > 15 and all(text_checks(f, output).values()), "Brouillon privé incohérent")
    return entry, passed


def compare(out, run, fixtures, skills, *, superseded=frozenset()):
    results = {}
    for role in ROLES:
        root = out / role
        allowed = {slot(f) for f in fixtures}
        require(not root.is_symlink(), "Répertoire modèle invalide")
        if root.exists():
            require(all(p.name in allowed or p.name.startswith(".work-") for p in root.iterdir()),
                    "Essai supplémentaire ou mal classé")
        rows, calls, failures, durations = [], [], [], []
        by_skill = Counter()
        for f in fixtures:
            stage = root / slot(f)
            if not stage.exists() and not stage.is_symlink():
                continue
            entry, passed = verify_record(stage, run, role, f, skills)
            if f["skill_id"] in superseded:
                # Verify the original before excluding the whole revised skill.
                continue
            row = entry["row"]
            rows.append(row)
            durations.append(entry["wall_ns"])
            calls.extend(c["receipt"] for c in entry["calls"])
            if passed:
                by_skill[f["skill_id"]] += 1
            else:
                failures.append({"slot": slot(f), "error": row.get("error", "checks"),
                                 "fields": row.get("mismatched_paths", []),
                                 "failed_checks": sorted(k for k, ok in row["checks"].items() if not ok)})
        results[role] = {
            "weights": run["models"][role]["sha256"], "verified_records": len(rows),
            "completed": sum(r["model_completed"] for r in rows), "calls_completed": len(calls),
            "passed": sum(by_skill.values()), "missing": N - len(rows), "failed": failures,
            "skills_3_of_3": sum(n == 3 for n in by_skill.values()),
            "skill_passes": {sid: by_skill[sid] for sid in sorted(skills)},
            "generated_tokens": sum(c["eval_count"] for c in calls),
            "median_trial_seconds": round(statistics.median(durations) / 1e9, 3) if durations else None,
            "elapsed_trial_seconds": round(sum(durations) / 1e9, 3),
        }
    return {"run": run["id"], "policy": run["policy"], "models": results, "fully_qualified": 0,
            "all_automated_checks_passed": all(r["passed"] == N and r["skills_3_of_3"] == 28
                                                for r in results.values())}


def campaign(out, paths, binary, verify=False):
    from scripts.vps_server import ModelUnavailable, identify, serve
    fixtures, skills, policy = prepare()
    if not verify:
        out.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not out.is_symlink() and out.is_dir() and out.stat().st_mode & 0o077 == 0,
            "Utiliser un dossier privé accessible à son propriétaire uniquement")
    # A directory lock avoids writing a PID file or taking a lock on a model file.
    fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run = manifest(out, policy, None if verify else identify(paths, binary))
        summary = compare(out, run, fixtures, skills)
        if not verify:
            atomic(out / "comparison.json", summary)
            for role in ROLES:
                pending = [f for f in fixtures if not (out / role / slot(f)).exists()]
                if not pending:
                    continue
                try:
                    with serve(role, paths[role], binary, run["models"][role]) as model:
                        for f in pending:
                            result = record(out, run, role, f, skills, model)
                            row = result["row"]
                            print(role, slot(f), row["status"], row.get("error", ""), flush=True)
                            # Avoid piling up requests after transport errors or server failure.
                            if row.get("error") == "inference_error":
                                break
                except ModelUnavailable as error:
                    # Only startup/resource failures are scoped to one model.
                    print(role, str(error), file=sys.stderr, flush=True)
                summary = compare(out, run, fixtures, skills)
                atomic(out / "comparison.json", summary)
        return summary
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "run", "verify"))
    parser.add_argument("--out", type=Path, default=Path("private/vps-252"))
    parser.add_argument("--binary", type=Path)
    for role in ROLES:
        parser.add_argument("--" + role, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.action == "plan":
        fixtures, skills, policy = prepare()
        print(canonical(dict(policy, skills_count=len(skills), cases_per_model=len(fixtures),
                             models=ROLES, performed=0)))
        return 0
    paths = {role: getattr(args, role) for role in ROLES}
    if args.action == "run":
        failed = [k for k, ok in check_environment(args.out).items() if not ok]
        for name in failed:
            print(name, ADVICE[name], file=sys.stderr)
        if failed:
            return 2
        if not args.binary:
            args.binary = shutil.which("llama-server")
        if not args.binary or not all(paths.values()):
            parser.error("Indiquer le moteur local et les trois fichiers GGUF")
        args.binary = Path(args.binary)
    summary = campaign(args.out, paths, args.binary, args.action == "verify")
    print(canonical(summary))
    return 0 if summary["all_automated_checks_passed"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, RuntimeError) as exc:
        # Never include the contents of a model reply, host configuration or key.
        print("Campagne interrompue.", type(exc).__name__, file=sys.stderr)
        raise SystemExit(2)

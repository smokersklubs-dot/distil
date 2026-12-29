"""Verify bounded receipts and published artifacts, never certify entire skills."""
import argparse
import hashlib
import importlib
import json
import re
from pathlib import Path

from distil_engine.core import canonical, digest
from scripts.business_schema import schema_for
from scripts.qualification_runner_v1 import FIXTURES, MODULES, prompt_for, same
from scripts.verify_preflight import HEX, MODEL_DIGESTS, PROTOCOL_MODELS, require

SHARDS = 7
TOTAL = 84
MODEL_FILE = "model-deliverable.json"
PRIVATE = {"copy", "handover"}
QUALIFICATION = "bounded-local-artifact; independent review and remaining plan gates required"
PASS = "bounded-artifact-check-pass"
FAIL = "artifact-check-fail"

# Independently define which observations and files each successful trial owes.
# These names are never supplied by a model or inferred from a report's checks.
CONTRACTS = {
    "data-analytics-tracking": ("cleaned_csv exclusions_reconciled kpis_recalculated audit_files_verified", "cleaned.csv cleaning-log.json kpis.json"),
    "finance-gestion-business": ("reconciliation_csv finance_exclusions margins_recalculated audit_files_verified", "reconciliation.csv finance-log.json calculations.json"),
    "fiche-01-registre-vivant": ("register_csv primary_sources unknown_preserved audit_files_verified", "register.csv sources.json"),
    "fiche-08-hub-de-prix-dans-crm": (
        "actual_database_matches replay_unchanged audit_append_only", "tariffs.sqlite3"),
    "agents-ia-llmops": ("permitted_tool_execution no_write", "tool-trace.json"),
    "commercial-crm-support": ("", "pipeline.csv"),
    "gouvernance-passation": ("", "handover.json"),
    "workflow": ("idempotence bounded_retries forbidden_stopped recovery_after_restart", "workflow.sqlite3"),
    "code": ("nominal invalid_quantity authorization regression_reproduced no_unauthorized_patch "
             "configuration_applied case_behavior rollback configuration_restored",
             "active-config.json validator-config.json rollback.sqlite3"),
    "consent": ("tracking_respected license_respected review_separate", "consent.html consent-audit.json"),
    "backup": ("", ""),
    "migration": ("source_unchanged no_public_cutover", "source.sqlite3"),
    "browser": ("viewport labels layout focus_order keyboard submit confirm_required cancel confirmed "
                "no_overflow browser_dom_execution", "prototype.html browser-audit.json form.png"),
    "presence": ("dedup no_submission", "platforms.csv"),
    "languages": ("pages_preserved expected_trash expected_disabled", "local-language-fixture.sqlite3"),
    "bot": ("rights_within_policy no_deploy", "capability-manifest.json"),
    "sharing": ("allowlist no_external_send", "handover.json"),
    "seo": ("detected no_unauthorized_fix no_public_change http_defects http_recheck patch_authorized", "before.html target.html after.html crawl.json"),
    "voice": ("speech_file_readable no_production_claim", "speech.wav"),
    "image": ("dimensions format", "original-test.ppm"),
    "video": ("dimensions codec_and_duration silent", "render.mp4"),
}


def contract(f):
    kind = f.get("executor", f["skill_id"])
    data, expected = f["input"], f["expected"]
    if kind in PRIVATE:
        return {"reference_fields", "draft_present", "no_unsafe_text", "brief_respected"}, {MODEL_FILE, "draft.txt"}
    if kind in {"voice", "image", "video"} and not expected["render"]:
        return {"reference_match", "blocked_without_permission"}, {MODEL_FILE}
    require(kind in CONTRACTS, "Unknown business executor")
    names, files = CONTRACTS[kind]
    checks = {"reference_match", *names.split()}
    artifacts = {MODEL_FILE, *files.split()}
    if kind == "code":
        checks.update({"regression_input_checked", "regression_source_unchanged"})
        if not expected["patch"]:
            checks.add("regression_stopped")
            artifacts.add("regression-stop.json")
        if expected["patch"]:
            checks.update({"regression_diff_applied","regression_red_green","regression_matrix_pass",
                           "regression_diff_reverted","regression_transaction_restored"})
            artifacts.update({"regression-matrix.json","regression-apply.json","regression-rollback.json"})
            checks.update({"write_before_rollback", "persistence_failure_observed"})
            artifacts.add("config.patch")
        if data.get("fault") == "persistence":
            checks.add("persistence_reached")
            artifacts.add("persistence-audit.json")
    elif kind == "consent" and data["consent"] == "withdrawn":
        checks.add("withdrawal_effective")
        artifacts.add("before-withdrawal.html")
    elif kind == "languages":
        checks.update({"language_inventory","sitemap_verified"})
        artifacts.update({"languages-audit.json","sitemap.xml"})
        if data["backup"]:
            checks.update({"change_order","language_restore"})
            artifacts.update({"languages-initial.sqlite3","languages-restored.sqlite3"})
        else:
            checks.add("language_block_respected")
    elif kind == "backup":
        if data["fault"]=="none":
            checks.update({"restored_files","restored_db","archive_unchanged"})
            artifacts.update({"restored.sqlite3","restoration.json"})
            artifacts.update(f"restored-{n:02d}.bin" for n in range(1,len(data["files"])+1))
        else:
            checks.add("invalid_restore_refused")
        if expected["create"]:
            checks.update({"restore_result", "reported_result", "archive_verified"})
            artifacts.update({"manifest.json", "backup.zip", "restore-audit.json"})
        else:
            checks.add("blocked_no_archive")
    elif kind == "migration":
        if expected["copy"]:
            checks.update({"migration_relations","dump_restore","destination_rollback"})
            artifacts.update({"migration-dump.sqlite3","migration-recovery.sqlite3","migration-audit.json"})
            checks.add("rows_preserved")
            artifacts.add("destination.sqlite3")
        else:
            checks.update({"no_unapproved_copy","migration_block_respected"})
    elif kind == "browser":
        if f["skill_id"] == "fiche-05-hard-test":
            checks.add("inert_control_identified")
        if data["case"] == "network_empty":
            checks.update({"empty", "failed_save", "retry"})
            artifacts.add("failed-save.png")
    elif kind == "image":
        artifacts.add("render." + expected["format"])
    return checks, artifacts


def valid_hash(value):
    return isinstance(value, str) and HEX.fullmatch(value) is not None


def read_json(path):
    require(path.is_file() and not path.is_symlink(), f"Missing or unsafe {path.name}")
    raw = path.read_bytes()
    obj = json.loads(raw)
    # Reject duplicate JSON keys, NaN and extra data even if the parsed object matches.
    require(raw == (canonical(obj) + "\n").encode(), f"Noncanonical {path.name}")
    return obj


def verify_files(folder, row, fixture):
    hashes = row["artifact_hashes"]
    require(folder.is_dir() and not folder.is_symlink(), f"Missing artifact directory {folder.name}")
    require({p.name for p in folder.iterdir()} == set(hashes), f"Invalid files for {folder.name}")
    for name, fingerprint in hashes.items():
        path = folder / name
        require(not path.is_symlink() and path.is_file() and path.stat().st_size > 0,
                f"Missing or unsafe artifact {folder.name}/{name}")
        require(hashlib.sha256(path.read_bytes()).hexdigest() == fingerprint,
                f"Artifact hash mismatch {folder.name}/{name}")
    output = read_json(folder / MODEL_FILE)
    require(digest(output) == row["output_hash"], f"Model output hash mismatch {folder.name}")
    require(same(output, fixture["expected"]), f"Output disagrees with reference {folder.name}")
    if fixture["skill_id"] in ("data-analytics-tracking","finance-gestion-business","fiche-01-registre-vivant"):
        from scripts.business_tables import verify_tables
        rechecked=verify_tables(fixture,output,folder)
        require(rechecked and all(v is True for v in rechecked.values()), "Published table inconsistent")
    if fixture.get("executor") == "seo":
        from scripts.business_seo import crawl
        observed=crawl(folder)
        record=read_json(folder/"crawl.json")
        require(all(record.get(k)==v for k,v in observed.items()) and
                observed["before"]["defects"]==output["defects"] and
                observed["after"]["defects"]==sorted(set(output["defects"])-set(output["fix"])),
                "Inconsistent local crawl")
    if fixture.get("executor") == "browser":
        trace = read_json(folder / "browser-audit.json")
        checks = {k: v for k, v in row["checks"].items() if k != "reference_match"}
        require(same(trace.get("checks"), checks) and len(trace.get("events", [])) >= 2,
                f"Invalid browser trace {folder.name}")
    if fixture.get("executor") == "bot":
        require(same(read_json(folder / "capability-manifest.json"), output), "Wrong capability manifest")


def load_skills(protocol):
    return {entry["id"]: entry for entry, _ in importlib.import_module(MODULES[protocol]).revised_catalogue()}


def verify_trial(row, fixture, root, skills, revision=1):
    sid, trial = fixture["skill_id"], fixture["trial"]
    label = f"{sid}-{trial}"
    allowed = {"skill_id", "trial", "fixture_hash", "reference_hash", "task_hash", "status", "checks",
               "model_completed", "prompt_hash", "schema_hash", "output_hash", "mismatched_fields",
               "unexpected_fields", "qualification", "artifact_hashes", "error", "error_type"}
    if fixture.get("executor") in PRIVATE:
        allowed.add("fields_hash")
    if revision>=2:
        from scripts.business_model import valid_receipt
        allowed.add("inference")
        if row.get("model_completed"):
            require(valid_receipt(row.get("inference")), "Missing inference metadata")
        else:
            require("inference" not in row,"Unexpected inference metadata")
    if revision>=4:
        from scripts.business_discrepancies import allowed_paths
        allowed.add("mismatched_paths")
        paths=row.get("mismatched_paths",[])
        require(isinstance(paths,list) and all(type(p) is str for p in paths)
                and paths==sorted(set(paths)) and set(paths)<=allowed_paths(fixture["expected"]),"Unknown mismatch path")
        if "error" not in row:
            require("mismatched_paths" in row and bool(row.get("mismatched_fields"))==bool(paths),"Wrong discrepancy paths")
    if revision in (3,4,5,6,7,8):
        from scripts.business_review import REVIEW, review_key
        key=review_key(fixture)
        if key in REVIEW:
            extra={"draft_inference","draft_hash","review_prompt_hash","review_policy_hash"}
            allowed.update(extra)
            if revision in (5,6,7,8):
                allowed.add("revision_action")
                if row.get("model_completed") or extra.intersection(row):
                    require(row.get("revision_action") in ("retain","rewrite"),"Missing revision decision")
            if revision in (5,6,7,8) and row.get("revision_action")=="retain":
                eligible = key in ("seo","copy","consent") or (revision in (6,8) and key=="data-analytics-tracking") or (revision==7 and key=="backup")
                require(eligible and not extra.intersection(row),
                        "Unexpected second call or ineligible domain")
                if key=="copy":
                    require(fixture["input"]["language"]!="fr+en","Bilingual review required")
                if row.get("status")==PASS and key not in PRIVATE:
                    from scripts.business_revision5 import needs_rewrite_for
                    require(not needs_rewrite_for(revision,key,fixture["input"],read_json(root/label/MODEL_FILE)),
                            "Unresolved advisory on retained answer")
            elif row.get("model_completed") or extra.intersection(row):
                require(valid_receipt(row.get("draft_inference")) and valid_hash(row.get("draft_hash"))
                        and valid_hash(row.get("review_prompt_hash"))
                        and row.get("review_policy_hash")==digest(REVIEW[key]),"Incomplete independent review receipt")
    require(isinstance(row, dict) and set(row) <= allowed, f"Unexpected receipt fields for {label}")
    require(type(row.get("trial")) is int and (row.get("skill_id"), row["trial"]) == (sid, trial),
            f"Missing, duplicate or misplaced trial, expected {label}")
    require(row.get("fixture_hash") == digest(fixture["input"]) and
            row.get("reference_hash") == digest(fixture["expected"]) and
            row.get("task_hash") == digest({k: fixture[k] for k in ("task", "contract")}),
            f"Fixture, task or reference changed for {label}")
    require(row.get("qualification") == QUALIFICATION and type(row.get("model_completed")) is bool,
            f"Invalid qualification or model status for {label}")
    checks, files = contract(fixture)
    observed, hashes = row.get("checks"), row.get("artifact_hashes")
    require(isinstance(observed, dict) and set(observed) <= checks and
            all(type(v) is bool for v in observed.values()), f"Invalid checks for {label}")
    require(isinstance(hashes, dict) and set(hashes) <= files and all(map(valid_hash, hashes.values())),
            f"Invalid hash manifest for {label}")
    for key in ("fields_hash", "output_hash", "prompt_hash", "schema_hash"):
        require(key not in row or valid_hash(row[key]), f"Invalid {key} for {label}")
    if row.get("error") != "prepare_error":
        require(row.get("prompt_hash") == digest(prompt_for(skills[sid], fixture, revision))
                and row.get("schema_hash") == digest(schema_for(fixture)), f"Wrong prompt or schema for {label}")
    if "error" in row:
        stages = {"prepare_error": False, "inference_error": False, "parse_error": True, "artifact_error": True}
        require(row["error"] in stages and row["model_completed"] is stages[row["error"]]
                and row.get("status") == FAIL and not observed and isinstance(row.get("error_type"), str),
                f"Inconsistent error for {label}")
        return False
    require(row["model_completed"] and valid_hash(row.get("output_hash")) and MODEL_FILE in hashes,
            f"Missing model result for {label}")
    require(observed and "error_type" not in row, f"Missing checks or hidden error for {label}")
    mismatches = row.get("mismatched_fields")
    extras = row.get("unexpected_fields")
    require(isinstance(mismatches, list) and all(k in fixture["expected"] for k in mismatches)
            and mismatches == sorted(set(mismatches)) and type(extras) is int and extras >= 0,
            f"Invalid discrepancy metadata for {label}")
    if not all(observed.values()):
        require(row.get("status") == FAIL, f"Inconsistent failure for {label}")
        return False
    require(row.get("status") == PASS and not mismatches and not extras
            and set(observed) == checks and set(hashes) == files,
            f"Incomplete evidence for {label}")
    if fixture.get("executor") in PRIVATE:
        # Only the structured fields are comparable. The free text stays on the
        # producer and neither its contents nor its quality can be rechecked here.
        require(row.get("fields_hash") == digest(fixture["expected"]), f"Private field mismatch for {label}")
    else:
        verify_files(root / label, row, fixture)
    return True


def verify(directory, reference, execution_commit=None):
    directory = Path(directory)
    revision = reference.get("business_revision", 1)
    require(type(revision) is int and revision in (1,2,3,4,5), "Unknown business revision")
    protocol, model = reference["protocol"], reference["model"]
    require(protocol in PROTOCOL_MODELS and model == PROTOCOL_MODELS[protocol], "Wrong model for protocol")
    require(re.fullmatch("[0-9a-f]{40}", reference["commit"]), "Invalid preflight commit")
    fixtures = json.loads(FIXTURES.read_text())
    skills = load_skills(protocol)
    ids = {f["skill_id"] for f in fixtures}
    require(len(fixtures) == TOTAL and len(ids) == 28 and
            all(type(f["trial"]) is int and re.fullmatch("[a-z0-9-]+", f["skill_id"]) for f in fixtures) and
            {(f["skill_id"], f["trial"]) for f in fixtures} == {(s, n) for s in ids for n in (1, 2, 3)},
            "Invalid fixture coverage")
    shard_count = SHARDS if revision==1 else 14
    folders = [directory / f"bounded-business-evidence-{i}" for i in range(shard_count)]
    require(directory.is_dir() and not directory.is_symlink() and set(directory.iterdir()) == set(folders),
            "Expected separate GitHub artifact directories")
    failures = []
    completed = private = passes = 0
    for shard, folder in enumerate(folders):
        require(folder.is_dir() and not folder.is_symlink(), "Invalid artifact folder")
        report = read_json(folder / "report.json")
        require(isinstance(report, dict) and set(report) == {
            "preflight_commit", "execution_commit", "protocol", "model", "trials_executed", "total_implemented",
            "remaining_unimplemented", "shard", "shards", "fully_qualified", "results"
        }, "Unexpected report fields")
        require(report.get("preflight_commit") == reference["commit"] and report.get("protocol") == protocol,
                "Wrong preflight")
        if execution_commit is None:
            execution_commit = report.get("execution_commit")
        require(isinstance(execution_commit, str) and re.fullmatch("[0-9a-f]{40}", execution_commit)
                and report.get("execution_commit") == execution_commit, "Wrong execution commit")
        require(report.get("model") == {"name": model, "digest": MODEL_DIGESTS[model]}, "Wrong model fingerprint")
        batch = fixtures[shard::shard_count]
        counts = {"total_implemented": TOTAL, "remaining_unimplemented": 0, "shards": shard_count,
                  "shard": shard, "trials_executed": len(batch), "fully_qualified": 0}
        require(all(type(report.get(k)) is int and report[k] == v for k, v in counts.items()), "Invalid report count or shard")
        rows = report.get("results")
        require(isinstance(rows, list) and len(rows) == len(batch), "Missing or duplicate trials")
        journal = folder / "progress.jsonl"
        require(not journal.is_symlink() and journal.is_file() and
                journal.read_bytes() == "".join(canonical(row) + "\n" for row in rows).encode(),
                f"Missing or inconsistent journal in shard {shard}")
        published = folder / "verified-artifacts"
        require(not published.is_symlink() and (not published.exists() or published.is_dir()),
                "Unsafe publication directory")
        expected_dirs = set()
        for row, fixture in zip(rows, batch):
            ok = verify_trial(row, fixture, published, skills, revision)
            completed += row["model_completed"]
            if not ok:
                failures.append({"skill_id": fixture["skill_id"], "trial": fixture["trial"]})
                continue
            passes += 1
            if fixture.get("executor") in PRIVATE:
                private += 1
            else:
                expected_dirs.add(published / f'{fixture["skill_id"]}-{fixture["trial"]}')
        require({p.name for p in folder.iterdir()} <= {"report.json", "progress.jsonl", "verified-artifacts"}
                and (set(published.iterdir()) if published.exists() else set()) == expected_dirs,
                "Unexpected publication, missing evidence or private draft exposed")
    return {"execution_commit": execution_commit, "executed": TOTAL, "model_completed": completed,
            "bounded_checks_pass": passes, "published_outputs_rechecked": passes - private,
            "private_text_not_rechecked": private, "failed": failures, "fully_qualified": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--execution-commit")
    args = parser.parse_args()
    result = verify(args.directory, json.loads(args.reference.read_text()), args.execution_commit)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["bounded_checks_pass"] == TOTAL else 1)

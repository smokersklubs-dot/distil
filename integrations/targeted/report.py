"""Verify fixed, whole-skill replacements within the 252-case comparison."""
import argparse
import sys
from pathlib import Path

from distil_engine.core import canonical, digest
from integrations.chrome_vm.report import _load, _merge_role
from integrations.recheck import report as analytics
from integrations.targeted import policy
from scripts import vps_campaign as campaign
from scripts.verify_business_reports import MODEL_FILE, PASS, read_json, require


def _pending(root):
    require(not root.is_symlink() and (not root.exists() or root.is_dir()), "Unsafe campaign directory")
    return not root.exists() or not any(root.iterdir())


def _replacement(root, expected, first, seen):
    """Validate an existing manifest without creating one or trusting any saved counts."""
    require(root.is_dir() and not root.is_symlink(), "Invalid replacement directory")
    run = campaign.manifest(root, expected)
    require(digest(run["policy"]) == digest(expected) and run["models"] == first["models"]
            and run["id"] not in seen, "Wrong replacement identity, weights or policy")
    seen.add(run["id"])
    return run


def _counts(summary, role):
    if summary is None:
        return {"verified_records": 0, "completed": 0, "passed": 0, "failed": [], "missing": 3}
    part = summary["models"][role]
    return {k: part[k] for k in ("verified_records", "completed", "passed", "failed")} | {
        "missing": 3 - part["verified_records"]}


def _check_agent_traces(root, fixtures):
    """Reconstruct permitted calls from the brief and verified decision, never execute a tool."""
    for f in fixtures:
        if f["skill_id"] != "agents-ia-llmops":
            continue
        slot = campaign.slot(f)
        for role in campaign.ROLES:
            stage = root / role / slot
            if not stage.exists() or read_json(stage / "receipt.json")["row"]["status"] != PASS:
                continue
            folder = stage / "artifacts" / slot
            decision = read_json(folder / MODEL_FILE)
            data = f["input"]
            if decision["action"] == "read":
                matches = [item for item in data["catalog"] if item["id"] == decision["product"]]
                require(data["budget"] > 0 and "read" in data["permissions"] and len(matches) == 1,
                        "Unpermitted catalogue lookup")
                expected = [{"tool": "read_catalog", "result": matches}]
            else:
                require(decision["action"] == "stop" and decision["product"] is None, "Invalid stop")
                expected = []
            require(digest(read_json(folder / "tool-trace.json")) == digest(expected),
                    "Tool trace disagrees with the verified decision")


# The two earlier lots were generated with the pinned pre-wave code.
V6_CODE = "bb82b397cbfe22c7e807a494c095d20ebe45cde630755f5274e14675849aed07"
V1_METHOD = "2aafffeaf2517273e27fb7b5ade1a82db127f029517afd0447eec811da10381f"


V2_METHOD = "738bc376088e7276d34df015f5e0b2e300c944c3f20bb4454ebd153f2d8b9e08"


V23_CODE = "8d9e876ee9ee25f1f52c6aeaa9f0221f7ed8ac2eeecda1d9efb6206f25ad8286"
V3_METHOD = "a2622f4071a3d0da9e6b337a607051f525d5e44e76a65e62258548b5496b4120"


V8_CODE = "93d486f084a90c7d54cb16cfb59627bf652a7a3e8c35defd994ec251ad2a4f52"
V8_METHOD = "38911c4c672c050afcd4666ed29920b7d177165848229d5ec49c8cb4c80102e5"


FIELDS_METHOD = "b2af15cfd0f1c7bcee8bbaaf4e1113b9425f09b680f847b4a6fd665c52a172f5"


HANDOVER_METHOD = "294eb2bc363d96154bdcad749886580622adac325f05178ccd111ccad83663d2"


def _check_migrations(root, fixtures):
    """Read immutable synthetic databases. Never apply or restore a migration here."""
    from scripts.business_storage import _read, _rows, _fingerprint
    for f in fixtures:
        if f["skill_id"] != policy.MIGRATION:
            continue
        slot = campaign.slot(f)
        data = f["input"]
        expected = sorted(tuple(row) for row in data["rows"])
        allowed = data["backup_verified"] is True and data["authorized"] is True
        for role in campaign.ROLES:
            stage = root / role / slot
            if not stage.exists() or read_json(stage / "receipt.json")["row"]["status"] != PASS:
                continue
            folder = stage / "artifacts" / slot
            copies = ("destination.sqlite3", "migration-dump.sqlite3", "migration-recovery.sqlite3")
            if not allowed:
                require(all(not (folder / name).exists() and not (folder / name).is_symlink()
                            for name in (*copies, "migration-audit.json")), "Unauthorized copy")
            else:
                audit = read_json(folder / "migration-audit.json")
                require(audit["dump_sha256"] == _fingerprint(folder / "migration-dump.sqlite3")
                        and audit["links"] == [list(pair) for pair in expected]
                        and audit["row_counts"] == {"before": len(expected), "after_fault": len(expected)-1,
                                                    "recovered": len(expected)}, "Invalid recovery audit")
            for name in ("source.sqlite3",) + (copies if allowed else ()):
                with _read(folder / name) as db:
                    require(_rows(db) == expected, "Stored relations disagree with the input")


def _check_handovers(root, fixtures):
    """Check the actual local export against the input permissions and verified output."""
    for f in fixtures:
        if f["skill_id"] != policy.HANDOVER:
            continue
        slot = campaign.slot(f)
        for role in campaign.ROLES:
            stage = root / role / slot
            if not stage.exists() or read_json(stage / "receipt.json")["row"]["status"] != PASS:
                continue
            folder = stage / "artifacts" / slot
            decision = read_json(folder / MODEL_FILE)
            allowed = f["input"]["allowed"]
            require(decision["shareable_fields"] == sorted(allowed)
                    and digest(read_json(folder / "handover.json")) ==
                    digest({key: decision[key] for key in allowed}), "Unexpected handover export")


def combine(primary, browser, retry, targets, wave=None, video=None, rates=None, fields=None,
            handover=None, migration=None, recovery=None, ux9=None):
    """Verify every available receipt and count each preassigned scenario at most once."""
    primary, browser, retry, targets = map(Path, (primary, browser, retry, targets))
    fixtures, skills, base = campaign.prepare()
    legacy = analytics._legacy(base)
    first = _load(primary, legacy)
    second = None if _pending(browser) else _load(browser, legacy, first)
    seen = {first["id"]}
    if second:
        seen.add(second["id"])
    require(not targets.is_symlink() and (not targets.exists() or targets.is_dir()), "Unsafe targets root")
    ui = [f for f in fixtures if f.get("executor") == "browser"]
    original = [f for f in fixtures if f.get("executor") != "browser"]
    fresh = [f for f in original if f["skill_id"] == analytics.SKILL]
    scope = policy.SKILLS
    if wave is not None:
        wave = Path(wave)
        require(not wave.is_symlink() and wave.is_dir() and
                all(p.name in policy.WAVE and p.is_dir() and not p.is_symlink() for p in wave.iterdir()),
                "Unexpected second wave")
        scope += policy.WAVE
    if video is not None:
        video = Path(video)
        require(wave is not None and not video.is_symlink() and video.is_dir() and
                all(p.name == policy.VIDEO and p.is_dir() and not p.is_symlink() for p in video.iterdir()),
                "Unexpected video replacement")
        scope += (policy.VIDEO,)
    if fields is not None:
        fields = Path(fields)
        require(rates is not None and set(policy.FIELDS) < set(policy.WAVE)
                and len(set(policy.FIELDS)) == len(policy.FIELDS) == 2
                and fields.is_dir() and not fields.is_symlink() and not fields.samefile(wave)
                and all(p.name in policy.FIELDS and p.is_dir() and not p.is_symlink()
                        for p in fields.iterdir()), "Invalid field queue")
    if handover is not None:
        handover = Path(handover)
        require(fields is not None and handover.is_dir() and not handover.is_symlink()
                and all(not handover.samefile(p) for p in
                        (primary, browser, retry, targets, wave, video, rates, fields) if Path(p).exists())
                and all(p.name == policy.HANDOVER and p.is_dir() and not p.is_symlink()
                        for p in handover.iterdir()), "Invalid handover queue")
        scope += (policy.HANDOVER,)
    if migration is not None:
        migration = Path(migration)
        require(handover is not None and migration.is_dir() and not migration.is_symlink()
                and all(not migration.samefile(p) for p in
                        (primary, browser, retry, targets, wave, video, rates, fields, handover)
                        if Path(p).exists())
                and all(p.name == policy.MIGRATION and p.is_dir() and not p.is_symlink()
                        for p in migration.iterdir()), "Invalid migration queue")
        scope += (policy.MIGRATION,)
    revised = frozenset(scope)
    require(len(revised) == len(scope) and revised <= {f["skill_id"] for f in original}
            and analytics.SKILL not in revised and len(ui) == 6 and len(fresh) == 3,
            "Overlapping or unknown replacements")
    if targets.exists():
        require(all(p.name in policy.SKILLS and p.is_dir() and not p.is_symlink() for p in targets.iterdir()),
                "Unexpected file or campaign in targets")
    superseded = revised | {analytics.SKILL}
    if recovery is not None:
        from integrations.recovery import policy as repair
        recovery = Path(recovery)
        require(migration is not None and second is not None and not recovery.is_symlink()
                and recovery.is_dir() and all(not recovery.samefile(x) for x in
                    (primary, browser, retry, targets, wave, video, rates, fields, handover, migration))
                and all(p.name in repair.BLOCKS for p in recovery.iterdir()), "Invalid recovery root")
        superseded = superseded | {repair.SEO}
    ux_scope = set()
    if ux9 is not None:
        from integrations.ux9 import policy as ux_policy
        ux9 = Path(ux9)
        require(recovery is not None and ux9.is_dir() and not ux9.is_symlink()
                and all(not ux9.samefile(p) for p in (primary, browser, retry, targets, wave, video, rates, fields, handover, migration, recovery))
                and all(p.name == ux_policy.UX for p in ux9.iterdir()), "Invalid UX V9 root")
        ux_scope = {ux_policy.UX}
    kept = [f for f in original if f["skill_id"] not in superseded]
    previous = campaign.compare(primary, first, original, skills, superseded=superseded)
    _check_agent_traces(primary, original)
    _check_handovers(primary, original)
    if migration is not None:
        _check_migrations(primary, original)
    groups = [(primary, kept, previous)]
    pending = []

    def include(root, run, assigned, catalogue):
        if run is None:
            pending.extend(campaign.slot(f) for f in assigned)
            return None
        summary = campaign.compare(root, run, assigned, catalogue)
        _check_agent_traces(root, assigned)
        _check_handovers(root, assigned)
        if migration is not None:
            _check_migrations(root, assigned)
        groups.append((root, assigned, summary))
        return summary

    if recovery is None:
        include(browser, second, ui, skills)
    else:
        require({f["skill_id"] for f in ui} == {*repair.UI, "ui-ux-design-system"},
                "Unexpected browser skills")
        original_ui_superseded = set(repair.UI) | ux_scope
        original_vm = campaign.compare(browser,second,ui,skills,superseded=original_ui_superseded)
        groups.append((browser,[f for f in ui if f["skill_id"] not in original_ui_superseded],original_vm))
    baseline = analytics.recheck_policy(first)
    if wave is not None:
        baseline["code"] = V6_CODE
    third = _replacement(retry, baseline, first, seen)
    rate_run = None
    if rates is None:
        current = include(retry, third, fresh, skills)
    else:
        rates = Path(rates)
        require(video is not None and rates.is_dir() and not rates.is_symlink() and
                all(p.name == analytics.SKILL and p.is_dir() and not p.is_symlink()
                    for p in rates.iterdir()), "Invalid rate queue")
        # Validate all V6 evidence, but do not append it to the counted groups.
        campaign.compare(retry, third, fresh, skills)
        directory = rates / analytics.SKILL
        batch, catalogue, expected = policy.prepare_rates(first)
        require(sorted(map(digest, batch)) == sorted(map(digest, fresh))
                and digest(catalogue) == digest(skills) and expected["business_revision"] == 8,
                "Analytics cases or catalogue changed")
        if fields is not None:
            expected.update(code=V8_CODE, method_code=V8_METHOD)
        if not _pending(directory):
            rate_run = _replacement(directory, expected, first, seen)
        current = include(directory, rate_run, fresh, skills)
    runs, summaries = {}, {}
    queues = {policy.HANDOVER: handover, policy.VIDEO: video, policy.MIGRATION: migration}
    for sid in scope:
        root = queues.get(sid, wave if sid in policy.WAVE else targets) / sid
        assigned = [f for f in original if f["skill_id"] == sid]
        run = None
        catalogue = skills
        if not _pending(root):
            batch, catalogue, expected = policy.prepare_target(first, sid)
            if wave is not None and sid in policy.SKILLS:
                expected.update(code=V6_CODE, method_code=V1_METHOD)
            if video is not None and sid in policy.WAVE:
                expected["method_code"] = V2_METHOD
            if rates is not None and sid in policy.WAVE + (policy.VIDEO,):
                expected.update(code=V23_CODE,
                                method_code=V3_METHOD if sid == policy.VIDEO else V2_METHOD)
            if migration is not None and sid == policy.HANDOVER:
                expected.update(code=V8_CODE, method_code=HANDOVER_METHOD)
            revision = 7 if sid in policy.WAVE and assigned[0].get("executor") == "backup" else 5
            require(len(batch) == 3 and sorted(map(digest, batch)) == sorted(map(digest, assigned))
                    and set(catalogue) == set(skills) and expected["business_revision"] == revision,
                    "Target changed the test matrix")
            run = _replacement(root, expected, first, seen)
        if fields is not None and sid in policy.FIELDS:
            # Verify superseded evidence even when the new queue has no results yet.
            if run is not None:
                campaign.compare(root, run, assigned, catalogue)
            root = fields / sid
            batch, catalogue, expected = policy.prepare_target(first, sid, fields=True)
            require(sorted(map(digest, batch)) == sorted(map(digest, assigned))
                    and set(catalogue) == set(skills) and expected["business_revision"] == 5
                    and expected["wave"] == 5, "Field procedure changed the cases")
            if handover is not None:
                expected.update(code=V8_CODE, method_code=FIELDS_METHOD)
            run = None if _pending(root) else _replacement(root, expected, first, seen)
        runs[sid] = run
        summaries[sid] = include(root, run, assigned, catalogue)

    resumed = {}
    if recovery is not None:
        require(kept == repair.partition(fixtures,repair.RESIDUAL), "Wrong primary remainder")
        for block in repair.BLOCKS:
            root = recovery / block
            repair.verify_scope(root,block)
            batch, catalogue, expected = repair.plan(first,second,block)
            run = None if _pending(root) else _replacement(root,expected,first,seen)
            runs[block] = run
            if block in (repair.SEO, *repair.UI):
                summaries[block] = include(root,run,batch,catalogue)
                continue
            # Only Muse lacks these cases. No prior receipt, even a failed one, may overlap.
            old = (primary if block == repair.RESIDUAL else
                   (targets if block in policy.SKILLS else wave) / block)
            repair.check_absent(old,batch)
            hits = [g for g in groups if g[0] == old]
            require(len(hits) == 1 and sorted(map(digest,hits[0][1])) == sorted(map(digest,batch))
                    and hits[0][2]["models"]["muse"]["verified_records"] == 0,
                    "Unexpected original assignment")
            if run is not None:
                summary = campaign.compare(root,run,batch,catalogue)
                _check_agent_traces(root,batch)
                resumed[old] = (root,batch,summary)
                if block in repair.EXTRA:
                    summaries[block]["models"]["muse"] = summary["models"]["muse"]
    if ux9 is not None:
        sid = ux_policy.UX
        root = ux9 / sid
        ux_policy.verify_scope(root, sid)
        batch, catalogue, expected = ux_policy.plan(first, second, sid)
        require(sorted(map(digest, batch)) == sorted(map(digest, [f for f in ui if f["skill_id"] == sid])), "Changed UX cases")
        run = None if _pending(root) else _replacement(root, expected, first, seen)
        runs[sid] = run
        summaries[sid] = include(root, run, batch, catalogue)
    models = {}
    for role in campaign.ROLES:
        selected = [resumed.get(g[0],g) for g in groups] if role == "muse" else groups
        model = _merge_role(role, skills, selected)
        model["missing_slots"] = sorted(model["missing_slots"] + pending)
        model["missing"] = len(model["missing_slots"])
        require(model["verified_records"] + model["missing"] == campaign.N
                and len(set(model["missing_slots"])) == model["missing"], "Invalid coverage")
        model["recheck"] = _counts(current, role)
        model["targeted"] = {sid: _counts(summary, role) for sid, summary in summaries.items()}
        models[role] = model
    return {
        "rates_run": rate_run["id"] if rate_run else None,
        "rates_policy": rate_run["policy"] if rate_run else None,
        "kind": ("composite-ux-v9" if ux9 is not None else
                 "composite-recovery-v8" if recovery is not None else
                 "composite-migration" if migration is not None else
                 "composite-handover" if handover is not None else
                 "composite-fields" if fields is not None else
                 "composite-rates-v8" if rates is not None else "composite-video" if video is not None else
                 "composite-v5-v6-v7" if wave is not None else "composite-v5-v6-targeted"), "primary_run": first["id"], "retry_run": third["id"],
        "primary_policy": first["policy"], "retry_policy": third["policy"],
        "secondary_run": second["id"] if second else None,
        "secondary_policy": second["policy"] if second else None,
        "targeted_runs": {sid: run["id"] if run else None for sid, run in runs.items()},
        "targeted_policies": {sid: run["policy"] if run else None for sid, run in runs.items()},
        "models": models, "fully_qualified": 0,
        "all_automated_checks_passed": all(
            m["verified_records"] == m["completed"] == m["passed"] == campaign.N
            and m["skills_3_of_3"] == 28 and m["recheck"]["passed"] == 3
            and all(part["passed"] == 3 for part in m["targeted"].values())
            and not m["failed"] and not m["missing"] for m in models.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("primary", "browser", "retry", "targets"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--wave", type=Path)
    parser.add_argument("--video", type=Path)
    parser.add_argument("--rates", type=Path)
    parser.add_argument("--fields", type=Path)
    parser.add_argument("--handover", type=Path)
    parser.add_argument("--migration", type=Path)
    parser.add_argument("--recovery", type=Path)
    parser.add_argument("--ux9", type=Path)
    args = parser.parse_args()
    try:
        summary = combine(args.primary, args.browser, args.retry, args.targets,
                          args.wave, args.video, args.rates, args.fields, args.handover, args.migration, args.recovery, args.ux9)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
        print("Comparaison interrompue.", type(error).__name__, file=sys.stderr)
        return 2
    print(canonical(summary))
    return 0 if summary["all_automated_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Reconcile immutable non-browser and Chromium trial sets without selecting winners."""
import argparse
import re
import statistics
import sys
from pathlib import Path

from distil_engine.core import canonical, digest
from scripts import vps_campaign as campaign
from scripts.verify_business_reports import read_json, require


def _load(root, base, primary=None):
    require(root.is_dir() and not root.is_symlink(), "Invalid campaign directory")
    policy = read_json(root / "run.json")["policy"]
    images = {name: policy.get(name) for name in ("tools_image", "engine_image")}
    require(all(isinstance(value, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", value)
                for value in images.values()), "Missing image fingerprint")
    expected = {**base, **images}
    if primary is not None:
        require(images["engine_image"] == primary["policy"]["engine_image"] and
                images["tools_image"] != primary["policy"]["tools_image"], "Wrong supplemental images")
        expected.update(browser_vm="tcg-v1-chromium-180s", primary_run=digest(primary))
    require(digest(policy) == digest(expected), "Wrong campaign policy")
    # With no supplied weights manifest() only reads and validates an existing run.
    run = campaign.manifest(root, expected)
    if primary is not None:
        require(run["id"] != primary["id"] and run["models"] == primary["models"],
                "Repeated run or different weights")
    return run


def _merge_role(role, skills, groups):
    durations, missing, failures = [], [], []
    passes = dict.fromkeys(sorted(skills), 0)
    completed = calls = generated = prompt_tokens = 0
    for root, fixtures, result in groups:
        part = result["models"][role]
        completed += part["completed"]
        calls += part["calls_completed"]
        generated += part["generated_tokens"]
        failures.extend(part["failed"])
        for sid, count in part["skill_passes"].items():
            passes[sid] += count
        # compare() already used verify_record() on every assigned receipt. Only
        # read timings and input counts here: per-group medians cannot be added.
        times = []
        for fixture in fixtures:
            name = campaign.slot(fixture)
            stage = root / role / name
            if not stage.exists():
                missing.append(name)
                continue
            receipt = read_json(stage / "receipt.json")
            times.append(receipt["wall_ns"])
            prompt_tokens += sum(call["receipt"]["prompt_eval_count"] for call in receipt["calls"])
        require(len(times) == part["verified_records"], "Campaign changed during aggregation")
        durations.extend(times)

    return {
        "weights": groups[0][2]["models"][role]["weights"],
        "verified_records": len(durations), "completed": completed, "calls_completed": calls,
        "passed": sum(passes.values()), "missing": len(missing), "missing_slots": sorted(missing),
        "failed": sorted(failures, key=lambda failure: failure["slot"]),
        "skills_3_of_3": sum(n == 3 for n in passes.values()), "skill_passes": passes,
        "prompt_tokens": prompt_tokens, "generated_tokens": generated,
        "median_trial_seconds": round(statistics.median(durations) / 1e9, 3) if durations else None,
        "elapsed_trial_seconds": round(sum(durations) / 1e9, 3),
    }


def combine(primary, secondary):
    """Report partial campaigns as-is. Neither directory is ever modified."""
    primary, secondary = Path(primary), Path(secondary)
    fixtures, skills, policy = campaign.prepare()
    first = _load(primary, policy)
    second = _load(secondary, policy, first)
    groups = []
    for root, run, browser in ((primary, first, False), (secondary, second, True)):
        assigned = [f for f in fixtures if (f.get("executor") == "browser") == browser]
        # An out-of-scope slot (including a duplicate in both runs) fails comparison.
        groups.append((root, assigned, campaign.compare(root, run, assigned, skills)))
    models = {role: _merge_role(role, skills, groups) for role in campaign.ROLES}
    return {
        "primary_run": first["id"], "secondary_run": second["id"],
        "primary_policy": first["policy"], "secondary_policy": second["policy"],
        "models": models, "fully_qualified": 0,
        "all_automated_checks_passed": all(
            m["verified_records"] == m["completed"] == m["passed"] == campaign.N
            and m["skills_3_of_3"] == 28 and not m["failed"] and not m["missing"]
            for m in models.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", type=Path)
    parser.add_argument("secondary", type=Path)
    args = parser.parse_args()
    try:
        summary = combine(args.primary, args.secondary)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
        print("Comparaison interrompue.", type(error).__name__, file=sys.stderr)
        return 2
    print(canonical(summary))
    return 0 if summary["all_automated_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

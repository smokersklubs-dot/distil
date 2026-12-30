"""Verify a fixed 225 + 18 + 9 comparison. Never select answers by score."""
import argparse
import hashlib
import sys
from pathlib import Path

from distil_engine.core import canonical, digest
from integrations.chrome_vm.report import _load, _merge_role
from scripts import vps_campaign as campaign
from scripts.verify_business_reports import require


SKILL = "data-analytics-tracking"
REVISION = 6
TARGET = 3 * len(campaign.ROLES)
# Snapshot shared by the original isolated runner and the Chromium supplement.
LEGACY_CODE = "ebeb827cff19de327b91094ca8add1eef64d3e327f70d0396193b188e4225092"


def _legacy(base):
    require(base["business_revision"] == 5 and base["target"] == 252, "Unexpected base protocol")
    return dict(base, code=LEGACY_CODE)


def load_primary(primary):
    """Validate the original manifest without opening or creating a new run."""
    return _load(Path(primary), _legacy(campaign.prepare()[2]))


def recheck_policy(primary_run):
    """Bind the nine new trials to a verified primary, its images and current code."""
    base = campaign.prepare()[2]
    images = {k: primary_run["policy"][k] for k in ("engine_image", "tools_image")}
    require(digest(primary_run["policy"]) == digest({**_legacy(base), **images}),
            "Unrecognised primary policy")
    files = list(Path(__file__).parent.glob("*.py"))
    require(files and all(p.is_file() and not p.is_symlink() for p in files), "Unsafe recheck source")
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    return dict(base, **images, business_revision=REVISION, target=TARGET, skill=SKILL,
                kind="local-gguf-analytics-recheck-v1", recheck_code=digest(sources),
                primary_run=digest(primary_run))


def combine(primary, browser, retry):
    """Read immutable receipts, even superseded ones. A pending VM leaves 18 gaps."""
    primary, browser, retry = Path(primary), Path(browser), Path(retry)
    fixtures, skills, base = campaign.prepare()
    legacy = _legacy(base)
    first = _load(primary, legacy)
    second = None
    require(not browser.is_symlink(), "Invalid browser campaign")
    if browser.exists() and (not browser.is_dir() or any(browser.iterdir())):
        second = _load(browser, legacy, first)

    require(retry.is_dir() and not retry.is_symlink(), "Invalid recheck directory")
    expected = recheck_policy(first)
    third = campaign.manifest(retry, expected)
    require(digest(third["policy"]) == digest(expected) and third["models"] == first["models"]
            and third["id"] != first["id"] and (second is None or third["id"] != second["id"]),
            "Wrong recheck identity, weights or policy")

    ui = [f for f in fixtures if f.get("executor") == "browser"]
    original = [f for f in fixtures if f.get("executor") != "browser"]
    kept = [f for f in original if f["skill_id"] != SKILL]
    fresh = [f for f in original if f["skill_id"] == SKILL]
    require((len(kept), len(ui), len(fresh)) == (75, 6, 3), "Unexpected trial partition")
    previous = campaign.compare(primary, first, original, skills, superseded=frozenset({SKILL}))
    current = campaign.compare(retry, third, fresh, skills)
    groups = [(primary, kept, previous), (retry, fresh, current)]
    if second is not None:
        groups.append((browser, ui, campaign.compare(browser, second, ui, skills)))

    models = {}
    for role in campaign.ROLES:
        model = _merge_role(role, skills, groups)
        if second is None:
            model["missing_slots"] = sorted(model["missing_slots"] + [campaign.slot(f) for f in ui])
            model["missing"] = len(model["missing_slots"])
        require(model["verified_records"] + model["missing"] == campaign.N, "Invalid coverage")
        part = current["models"][role]
        model["recheck"] = {k: part[k] for k in ("verified_records", "completed", "passed", "failed")}
        model["recheck"]["missing"] = len(fresh) - part["verified_records"]
        models[role] = model
    return {
        "kind": "composite-v5-v6", "primary_run": first["id"], "retry_run": third["id"],
        "primary_policy": first["policy"], "retry_policy": third["policy"],
        "secondary_run": second["id"] if second else None,
        "secondary_policy": second["policy"] if second else None,
        "models": models, "fully_qualified": 0,
        "all_automated_checks_passed": all(
            m["verified_records"] == m["completed"] == m["passed"] == campaign.N
            and m["skills_3_of_3"] == 28 and m["recheck"]["passed"] == 3
            and not m["failed"] and not m["missing"] for m in models.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("primary", "browser", "retry"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        summary = combine(args.primary, args.browser, args.retry)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
        print("Comparaison interrompue.", type(error).__name__, file=sys.stderr)
        return 2
    print(canonical(summary))
    return 0 if summary["all_automated_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

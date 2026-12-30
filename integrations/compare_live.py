"""Private, read-only follow-up for the fixed V5/V6 matrix. No model calls."""
import argparse
import fcntl
import os
from pathlib import Path
import sys
import time

from integrations.recheck.report import combine
from scripts.vps_campaign import N, ROLES, TOTAL, atomic, require
from scripts.vps_isolated import open_directory


def signature(roots):
    # Completed directories appear atomically. Ignore in-flight .work-* directories.
    records = []
    watched = list(roots[:3])
    if len(roots) >= 4:
        from integrations.targeted.policy import SKILLS
        watched.extend(roots[3] / sid for sid in SKILLS)
    if len(roots) >= 5:
        from integrations.targeted.policy import WAVE
        watched.extend(roots[4] / sid for sid in WAVE)
    if len(roots) >= 6:
        from integrations.targeted.policy import VIDEO
        watched.append(roots[5] / VIDEO)
    if len(roots) >= 7:
        from integrations.recheck.report import SKILL
        watched.append(roots[6] / SKILL)
    if len(roots) >= 8:
        from integrations.targeted.policy import FIELDS
        watched.extend(roots[7] / sid for sid in FIELDS)
    if len(roots) >= 9:
        from integrations.targeted.policy import HANDOVER
        watched.append(roots[8] / HANDOVER)
    if len(roots) >= 10:
        from integrations.targeted.policy import MIGRATION
        watched.append(roots[9] / MIGRATION)
    if len(roots) >= 11:
        from integrations.recovery.policy import BLOCKS
        watched.extend(roots[10] / block for block in BLOCKS)
    if len(roots) >= 12:
        from integrations.ux9.policy import UX
        watched.append(roots[11] / UX)
    for index, root in enumerate(watched):
        for role in ROLES:
            for receipt in (root / role).glob("*/receipt.json"):
                if not receipt.parent.name.startswith(".work-"):
                    records.append((index, role, receipt.parent.name, receipt.stat().st_mtime_ns))
    return sorted(records)


def snapshot(roots, destination):
    if len(roots) >= 4:
        from integrations.targeted.report import combine as targeted
        report = targeted(*roots)
    else:
        report = combine(*roots)
    models = report["models"]
    require(set(models) == set(ROLES), "Incomplete role list")
    counts = {}
    for role in ROLES:
        m = models[role]
        done, passed, errors = m["verified_records"], m["passed"], len(m["failed"])
        require(done + m["missing"] == N and passed + errors == done
                and 0 <= passed <= done <= N, "Inconsistent coverage")
        counts[role] = {"verified": done, "passed": passed, "failed": errors,
                        "missing": m["missing"], "skills": m["skills_3_of_3"]}
    complete = sum(item["verified"] for item in counts.values()) == TOTAL
    passed = report["all_automated_checks_passed"]
    require(passed is (complete and all(item["passed"] == N and item["skills"] == 28
                                       for item in counts.values())), "Invalid global result")
    state = "passed" if passed else "complete_with_failures" if complete else "in_progress"
    # Replace the summary atomically, without touching any input.
    atomic(destination / "comparison.json", {"observed_utc": time.strftime("%FT%TZ", time.gmtime()),
           "state": state, "counts": counts, "comparison": report})
    print(state, " ".join(f"{r}={c['passed']}/{c['verified']} errors={c['failed']}"
                          for r, c in counts.items()), flush=True)
    return 0 if passed else 1 if complete else None


def follow(roots, destination, hours):
    require(len(roots) in range(3, 13) and all(p.is_dir() and not p.is_symlink() for p in (*roots, destination)),
            "Expected distinct input and output directories")
    paths = [p.resolve() for p in (*roots, destination)]
    require(len(set(paths)) == len(paths) and
            len({(p.stat().st_dev, p.stat().st_ino) for p in paths}) == len(paths)
            and not any(a in b.parents for a in paths for b in paths)
            and destination.stat().st_mode & 0o077 == 0, "Use a separate private report directory")
    with open_directory(destination) as fd:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deadline = time.monotonic() + 3600 * hours
        previous = None
        next_full = 0
        while True:
            try:
                current = signature(roots)
                now = time.monotonic()
                if current != previous or now >= min(next_full, deadline):
                    result = snapshot(roots, destination)
                    if result is not None:
                        return result
                    previous = current
                    next_full = now + 900
            except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
                # A receipt can appear while a group is being aggregated. Retry from
                # scratch and publish an explicit unreadable state for the interval.
                atomic(destination / "comparison.json", {
                    "observed_utc": time.strftime("%FT%TZ", time.gmtime()), "state": "unverified"})
                print("UNVERIFIED", type(exc).__name__, flush=True)
                previous = None
                if time.monotonic() >= deadline:
                    return 2
            if time.monotonic() >= deadline:
                return 1
            time.sleep(min(60, max(0, deadline - time.monotonic())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("primary", "browser", "retry", "destination"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--targets", type=Path)
    parser.add_argument("--wave", type=Path)
    parser.add_argument("--hours", type=int, default=0, choices=range(0, 73), metavar="0..72")
    parser.add_argument("--video", type=Path)
    parser.add_argument("--rates", type=Path)
    parser.add_argument("--fields", type=Path)
    parser.add_argument("--handover", type=Path)
    parser.add_argument("--migration", type=Path)
    parser.add_argument("--recovery", type=Path)
    parser.add_argument("--ux9", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    roots = [args.primary, args.browser, args.retry]
    if args.targets is not None:
        roots.append(args.targets)
    if args.wave is not None:
        if not args.targets:
            parser.error("--wave requires --targets")
        roots.append(args.wave)
    if args.video is not None:
        if not args.wave:
            parser.error("--video requires --wave")
        roots.append(args.video)
    if args.rates is not None:
        if not args.video:
            parser.error("--rates requires --video")
        roots.append(args.rates)
    if args.fields is not None:
        if not args.rates:
            parser.error("--fields requires --rates")
        roots.append(args.fields)
    if args.handover is not None:
        if not args.fields:
            parser.error("--handover requires --fields")
        roots.append(args.handover)
    if args.migration is not None:
        if not args.handover:
            parser.error("--migration requires --handover")
        roots.append(args.migration)
    if args.recovery is not None:
        if not args.migration:
            parser.error("--recovery requires --migration")
        roots.append(args.recovery)
    if args.ux9 is not None:
        if not args.recovery:
            parser.error("--ux9 requires --recovery")
        roots.append(args.ux9)
    return follow(roots, args.destination, args.hours)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("MONITOR_STOP", type(exc).__name__, file=sys.stderr)
        raise SystemExit(2)

"""Queue new procedure trials after the analytics recheck on each running model."""
import argparse
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import time

from integrations.recheck.host import DOCKER, paired, request, role_for
from integrations.recheck.report import load_primary, SKILL as ANALYTICS
from integrations.targeted.policy import prepare_target, SKILLS, WAVE, VIDEO, ANALYTICS, HANDOVER, MIGRATION
from scripts.business_model import MAX_BYTES
from scripts.vps_campaign import ROOT, ROLES, compare, manifest, require, slot
from scripts.vps_isolated import BASE, open_directory
from scripts.vps_server import _inspect, _unchanged


def sandbox(primary, out, policy, role, cid, sid):
    require(sid in SKILLS + WAVE + (VIDEO, ANALYTICS, HANDOVER, MIGRATION) and role in ROLES, "Unexpected target")
    cmd = [*DOCKER, *BASE, "-i", "--network=none", "--user=10001:10001", "--cpus=1",
           "--memory=1600m", "--memory-swap=1600m", "--workdir=/work",
           "-v", str(ROOT) + ":/work:ro", "-v", str(primary) + ":/primary:ro",
           "-v", str(out) + ":/targets:rw", policy["tools_image"],
           "python3", "-B", "-u", "-m", "integrations.targeted.worker", role, sid]
    if policy.get("wave") == 5:
        cmd.append("--fields")
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as worker:
        for i in range(8):
            line = worker.stdout.readline(MAX_BYTES + 2)
            if not line:
                break
            require(i < 7 and (line == b"null\n") == (i == 0), "Request budget exceeded")
            response = request(cid, role, line)
            worker.stdin.write(response)
            worker.stdin.flush()
        worker.stdin.close()
        return worker.wait(timeout=60)


def ready(primary, retry, role):
    return (role in ROLES and any((primary / role).glob(".work-*")) and
            all((retry / role / f"{ANALYTICS}-{n}" / "receipt.json").is_file() for n in (1, 2, 3)))


def previous_complete(directory, role):
    return all((directory / sid / role / f"{sid}-{n}" / "receipt.json").is_file()
               for sid in SKILLS for n in (1, 2, 3))


def watch(args):
    primary, retry, out = [p.absolute() for p in (args.primary, args.retry, args.out)]
    require(len({p.resolve() for p in (primary, retry, out)}) == 3 and
            all(p.is_dir() and not p.is_symlink() and p.stat().st_uid == 10001
                and p.stat().st_mode & 0o077 == 0 for p in (primary, retry, out)),
            "Expected three private directories")
    require(all(x.resolve() not in y.resolve().parents for x in (primary, retry, out)
                for y in (primary, retry, out)), "Overlapping directories")
    run = load_primary(primary)
    prior = args.after.absolute() if args.after else None
    if prior:
        require(prior.is_dir() and not prior.is_symlink() and not prior.samefile(out)
                and out.resolve() not in prior.resolve().parents and prior.resolve() not in out.resolve().parents,
                "Distinct previous wave required")
    scope = WAVE if prior else SKILLS
    plan = {sid: prepare_target(run, sid) for sid in scope}
    policy = run["policy"]
    inspected = {r: _inspect(r, getattr(args, r), args.binary) for r in ROLES}
    for role, (_, stamps) in inspected.items():
        model = run["models"][role]
        require(len(stamps)-1 == model["files"] and sum(s[2] for s in stamps[1:]) == model["bytes"]
                and all(s[4] <= (primary / "run.json").stat().st_mtime_ns for s in stamps),
                "Weights changed since primary identification")
    with open_directory(out) as directory:
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        pending = {(r, sid) for r in ROLES for sid in scope
                   if not all((out / sid / r / slot(f)).exists() for f in plan[sid][0])}
        print("WAITING", len(pending), flush=True)
        deadline = time.monotonic() + 72 * 3600
        while pending:
            require(time.monotonic() < deadline, "No matching primary within watch window")
            try:
                cid = paired(primary, policy)
                role = role_for(cid, policy, inspected) if cid else None
            except subprocess.CalledProcessError:
                role = None
            if ready(primary, retry, role) and (not prior or previous_complete(prior, role)):
                for sid in scope:
                    if (role, sid) not in pending:
                        continue
                    print("PAIRED", role, sid, flush=True)
                    result = sandbox(primary, out, policy, role, cid, sid)
                    _unchanged(*inspected[role])
                    require(result in (0, 10), "Procedure worker did not finish")
                    pending.remove((role, sid))
                    print("DONE", role, sid, result, flush=True)
            if pending:
                time.sleep(20)
        success = True
        for sid, (selected, skills, current) in plan.items():
            verified = manifest(out / sid, current)
            require(verified["models"] == run["models"] and verified["id"] != run["id"],
                    "Wrong model or run")
            parts = compare(out / sid, verified, selected, skills)["models"]
            success &= all(p["passed"] == 3 for p in parts.values())
        return 0 if success else 10


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("primary", "retry", "out", "binary", *ROLES):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--after", type=Path)
    os.umask(0o077)
    try:
        raise SystemExit(watch(parser.parse_args()))
    except Exception as exc:
        print("TARGET_STOP", type(exc).__name__, getattr(exc, "returncode", "-"), file=sys.stderr)
        raise SystemExit(2)

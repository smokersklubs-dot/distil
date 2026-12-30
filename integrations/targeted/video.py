"""Dedicated offline queue for whole-method revisions. Wait for the existing scheduler lock."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time

from integrations.recheck.host import CID, request
from integrations.recheck.report import load_primary
from integrations.targeted.host import sandbox
from integrations.targeted.policy import ANALYTICS, FIELDS, HANDOVER, MIGRATION, VIDEO, prepare_rates, prepare_target
from scripts.vps_campaign import ROLES, manifest, require, slot
from scripts.vps_isolated import docker, engine_args, memory_limit, open_directory
from scripts.vps_server import _inspect, _resources, _unchanged, identify


def pending(out, role, batch):
    skills = {case["skill_id"] for case in batch}
    require(len(skills) == 1 and skills <= {VIDEO, ANALYTICS, HANDOVER, MIGRATION, *FIELDS}, "Unknown skill")
    root = out / next(iter(skills)) / role
    require(not root.is_symlink() and not any(root.glob(".work-*")), "Unfinished work")
    absent = []
    for case in batch:
        folder = root / slot(case)
        require(not folder.is_symlink(), "Invalid slot")
        if folder.exists():
            require((folder / "receipt.json").is_file(), "Partial slot")
        else:
            absent.append(slot(case))
    return absent


def wait_ready(cid, role):
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        try:
            models = json.loads(request(cid, role, b"null\n"))["data"]
        except subprocess.CalledProcessError:
            time.sleep(2)
            continue
        require(len(models) == 1 and models[0]["id"] == role, "Wrong model")
        return
    raise TimeoutError("Model not ready")


def execute(primary, out, run, role, files, stamps, skill):
    _unchanged(files, stamps)
    available, _ = _resources()
    limit = memory_limit(run["models"][role]["bytes"], available)
    require(limit is not None, "Insufficient memory")
    cmd = engine_args(files, role, run["policy"]["engine_image"], limit)
    cid = docker(cmd, capture_output=True, text=True,
                 env=dict(os.environ, LLAMA_API_KEY=secrets.token_urlsafe(32))).stdout.strip()
    require(CID.fullmatch(cid), "Unexpected container ID")
    try:
        print("START", role, skill, flush=True)
        wait_ready(cid, role)
        result = sandbox(primary, out, run["policy"], role, cid, skill)
        require(result in (0, 10), "Isolated worker stopped")
    finally:
        if docker(["ps", "-q", "--no-trunc", "--filter", "id=" + cid],
                  text=True, capture_output=True).stdout.strip() == cid:
            docker(["stop", "-t", "30", cid], stdout=subprocess.DEVNULL)
    _unchanged(files, stamps)


def main(args):
    os.umask(0o077)
    primary, out = args.primary.absolute(), args.out.absolute()
    for path in (primary, out):
        require(path.is_dir() and not path.is_symlink() and path.stat().st_uid == 10001
                and path.stat().st_mode & 0o077 == 0, "Private directories required")
    require(not primary.resolve().is_relative_to(out.resolve()) and
            not out.resolve().is_relative_to(primary.resolve()) and
            args.lock.is_file() and not args.lock.is_symlink(), "Invalid lock or path")
    with open_directory(out) as fd, args.lock.open("rb") as shared:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        print("WAITING_FOR_SHARED_INFERENCE", flush=True)
        fcntl.flock(shared, fcntl.LOCK_EX)
        require(os.path.samestat(os.fstat(shared.fileno()), args.lock.stat()), "Lock changed")
        run = load_primary(primary)
        scope = (VIDEO,)
        if args.migration:
            scope = (MIGRATION,)
        elif args.handover:
            scope = (HANDOVER,)
        elif args.fields:
            scope = FIELDS
        elif args.rates:
            scope = (ANALYTICS,)
        require(all(p.name in scope and p.is_dir() and not p.is_symlink()
                    for p in out.iterdir()), "Invalid output")
        plan = {}
        for skill in scope:
            batch, _, expected = (prepare_rates(run) if args.rates else
                                  prepare_target(run, skill, fields=args.fields))
            folder = out / skill
            if folder.exists():
                manifest(folder, expected, run["models"])
            plan[skill] = batch, expected
        paths = {r: getattr(args, r).absolute() for r in ROLES}
        binary = args.binary.absolute()
        inspected = {r: _inspect(r, paths[r], binary) for r in ROLES}
        require(identify(paths, binary) == run["models"], "Changed model or binary")
        for role in ROLES:
            for skill, (batch, expected) in plan.items():
                if pending(out, role, batch):
                    execute(primary, out, dict(run, policy=expected), role, *inspected[role], skill)
                    require(not pending(out, role, batch), "Incomplete isolated batch")
        print("RECEIPTS_COMPLETE", *scope, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rates", action="store_true")
    mode.add_argument("--fields", action="store_true")
    mode.add_argument("--handover", action="store_true")
    mode.add_argument("--migration", action="store_true")
    for name in (*ROLES, "binary", "primary", "out", "lock"):
        parser.add_argument("--" + name, type=Path, required=True)
    try:
        main(parser.parse_args())
    except Exception as exc:
        print("QUEUE_STOP", type(exc).__name__, getattr(exc, "returncode", "-"), file=sys.stderr)
        raise SystemExit(2)

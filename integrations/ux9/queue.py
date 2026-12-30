"""One FIFO lock and no shared inference requests. No retries on a recorded slot."""
import argparse
import fcntl
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

from integrations.chrome_vm import transport
from integrations.chrome_vm.report import _load
from integrations.recheck import report as legacy
from integrations.recheck.host import CID, DOCKER, request
from integrations.recheck.worker import LocalPipe
from integrations.recovery import guest
from integrations.ux9 import policy
from integrations.targeted.video import wait_ready
from scripts import vps_campaign as c
from scripts.business_model import MAX_BYTES
from scripts.vps_isolated import BASE, GIB, docker, engine_args, memory_limit, open_directory, transport_failed
from scripts.vps_server import _inspect, _resources, _unchanged, identify


def baseline(paths):
    first = legacy.load_primary(paths[0])
    second = _load(paths[1], legacy._legacy(c.prepare()[2]), first)
    return first, second


def pending(out, block, role, plan, models):
    batch, skills, settings = plan
    root = out/block
    policy.verify_scope(root, block)
    c.require(role in policy.roles(block) and not any((root/role).glob(".work-*")), "Unsafe resume")
    if root.exists() and any(root.iterdir()):
        run = c.manifest(root, settings)
        c.require(run["models"] == models, "Changed models")
        c.compare(root, run, batch, skills)
    return [f for f in batch if not (root/role/c.slot(f)).exists()]


def worker(role, block):
    os.umask(0o077)
    first, second = baseline([Path("/"+n) for n in ("primary","browser","agents","wave")])
    out = Path("/recovery")
    selected = policy.plan(first, second, block)
    todo = pending(out, block, role, selected, first["models"])
    c.require(todo, "No missing trial")
    batch, skills, settings = selected
    root = out/block
    root.mkdir(mode=0o700, exist_ok=True)
    run = c.manifest(root, settings, first["models"])
    archive = guest.initrd() if block in policy.UI else None
    model = LocalPipe(role)
    c.require(model.ready(), "Engine not ready")
    for f in todo:
        print("START", role, c.slot(f), file=sys.stderr, flush=True)
        if archive:
            row = transport.record_browser(root, run, role, f, skills, model, initrd=archive)
        else:
            evidence = c.record(root, run, role, f, skills, model)
            row = evidence["row"]
            c.require(not transport_failed(evidence), "Inference interrupted")
        print("CHECK", role, c.slot(f), row["status"], row.get("error_type","-"), file=sys.stderr, flush=True)
    c.require(not pending(out, block, role, selected, first["models"]), "Incomplete batch")


def probe():
    archive = guest.initrd()
    result = subprocess.run(transport.command(True, initrd=archive), capture_output=True, timeout=300)
    messages = [x.strip() for x in result.stdout.splitlines() if b"DISTIL_" in x]
    c.require(result.returncode == 0 and len(messages) == 1 and
              re.fullmatch(rb"DISTIL_PROBE:PASS [1-9][0-9]* [1-9][0-9]* [0-9a-f]{64}", messages[0]),
              "Guest probe failed")
    print("GUEST_READY", flush=True)


def worker_cmd(paths, out, image, vm):
    base = [x.replace("size=650m","size=1250m") if vm else x for x in BASE]
    limit = "4200m" if vm else "1600m"
    args = [*base, "-i", "--network=none", "--user=10001:10001", "--cpus=" + ("1.8" if vm else "1"),
            "--memory="+limit, "--memory-swap="+limit, "--workdir=/revision",
            "-v", str(c.ROOT)+":/revision:ro"]
    if paths:
        for path, name in zip(paths, ("primary","browser","agents","wave")):
            args += ["-v", str(path)+":/"+name+":ro"]
        args += ["-v", str(out)+":/recovery:rw"]
    return [*args, image, "python3", "-B", "-u", "-m", "integrations.ux9.queue"]


def sandbox(paths, out, settings, role, block, cid, count):
    args = worker_cmd(paths, out, settings["tools_image"], block in policy.UI)
    with subprocess.Popen([*DOCKER,*args,"--worker",role,block],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for index in range(2*count+2):
            line = proc.stdout.readline(MAX_BYTES+2)
            if not line:
                break
            c.require(index <= 2*count and (line == b"null\n") == (index == 0), "Request budget")
            proc.stdin.write(request(cid, role, line))
            proc.stdin.flush()
        proc.stdin.close()
        c.require(proc.wait(timeout=60) == 0, "Offline worker stopped")


def execute(paths, out, first, role, jobs, files, stamps):
    _unchanged(files, stamps)
    available, _ = _resources()
    limit = memory_limit(first["models"][role]["bytes"], available - 2*GIB)
    c.require(limit is not None, "Insufficient memory")
    cmd = engine_args(files, role, first["policy"]["engine_image"], limit)
    cid = docker(cmd, capture_output=True, text=True,
                 env=dict(os.environ, LLAMA_API_KEY=secrets.token_urlsafe(32))).stdout.strip()
    c.require(CID.fullmatch(cid), "Invalid engine ID")
    try:
        wait_ready(cid, role)
        for block, selected, count in jobs:
            sandbox(paths, out, selected[2], role, block, cid, count)
            c.require(not pending(out,block,role,selected,first["models"]), "Unfinished block")
    finally:
        if docker(["ps","-q","--no-trunc","--filter","id="+cid],
                  text=True,capture_output=True).stdout.strip() == cid:
            docker(["stop","-t","30",cid],stdout=subprocess.DEVNULL)
    _unchanged(files, stamps)


def main(args):
    os.umask(0o077)
    paths = [getattr(args,n).absolute() for n in ("primary","browser","agents","wave")]
    out = args.out.absolute()
    all_paths = [*paths, out]
    for p in all_paths:
        c.require(p.is_dir() and not p.is_symlink() and p.stat().st_uid == 10001
                  and not p.stat().st_mode & 0o077, "Private directory required")
    c.require(len({p.resolve() for p in all_paths}) == len(all_paths) and
              not any(x.resolve() in y.resolve().parents for x in all_paths for y in all_paths)
              and args.lock.is_file() and not args.lock.is_symlink(), "Invalid paths")
    with open_directory(out) as fd, args.lock.open("rb") as shared:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        print("WAITING_FOR_SHARED_INFERENCE",flush=True)
        fcntl.flock(shared, fcntl.LOCK_EX)
        c.require(os.path.samestat(os.fstat(shared.fileno()), args.lock.stat()), "Lock changed")
        c.require(all(p.name in policy.BLOCKS for p in out.iterdir()), "Invalid output")
        first, second = baseline(paths)
        plan = {b:policy.plan(first, second, b) for b in policy.BLOCKS}
        weights = {r:getattr(args,r).absolute() for r in c.ROLES}
        binary = args.binary.absolute()
        inspected = {r:_inspect(r,weights[r],binary) for r in c.ROLES}
        c.require(identify(weights,binary) == first["models"], "Changed engine or weights")
        docker([*worker_cmd([],None,second["policy"]["tools_image"],True),"--probe"])
        remaining = list(c.ROLES)
        deadline = time.monotonic() + 72 * 3600
        while remaining:
            available, _ = _resources()
            role = next((r for r in remaining if memory_limit(first["models"][r]["bytes"], available - 2*GIB) is not None), None)
            if role is None:
                c.require(time.monotonic() < deadline, "Insufficient memory")
                print("WAITING_FOR_MEMORY", flush=True)
                # Do not keep other DISTIL work waiting while RAM is unavailable.
                fcntl.flock(shared, fcntl.LOCK_UN)
                time.sleep(60)
                fcntl.flock(shared, fcntl.LOCK_EX)
                c.require(os.path.samestat(os.fstat(shared.fileno()), args.lock.stat()), "Lock changed")
                continue
            remaining.remove(role)
            jobs = []
            for block, selected in plan.items():
                if role in policy.roles(block):
                    todo = pending(out,block,role,selected,first["models"])
                    if todo:
                        jobs.append((block,selected,len(todo)))
            if jobs:
                execute(paths,out,first,role,jobs,*inspected[role])
        print("RECEIPTS_COMPLETE",flush=True)


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--probe"]:
            probe()
        elif sys.argv[1:2] == ["--worker"]:
            worker(*sys.argv[2:])
        else:
            parser = argparse.ArgumentParser(description=__doc__)
            for name in (*c.ROLES,"binary","primary","browser","agents","wave","out","lock"):
                parser.add_argument("--"+name, type=Path, required=True)
            main(parser.parse_args())
    except Exception as exc:
        print("UX9_STOP", type(exc).__name__, getattr(exc,"returncode","-"),
              {
                  "Insufficient memory": "memory", "Wrong model": "wrong-model",
                  "Invalid response length": "response-length", "Model service unavailable": "model-unavailable",
                  "Unexpected generation settings": "generation-settings", "Request budget": "request-budget",
                  "Offline worker stopped": "worker-stopped", "Lock changed": "lock-changed",
                  "Unsafe resume": "unfinished-slot", "Model not ready": "readiness-timeout",
              }.get(str(exc), "other"), file=sys.stderr)
        raise SystemExit(2)

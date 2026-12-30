"""Resume verified unstarted browser cases with bounded pre-inference boot recovery.

No network, no substitute image, no new trial for an ambiguous prior start.
"""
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
from integrations.recheck.host import CID, DOCKER, request
from integrations.recheck.worker import LocalPipe
from integrations.recovery import guest, policy as recovery
from integrations.ux9 import policy as ux
from integrations.ux9.queue import baseline, worker_cmd
from integrations.targeted.video import wait_ready
from scripts import vps_campaign as c
from scripts.business_model import MAX_BYTES
from scripts.vps_isolated import GIB, docker, memory_limit, engine_args, open_directory
from scripts.vps_server import _inspect, _resources, _unchanged, identify

BLOCKS = (*recovery.UI, ux.UX)


def policy_for(block):
    c.require(block in BLOCKS, "Unexpected browser method")
    return ux if block == ux.UX else recovery


def assert_unused(old, first, second, *, ux_root=False):
    """The stopped historical queue is retained. Refuse any proof or partial slot."""
    c.require(old.is_dir() and not old.is_symlink(), "Missing historical directory")
    policies = ux if ux_root else recovery
    c.require(all(p.name in policies.BLOCKS for p in old.iterdir()), "Unexpected historical block")
    for block in (p.name for p in old.iterdir()):
        root = old/block
        policies.verify_scope(root, block)
        batch, catalogue, expected = policies.plan(first, second, block)
        if any(root.iterdir()):
            run = c.manifest(root, expected)
            c.require(run["models"] == first["models"], "Changed historical model")
            summary = c.compare(root, run, batch, catalogue)
            c.require(all(m["verified_records"] == 0 for m in summary["models"].values()), "Historical receipt exists")
        for role in c.ROLES:
            if (root/role).exists():
                c.require(not any((root/role).iterdir()), "Historical partial slot")


def unstarted(batch, role, block, excluded, root):
    c.require(role in c.ROLES and block in BLOCKS, "Unexpected browser method or model")
    allowed = {c.slot(f) for f in batch}
    c.require(not (root/role).is_symlink() and not any((root/role).glob(".work-*")), "Partial slot")
    return [f for f in batch if (role,c.slot(f)) not in excluded and not (root/role/c.slot(f)).exists()]


def parse_exclusions(values):
    slots = {f"{b}-{i}" for b in BLOCKS for i in (1,2,3)}
    result = set()
    for value in values:
        role, sep, slot = value.partition(":")
        c.require(sep and role in c.ROLES and slot in slots and (role,slot) not in result, "Invalid exclusion")
        result.add((role,slot))
    return result


class TracedPipe(LocalPipe):
    inference_started = 0

    def __call__(self, prompt, response_format):
        self.inference_started += 1
        print("INFERENCE_BEGIN", self.alias, file=sys.stderr, flush=True)
        text = super().__call__(prompt, response_format)
        print("INFERENCE_DONE", self.alias, file=sys.stderr, flush=True)
        return text


def boot_record(out, run, role, f, skills, model, archive):
    """Retry a VM boot only: never retry a query, inference, or artifact failure."""
    started = model.inference_started
    calls = len(model.calls)
    try:
        return transport.record_browser(out, run, role, f, skills, model, initrd=archive)
    except RuntimeError as exc:
        root = out/role
        if not (str(exc) == "Premature VM shutdown during DISTIL_READY"
                and model.inference_started == started and len(model.calls) == calls
                and not (root/c.slot(f)).exists() and not any(root.glob(".work-*"))):
            raise
        print("BOOT_RETRY_NO_INFERENCE", role, c.slot(f), file=sys.stderr, flush=True)
        return transport.record_browser(out, run, role, f, skills, model, initrd=archive)


def worker(role, block, slots):
    os.umask(0o077)
    first, second = baseline([Path("/"+n) for n in ("primary","browser","agents","wave")])
    batch, skills, settings = policy_for(block).plan(first, second, block)
    out = Path("/recovery")/block
    policy_for(block).verify_scope(out, block)
    c.require(slots and len(set(slots)) == len(slots) and set(slots) <= {c.slot(f) for f in batch}, "Unexpected selection")
    c.require(not any((out/role).glob(".work-*")), "Partial slot")
    selected = [f for f in batch if c.slot(f) in slots]
    c.require(all(not (out/role/c.slot(f)).exists() for f in selected), "Duplicate selection")
    out.mkdir(mode=0o700, exist_ok=True)
    run = c.manifest(out, settings, first["models"])
    c.compare(out, run, batch, skills)
    archive = guest.initrd()
    model = TracedPipe(role)
    c.require(model.ready(), "Engine not ready")
    for f in selected:
        print("CASE_START", role, c.slot(f), file=sys.stderr, flush=True)
        try:
            row = boot_record(out, run, role, f, skills, model, archive)
        except Exception as exc:
            fixed = {f"{a} {b}": f"{a.split()[0]}-{b}" for a in
                     ("Premature VM shutdown during", "Guest rejected", "Guest timed out waiting for")
                     for b in ("DISTIL_READY", "DISTIL_QUERY", "DISTIL_RESULT")}
            print("CASE_STOP", role, c.slot(f), type(exc).__name__, fixed.get(str(exc), "other"), file=sys.stderr, flush=True)
            raise
        print("CHECK", role, c.slot(f), row["status"], row.get("error_type","-"), file=sys.stderr, flush=True)


def sandbox(paths, out, settings, role, block, cid, slots):
    cmd = worker_cmd(paths, out, settings["tools_image"], True)
    c.require(cmd[-1] == "integrations.ux9.queue", "Changed worker command")
    cmd[-1] = "integrations.browser_boot.queue"
    with subprocess.Popen([*DOCKER,*cmd,"--worker",role,block,*slots],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        # Browser variants make exactly one generation per case, plus readiness.
        for index in range(len(slots)+2):
            line = proc.stdout.readline(MAX_BYTES+2)
            if not line:
                break
            c.require(index <= len(slots) and (line == b"null\n") == (index == 0), "Request budget")
            proc.stdin.write(request(cid, role, line))
            proc.stdin.flush()
        proc.stdin.close()
        c.require(proc.wait(timeout=60) == 0, "Offline browser worker stopped")


def main(args):
    os.umask(0o077)
    paths = [getattr(args,n).absolute() for n in ("primary","browser","agents","wave")]
    old = [args.old_recovery.absolute(), args.old_ux.absolute(),
           args.old_v10_recovery.absolute(), args.old_v10_ux.absolute()]
    outputs = [args.recovery.absolute(), args.ux.absolute()]
    dirs = paths+old+outputs
    c.require(all(p.is_dir() and not p.is_symlink() and p.stat().st_uid == 10001 and not p.stat().st_mode & 0o077 for p in dirs), "Invalid private directory")
    c.require(len({p.resolve() for p in dirs}) == len(dirs) and not any(x.resolve() in y.resolve().parents for x in dirs for y in dirs), "Overlapping directories")
    c.require(args.lock.is_file() and not args.lock.is_symlink(), "Invalid lock")
    excluded = parse_exclusions(args.exclude)
    c.require(excluded == {("muse", ux.UX+"-1")}, "Ambiguous prior start must remain excluded")
    roots = dict(zip(BLOCKS, outputs))
    with open_directory(outputs[0]) as rfd, open_directory(outputs[1]) as ufd, args.lock.open("rb") as shared:
        for fd in (rfd, ufd): fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        c.require(not any(any(p.iterdir()) for p in outputs), "Continuation already started")
        print("WAITING_FOR_SHARED_INFERENCE",flush=True)
        fcntl.flock(shared, fcntl.LOCK_EX)
        c.require(os.path.samestat(os.fstat(shared.fileno()), args.lock.stat()), "Lock changed")
        first, second = baseline(paths)
        assert_unused(old[0], first, second)
        assert_unused(old[1], first, second, ux_root=True)
        assert_unused(old[2], first, second)
        assert_unused(old[3], first, second, ux_root=True)
        plans = {b:policy_for(b).plan(first,second,b) for b in BLOCKS}
        weights = {r:getattr(args,r).absolute() for r in c.ROLES}
        binary = args.binary.absolute()
        inspected = {r:_inspect(r,weights[r],binary) for r in c.ROLES}
        c.require(identify(weights,binary) == first["models"], "Changed engine or weights")
        # Verify the exact browser and engine images before loading a model.
        for image in {first["policy"]["engine_image"],second["policy"]["tools_image"]}:
            c.require(docker(["image","inspect","--format","{{.Id}}",image],text=True,capture_output=True).stdout.strip() == image, "Expected local image")
        command = worker_cmd([],None,second["policy"]["tools_image"],True)
        docker([*command,"--probe"])
        remaining = list(c.ROLES)
        deadline = time.monotonic()+72*3600
        while remaining:
            available,_ = _resources()
            role = next((r for r in remaining if memory_limit(first["models"][r]["bytes"],available-2*GIB) is not None),None)
            if role is None:
                c.require(time.monotonic()<deadline,"Insufficient memory")
                print("WAITING_FOR_MEMORY",flush=True)
                fcntl.flock(shared,fcntl.LOCK_UN);time.sleep(60);fcntl.flock(shared,fcntl.LOCK_EX)
                c.require(os.path.samestat(os.fstat(shared.fileno()),args.lock.stat()),"Lock changed")
                continue
            remaining.remove(role)
            assert_unused(old[0],first,second);assert_unused(old[1],first,second,ux_root=True)
            assert_unused(old[2],first,second);assert_unused(old[3],first,second,ux_root=True)
            jobs = [(b,[c.slot(f) for f in unstarted(plans[b][0],role,b,excluded,roots[b]/b)]) for b in BLOCKS]
            if not any(slots for b,slots in jobs): continue
            files,stamps=inspected[role];_unchanged(files,stamps)
            limit=memory_limit(first["models"][role]["bytes"],_resources()[0]-2*GIB)
            c.require(limit is not None,"Insufficient memory")
            cid=docker(engine_args(files,role,first["policy"]["engine_image"],limit),capture_output=True,text=True,env=dict(os.environ,LLAMA_API_KEY=secrets.token_urlsafe(32))).stdout.strip()
            c.require(CID.fullmatch(cid),"Invalid engine ID")
            try:
                wait_ready(cid,role)
                for block,slots in jobs:
                    if slots:
                        print("BROWSER_BATCH",role,block,len(slots),flush=True)
                        sandbox(paths,roots[block],plans[block][2],role,block,cid,slots)
                        c.require(not unstarted(plans[block][0],role,block,excluded,roots[block]/block),"Unfinished selection")
            finally:
                if docker(["ps","-q","--no-trunc","--filter","id="+cid],text=True,capture_output=True).stdout.strip()==cid:
                    docker(["stop","-t","30",cid],stdout=subprocess.DEVNULL)
            _unchanged(files,stamps)
        print("UNSTARTED_BROWSER_COMPLETE",flush=True)


if __name__ == "__main__":
    try:
        if sys.argv[1:2] == ["--worker"]:
            worker(sys.argv[2],sys.argv[3],sys.argv[4:])
        else:
            parser=argparse.ArgumentParser(description=__doc__)
            for name in (*c.ROLES,"binary","primary","browser","agents","wave","old-recovery","old-ux","old-v10-recovery","old-v10-ux","recovery","ux","lock"):
                parser.add_argument("--"+name,type=Path,required=True)
            parser.add_argument("--exclude",action="append",default=[])
            main(parser.parse_args())
    except Exception as exc:
        print("BROWSER_BOOT_STOP",type(exc).__name__,file=sys.stderr,flush=True)
        raise SystemExit(2)

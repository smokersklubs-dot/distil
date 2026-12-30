"""Run only the browser slots left missing by the offline Docker campaign."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

from distil_engine.core import canonical, digest
from integrations.chrome_vm.report import combine, _load
from integrations.chrome_vm.transport import command, record_browser
from scripts.vps_campaign import ROOT, ROLES, atomic, manifest, prepare, require, slot
from scripts.vps_isolated import BASE, GIB, docker, engine_args, image, memory_limit, open_directory
from scripts.vps_model import VpsModel
from scripts.vps_server import _inspect, _resources, _unchanged, identify


def probe():
    test = subprocess.run(command(probe=True), capture_output=True, timeout=300)
    markers = [line.strip() for line in test.stdout.splitlines() if b"DISTIL_" in line]
    require(test.returncode == 0 and len(markers) == 1 and
            re.fullmatch(rb"DISTIL_PROBE:PASS [1-9][0-9]* [1-9][0-9]* [0-9a-f]{64}", markers[0]),
            "Chromium guest precheck failed")
    print(markers[0].decode("ascii"), flush=True)


def worker():
    os.umask(0o077)
    config = json.load(sys.stdin)
    root, out = Path("/primary"), Path("/results")
    fixtures, skills, policy = prepare()
    primary = _load(root, policy)
    require(primary["models"] == config["models"] and
            primary["policy"]["engine_image"] == config["engine_image"], "Baseline changed")
    policy.update(browser_vm="tcg-v1-chromium-180s", primary_run=digest(primary),
                  tools_image=config["tools_image"], engine_image=config["engine_image"])
    run = manifest(out, policy, config["models"])
    status = combine(root, out)
    atomic(out / "combined.json", status)
    role = config["role"]
    if role == "verify":
        for name, result in status["models"].items():
            print("SUMMARY", name, result["verified_records"], result["passed"],
                  result["skills_3_of_3"], result["missing"], flush=True)
        return
    require(role in ROLES, "Unknown role")
    model = VpsModel(8080, role, config["auth"])
    deadline = time.monotonic() + 600
    while not model.ready():
        if time.monotonic() >= deadline:
            raise TimeoutError("Model did not start")
        time.sleep(2)
    for f in fixtures:
        if f.get("executor") != "browser" or (out / role / slot(f)).exists():
            continue
        row = record_browser(out, run, role, f, skills, model)
        print(role, slot(f), row["status"], row.get("error", ""), flush=True)
        atomic(out / "combined.json", combine(root, out))


def main(args):
    os.umask(0o077)
    out, primary = args.out.absolute(), args.primary.absolute()
    for path in (out, primary):
        require(path.is_dir() and not path.is_symlink() and path.stat().st_uid == 10001
                and not (path.stat().st_mode & 0o077), "Expected private worker directories")
    require(not out.samefile(primary) and not out.resolve().is_relative_to(primary.resolve())
            and not primary.resolve().is_relative_to(out.resolve()), "Separate outputs required")
    require(args.lock.is_file(), "Missing shared lock")
    tools, engine = image(args.tools), image(args.engine)
    worker_args = [*BASE, "-i", "--user=10001:10001", "--cpus=1.8", "--memory=3000m",
                   "--memory-swap=3000m", "--workdir=/work"]
    # /work comes from the immutable VM tools image. The primary evidence is read only.
    with open_directory(out) as fd, args.lock.open("rb") as shared:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        print("WAITING_FOR_SHARED_INFERENCE", flush=True)
        fcntl.flock(shared, fcntl.LOCK_EX)
        with open_directory(primary) as src:
            fcntl.flock(src, fcntl.LOCK_SH | fcntl.LOCK_NB)
            require((primary / "run.json").is_file(), "No baseline yet")
            docker([*worker_args, "--network=none", tools, "python3", "-B", "-m",
                    "integrations.chrome_vm.host", "--probe"])
            return complete(args, primary, out, worker_args, tools, engine)


def complete(args, primary, out, worker_args, tools, engine):
    paths = {r: getattr(args, r).absolute() for r in ROLES}
    binary = args.binary.absolute()
    inspected = {r: _inspect(r, paths[r], binary) for r in ROLES}
    models = identify(paths, binary)
    fixtures, _, _ = prepare()
    browser = [f for f in fixtures if f.get("executor") == "browser"]
    require(len(browser) == 6, "Unexpected browser coverage")
    def run(role, network="none", key=""):
        payload = canonical(dict(role=role, tools_image=tools, engine_image=engine,
                                 auth=key, models=models))
        docker([*worker_args, "--network=" + network, "-v", str(primary) + ":/primary:ro",
                "-v", str(out) + ":/results:rw", tools, "python3", "-B", "-u",
                "-m", "integrations.chrome_vm.host", "--worker"], text=True, input=payload)
    run("verify")
    for role in ROLES:
        if all((out / role / slot(f)).exists() for f in browser):
            continue
        files, stamps = inspected[role]
        _unchanged(files, stamps)
        available, _ = _resources()
        limit = memory_limit(models[role]["bytes"], available - GIB)
        if limit is None:
            print("INSUFFICIENT_MEMORY", role, flush=True)
            continue
        key = secrets.token_urlsafe(32)
        cid = docker(engine_args(files, role, engine, limit), capture_output=True,
                     text=True, env=dict(os.environ, LLAMA_API_KEY=key)).stdout.strip()
        require(re.fullmatch(r"[a-f0-9]{64}", cid), "Invalid ephemeral engine ID")
        try:
            print("START_BROWSER", role, flush=True)
            run(role, "container:" + cid, key)
        except subprocess.CalledProcessError as exc:
            print("BROWSER_WORKER_ERROR", role, exc.returncode, flush=True)
        finally:
            if docker(["ps", "-q", "--no-trunc", "--filter", "id=" + cid],
                      text=True, capture_output=True).stdout.strip() == cid:
                docker(["stop", "-t", "30", cid], stdout=subprocess.DEVNULL)
        _unchanged(files, stamps)
        run("verify")
    return 0 if json.loads((out / "combined.json").read_text())["all_automated_checks_passed"] else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--probe"]:
        probe()
    elif sys.argv[1:] == ["--worker"]:
        worker()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        for name in (*ROLES, "binary", "primary", "out", "lock"):
            parser.add_argument("--" + name, type=Path, required=True)
        for name in ("engine", "tools"):
            parser.add_argument("--" + name, required=True)
        raise SystemExit(main(parser.parse_args()))

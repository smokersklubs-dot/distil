"""Private Docker execution with distinct processes for model weights and delivery checks.

The host binds only local files, grants no network to either container and reuses
the inference scheduler's existing lock. No SDK, remote daemon or credentials.
"""
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

from distil_engine.core import canonical
from scripts.vps_campaign import ROLES, ROOT, atomic, compare, manifest, prepare, record, require, slot
from scripts.vps_model import VpsModel
from scripts.vps_server import _inspect, _resources, _unchanged, identify

BASE = ["run", "--pull=never", "--rm", "--read-only", "--cap-drop=ALL",
        "--security-opt=no-new-privileges", "--pids-limit=220", "--tmpfs",
        "/tmp:rw,nosuid,nodev,size=650m"]
GIB = 1024 ** 3


def memory_limit(weight_bytes, available):
    """Reserve room outside the engine for the worker and other services."""
    require(type(weight_bytes) is int and weight_bytes > 0, "Invalid weight size")
    limit = max(22, (weight_bytes + GIB - 1) // GIB + 3)
    if limit > 29 or (limit + 4) * GIB > available:
        return None
    return limit


def transport_failed(result):
    row = result["row"]
    # V5 parses the first draft during the inference stage. If its generation
    # finished and no second request was attempted, keep the failing receipt
    # but continue with the other cases, without retrying this answer.
    return (row.get("error") == "inference_error"
            and (not result["calls"] or "review_prompt_hash" in row))


def docker(args, **kw):
    return subprocess.run(["docker", "--host=unix:///var/run/docker.sock", *args],
                          check=True, **kw)


def image(name):
    value = docker(["image", "inspect", "--format", "{{.Id}}", name],
                   capture_output=True, text=True).stdout.strip()
    require(re.fullmatch("sha256:[0-9a-f]{64}", value), "Expected a local Docker image")
    return value


def scope(checks):
    from scripts.vps_precheck import ADVICE
    require(set(checks) == set(ADVICE) and all(type(v) is bool for v in checks.values()),
            "Invalid infrastructure report")
    failed = {k for k, v in checks.items() if not v}
    require(failed <= {"chromium", "browser_events"}, "Missing non-browser executors")
    return {"browser"} if failed else set()


def worker():
    from scripts.vps_precheck import check_environment
    os.umask(0o077)
    out = Path("/results")
    config = json.load(sys.stdin)
    fixtures, skills, policy = prepare()
    policy.update(config["images"])
    run = manifest(out, policy, config["models"])
    role = config["role"]
    if role == "verify":
        status = compare(out, run, fixtures, skills)
        atomic(out / "comparison.json", status)
        print(canonical(status), flush=True)
        return 0 if status["all_automated_checks_passed"] else 10
    require(role in ROLES, "Unknown role")
    checks = check_environment(out)
    deferred = scope(checks)
    if deferred:
        print("DEFER_BROWSER", role, flush=True)
    model = VpsModel(8080, role, config["auth"])
    deadline = time.monotonic() + 600
    while not model.ready():
        if time.monotonic() >= deadline:
            raise TimeoutError("Local model not ready")
        time.sleep(2)
    print("READY", role, flush=True)
    compare(out, run, fixtures, skills)
    for f in fixtures:
        if f.get("executor") in deferred or (out / role / slot(f)).exists():
            continue
        result = record(out, run, role, f, skills, model)
        row = result["row"]
        print(role, slot(f), row["status"], row.get("error", ""), row.get("error_type", ""),
              round(result["wall_ns"] / 1e9, 2), flush=True)
        if transport_failed(result):
            # Never keep adding requests to an unresponsive or incompatible endpoint.
            return 2
    return 0


def engine_args(files, role, engine_image, limit=22):
    binary, *parts = files
    require(binary.name == "llama-server" and not binary.is_symlink(),
            "The fingerprint must identify the mounted llama-server")
    require(type(limit) is int and 4 <= limit <= 29, "Invalid engine limit")
    args = [*BASE, "-d", "--network=none", f"--memory={limit}g", f"--memory-swap={limit}g", "--cpus=4",
            "-e", "LLAMA_API_KEY", "-e", "LD_LIBRARY_PATH=/runtime", "-e", "HOME=/tmp",
            "-v", str(binary.parent) + ":/runtime:ro"]
    for part in parts:
        args += ["-v", str(part) + ":/weights/" + part.name + ":ro"]
    return args + ["--entrypoint", "/runtime/llama-server", engine_image, "--offline",
                   "-m", "/weights/" + parts[0].name, "--alias", role, "--no-webui",
                   "--host", "127.0.0.1", "--port", "8080", "-ngl", "0", "-np", "1",
                   "-t", "4", "-tb", "4", "-c", "4096", "--load-mode", "mmap",
                   "--lazy-mode", "on", "--reasoning-budget", "0", "--no-reasoning-preserve"]


@contextmanager
def open_directory(out):
    fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    try:
        yield fd
    finally:
        os.close(fd)


def main(args):
    out = args.out.absolute()
    lock = args.lock.absolute()
    require(out.is_dir() and not out.is_symlink() and out.stat().st_mode & 0o077 == 0 and
            out.stat().st_uid == 10001 and lock.is_file(), "Private output or lock unavailable")
    source = args.source.absolute()
    for path in [p for d in ("scripts", "distil_engine") for p in (ROOT / d).rglob("*.py")]:
        require(path.read_bytes() == (source / path.relative_to(ROOT)).read_bytes(), "Inconsistent source")
    tools, engine = image(args.tools), image(args.engine)
    images = {"tools_image": tools, "engine_image": engine}
    sandbox = [*BASE, "-i", "--user=10001:10001", "--cpus=1", "--memory=1600m",
               "--memory-swap=1600m", "-v", str(source) + ":/work:ro", "-v", str(out) + ":/results:rw",
               "--workdir=/work"]
    try:
        probe = docker([*sandbox, "--network=none", tools, "python3", "-m", "scripts.vps_precheck",
                        "/results"], text=True, capture_output=True).stdout
    except subprocess.CalledProcessError as e:
        if e.returncode != 1 or not e.stdout:
            raise
        probe = e.stdout
    print(probe, flush=True)
    deferred = scope(json.loads(probe)["checks"])
    paths = {r: getattr(args, r).absolute() for r in ROLES}
    binary = args.binary.absolute()
    with lock.open("rb") as shared, open_directory(out) as directory:
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        print("WAITING_FOR_SHARED_INFERENCE", flush=True)
        fcntl.flock(shared, fcntl.LOCK_EX)
        print("FINGERPRINTING", flush=True)
        inspected = {r: _inspect(r, paths[r], binary) for r in ROLES}
        models = identify(paths, binary)
        for role in ROLES:
            print(role, models[role]["sha256"], flush=True)
        def run_worker(role, network="none", auth=""):
            data = canonical({"role": role, "models": models, "images": images, "auth": auth})
            return docker([*sandbox, "--network=" + network, tools, "python3", "-m",
                           "scripts.vps_isolated", "--worker"], text=True, input=data)
        try:
            run_worker("verify")
            return 0
        except subprocess.CalledProcessError as e:
            if e.returncode != 10 or not (out / "comparison.json").is_file():
                raise
        fixtures, _, _ = prepare()
        for role in ROLES:
            if not any(f.get("executor") not in deferred and not (out / role / slot(f)).exists()
                       for f in fixtures):
                continue
            files, stamps = inspected[role]
            _unchanged(files, stamps)
            available, _ = _resources()
            limit = memory_limit(models[role]["bytes"], available)
            if limit is None:
                print("INSUFFICIENT_MEMORY", role, available // GIB, flush=True)
                continue
            print("MEMORY_LIMIT_GIB", role, limit, flush=True)
            key = secrets.token_urlsafe(32)
            env = dict(os.environ, LLAMA_API_KEY=key)
            cid = docker(engine_args(files, role, engine, limit), capture_output=True,
                         text=True, env=env).stdout.strip()
            require(re.fullmatch("[0-9a-f]{64}", cid), "Missing temporary container ID")
            try:
                print("START", role, flush=True)
                run_worker(role, "container:" + cid, key)
            except subprocess.CalledProcessError as e:
                print("WORKER_ERROR", role, e.returncode, flush=True)
            finally:
                # The ID came from this run only. Existing containers are never stopped.
                if docker(["ps", "-q", "--no-trunc", "--filter", "id=" + cid],
                          capture_output=True, text=True).stdout.strip() == cid:
                    docker(["stop", "-t", "30", cid], stdout=subprocess.DEVNULL)
            _unchanged(files, stamps)
            try:
                run_worker("verify")
                return 0
            except subprocess.CalledProcessError as e:
                if e.returncode != 10 or not (out / "comparison.json").is_file():
                    raise
        return 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        raise SystemExit(worker())
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (*ROLES, "binary", "source", "out", "lock"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("engine", "tools"):
        parser.add_argument("--" + name, required=True)
    raise SystemExit(main(parser.parse_args()))

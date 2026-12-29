"""Attach only to a running offline DISTIL pair and queue serial rechecks.

No model is started, stopped or reconfigured here. The original controller
holds its scheduling lock and llama-server has a single inference slot.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from distil_engine.core import canonical
from integrations.recheck.report import load_primary, recheck_policy
from integrations.recheck.worker import cases
from scripts.business_model import MAX_BYTES
from scripts.vps_campaign import ROOT, ROLES, compare, manifest, prepare, require, slot
from scripts.vps_isolated import BASE, docker, engine_args, open_directory
from scripts.vps_model import _reject_constant, _unique
from scripts.vps_server import _inspect, _unchanged

CID = re.compile("[0-9a-f]{64}")
DOCKER = ["docker", "--host=unix:///var/run/docker.sock"]


def _read(args):
    return docker(args, timeout=30, text=True, capture_output=True).stdout.strip()


def metadata(cid):
    require(CID.fullmatch(cid), "Invalid container id")
    # Read a small allow-list. Never query container environment variables.
    fields = ("Image", "HostConfig.NetworkMode", "HostConfig.ReadonlyRootfs",
              "State.Running", "Mounts", "Config.Entrypoint", "Config.Cmd")
    fmt = "[" + ",".join("{{json ." + key + "}}" for key in fields) + "]"
    image, network, ro, running, mounts, start, args = json.loads(
        _read(["container", "inspect", "--format", fmt, cid]))
    binds = {m["Destination"]: (m["Source"], m["RW"]) for m in mounts if m["Type"] == "bind"}
    return image, network, ro and running, binds, start, args


def paired(primary, policy):
    ids = _read(["ps", "--no-trunc", "-q", "--filter", "volume=/results",
                 "--filter", "ancestor=" + policy["tools_image"]])
    for wid in ids.splitlines():
        image, network, live, binds, _, args = metadata(wid)
        if (live and image == policy["tools_image"] and
                binds.get("/results") == (str(primary), True) and
                binds.get("/work", ("", True))[1] is False and
                args == ["python3", "-m", "scripts.vps_isolated", "--worker"] and
                network.startswith("container:")):
            cid = network.split(":", 1)[1]
            require(CID.fullmatch(cid), "Unrecognised model id")
            return cid
    return None


def role_for(cid, policy, inspected):
    image, network, live, binds, entry, args = metadata(cid)
    require(live and network == "none" and image == policy["engine_image"]
            and entry == ["/runtime/llama-server"], "Wrong model service")
    for role, (files, stamps) in inspected.items():
        binary, *parts = files
        expected = {"/runtime": (str(binary.parent), False)}
        expected.update({"/weights/" + p.name: (str(p), False) for p in parts})
        if binds != expected:
            continue
        launch = engine_args(files, role, image)
        require(args == launch[launch.index(image)+1:], "Changed inference settings")
        _unchanged(files, stamps)
        return role
    raise ValueError("Unrecognised model mounts")


def request(cid, role, raw):
    require(CID.fullmatch(cid) and role in ROLES and len(raw) <= MAX_BYTES + 1
            and raw.endswith(b"\n"), "Invalid request")
    data = json.loads(raw.decode(), object_pairs_hook=_unique, parse_constant=_reject_constant)
    # curl 8.3+ substitutes the ephemeral local credential inside the engine.
    # Neither the host nor the sandbox receives a copy of that credential.
    cmd = ["exec", "-i", "--user=10001:10001", cid, "/usr/bin/curl", "--disable",
           "--silent", "--fail", "--noproxy", "*", "--proto", "=http", "--max-filesize",
           str(MAX_BYTES), "--variable", "%LLAMA_API_KEY", "--expand-header",
           "Authorization: Bearer {{LLAMA_API_KEY}}"]
    if data is None:
        cmd.extend(["--max-time", "10", "http://127.0.0.1:8080/v1/models"])
        body = b""
    else:
        require(isinstance(data, dict) and data.get("model") == role and
                data.get("stream") is False and data.get("temperature") == 0 and
                data.get("max_tokens") == 768 and len(data["messages"]) == 1 and
                data["messages"][0]["role"] == "user", "Unexpected generation settings")
        cmd.extend(["--max-time", "900", "--header", "Content-Type: application/json",
                    "--data-binary", "@-", "http://127.0.0.1:8080/v1/chat/completions"])
        body = raw[:-1]
    result = docker(cmd, input=body, capture_output=True, timeout=915).stdout
    require(0 < len(result) <= MAX_BYTES, "Invalid response length")
    reply = json.loads(result.decode(), object_pairs_hook=_unique, parse_constant=_reject_constant)
    require(isinstance(reply, dict) and "error" not in reply, "Model service unavailable")
    return canonical(reply).encode() + b"\n"


def sandbox(primary, out, policy, role, cid):
    command = [*DOCKER, *BASE, "-i", "--network=none", "--user=10001:10001", "--cpus=1",
               "--memory=1600m", "--memory-swap=1600m", "--workdir=/work",
               "-v", str(ROOT) + ":/work:ro", "-v", str(primary) + ":/primary:ro",
               "-v", str(out) + ":/retry:rw", policy["tools_image"],
               "python3", "-B", "-u", "-m", "integrations.recheck.worker", role]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as worker:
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


def watch(args):
    primary, out = args.primary.absolute(), args.out.absolute()
    require(primary != out and out.is_dir() and not out.is_symlink() and
            out.stat().st_uid == 10001 and out.stat().st_mode & 0o077 == 0,
            "Expected a distinct private directory")
    run = load_primary(primary)
    policy = run["policy"]
    inspected = {r: _inspect(r, getattr(args, r), args.binary) for r in ROLES}
    for role, (_, stamps) in inspected.items():
        model = run["models"][role]
        require(len(stamps)-1 == model["files"] and sum(s[2] for s in stamps[1:]) == model["bytes"]
                and all(s[4] <= (primary / "run.json").stat().st_mtime_ns for s in stamps),
                "Weights changed since primary identification")
    selected = cases(prepare()[0])
    with open_directory(out) as directory:
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        pending = {r for r in ROLES if not all((out / r / slot(f)).exists() for f in selected)}
        deadline = time.monotonic() + 72 * 3600
        while pending:
            require(time.monotonic() < deadline, "No matching primary within watch window")
            try:
                cid = paired(primary, policy)
                role = role_for(cid, policy, inspected) if cid else None
            except subprocess.CalledProcessError:
                # A primary worker can finish between ps and inspect.
                role = None
            if role in pending and any((primary / role).glob(".work-*")):
                print("PAIRED", role, flush=True)
                result = sandbox(primary, out, policy, role, cid)
                _unchanged(*inspected[role])
                require(result in (0, 10), "Recheck worker did not finish")
                pending.remove(role)
                print("DONE", role, result, flush=True)
            if pending:
                time.sleep(30)
        verified = manifest(out, recheck_policy(run))
        require(verified["models"] == run["models"] and verified["id"] != run["id"],
                "Wrong recheck model or run")
        parts = compare(out, verified, selected, prepare()[1])["models"]
        return 0 if all(p["passed"] == 3 for p in parts.values()) else 10


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("primary", "out", "binary", *ROLES):
        parser.add_argument("--" + name, type=Path, required=True)
    os.umask(0o077)
    try:
        raise SystemExit(watch(parser.parse_args()))
    except Exception as exc:
        print("RECHECK_STOP", type(exc).__name__, getattr(exc, "returncode", "-"), file=sys.stderr)
        raise SystemExit(2)

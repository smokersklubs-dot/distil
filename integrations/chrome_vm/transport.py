"""One private QEMU process. No network adapter, host disks or acceleration."""
import base64
import json
import os
from pathlib import Path
import select
import subprocess
import tempfile
import time

from distil_engine.core import canonical, digest
from scripts.vps_campaign import (REVISION, QUALIFICATION, atomic, hashes, prompt_for, require,
                                  schema_for, slot, verify_record)
from scripts.verify_business_reports import contract

MAX_RESPONSE = 2_000_000


def command(probe=False, *, initrd=None):
    require(initrd in (None, "/tmp/guest.cpio"), "Invalid guest archive")
    boot = "console=ttyS0 quiet rdinit=/init panic=1"
    if probe:
        boot += " distil.probe=1"
    return ["qemu-system-x86_64", "-accel", "tcg", "-cpu", "max", "-m", "2200",
            "-smp", "2", "-kernel", "/vm/kernel", "-initrd", initrd or "/vm/root.cpio",
            "-display", "none", "-nic", "none", "-serial", "stdio", "-monitor", "none",
            "-no-reboot", "-append", boot]


def read_frame(proc, kind, timeout=260):
    end = time.monotonic() + timeout
    data = bytearray()
    while len(data) <= MAX_RESPONSE:
        left = end - time.monotonic()
        if left <= 0 or not select.select([proc.stdout], [], [], left)[0]:
            raise TimeoutError("Guest timed out waiting for " + kind)
        block = os.read(proc.stdout.fileno(), 65536)
        if not block:
            raise RuntimeError("Premature VM shutdown during " + kind)
        data.extend(block)
        require(len(data) <= MAX_RESPONSE, "Oversized guest packet")
        while b"\n" in data:
            line, _, data = data.partition(b"\n")
            if b"DISTIL_FAILURE" in line:
                raise RuntimeError("Guest rejected " + kind)
            if line.strip().startswith(kind.encode()):
                return line.decode("ascii").strip().split()[1:]
    raise ValueError("Invalid VM frame")


def start(initrd=None):
    return subprocess.Popen(command(initrd=initrd), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, bufsize=0, close_fds=True)


def exchange(model, f, skill, *, initrd=None):
    prompt = prompt_for(skill, f, REVISION)
    schema = schema_for(f)
    proc = start(initrd)
    try:
        read_frame(proc, "DISTIL_READY")
        proc.stdin.write((slot(f) + "\n").encode())
        require(read_frame(proc, "DISTIL_QUERY") == [digest(prompt), digest(schema)],
                "The VM generated a different prompt")
        text = model(prompt, response_format=schema)
        packet = canonical({"text": text, "receipt": model.receipt}).encode()
        message = base64.b64encode(packet) + b"\n"
        require(len(message) <= 8192 and proc.stdin.write(message) == len(message),
                "Incomplete guest message")
        result, = read_frame(proc, "DISTIL_RESULT")
        reply = json.loads(base64.b64decode(result, validate=True))
        require(set(reply) == {"row", "files"}, "Malformed result")
        return text, reply
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        proc.stdin.close()
        proc.stdout.close()


def unpack(folder, files, f):
    _, allowed = contract(f)
    require(f.get("executor") == "browser" and set(files) <= allowed, "Unexpected artifact")
    for name, encoded in files.items():
        data = base64.b64decode(encoded, validate=True)
        if name.endswith(".png"):
            require(data.startswith(b"\x89PNG\r\n\x1a\n"), "Invalid capture")
        with (folder / name).open("xb") as stream:
            stream.write(data)


def record_browser(out, run, role, f, skills, model, *, initrd=None):
    require(f.get("executor") == "browser", "Unexpected executor")
    root = out / role
    root.mkdir(exist_ok=True, mode=0o700)
    name = slot(f)
    require(not root.is_symlink() and not (root / name).exists(), "Already recorded")
    with tempfile.TemporaryDirectory(dir=root, prefix=".work-") as directory:
        stage = Path(directory) / "trial"
        folder = stage / "artifacts" / name
        folder.mkdir(parents=True)
        started = time.monotonic_ns()
        first = len(model.calls)
        raw, response = exchange(model, f, skills[f["skill_id"]], initrd=initrd)
        elapsed = time.monotonic_ns() - started
        require(len(model.calls) == first + 1 and response["row"]["model_completed"],
                "Missing local inference")
        unpack(folder, response["files"], f)
        row = dict(response["row"], qualification=QUALIFICATION, artifact_hashes=hashes(folder))
        evidence = {"run": digest(run), "role": role, "weights": run["models"][role]["sha256"],
                    "calls": model.calls[first:], "wall_ns": elapsed, "row": row}
        atomic(stage / "answers.json", [raw])
        atomic(stage / "receipt.json", evidence)
        verify_record(stage, run, role, f, skills)
        stage.rename(root / name)
        return row

"""Private, temporary Linux CPU server for an already installed local GGUF.

No downloads and no persistent process configuration. The published model
digest is SHA-256 of concatenated shard bytes in llama.cpp's numerical order.
"""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import secrets
import socket
import stat
import subprocess
import tempfile
import time

from distil_engine.core import DistilError
from scripts.vps_model import VpsModel


ROLES = ("qwen", "venus", "muse")
_SHARD = re.compile(r"(.+)-([0-9]{5})-of-([0-9]{5})\.gguf", re.I)
_START_TIMEOUT = 300
_MIB = 1024 ** 2
_RESERVE = 1280 * _MIB


class ModelUnavailable(DistilError):
    """The host cannot start this model within its resource or startup limits."""


def _family(role, path):
    # Quantisation-only filenames may live directly beneath a family directory.
    name = (path.parent.name + "/" + path.stem).casefold()
    venus = re.search(r"(?<![a-z])venus(?![a-z])", name)
    muse = re.search(r"(?<![a-z])muse[ ._-]*glimmer[ ._-]*v?1[._-]5(?![0-9])", name)
    qwen = re.search(r"(?<![a-z])qwen(?![a-z])", name)
    # A fine-tune may also include the base model's family in its name.
    if role == "qwen" and qwen and not (venus or muse):
        return
    if role == "venus" and venus and not muse:
        return
    if role == "muse" and muse and not venus:
        return
    raise DistilError("Inconsistent local model family")


def _parts(role, path):
    path = Path(path).absolute()
    _family(role, path)
    if path.suffix.casefold() != ".gguf":
        raise DistilError("Expected a local GGUF model")
    split = _SHARD.fullmatch(path.name)
    if not split:
        if re.search(r"-[0-9]+-of-", path.name, re.I):
            raise DistilError("Malformed GGUF shard name")
        return [path]
    prefix, index, count = split.groups()
    if int(index) != 1 or int(count) < 1:
        raise DistilError("Supply the first GGUF shard")
    return [path.with_name(f"{prefix}-{n:05d}-of-{count}{path.suffix}")
            for n in range(1, int(count) + 1)]


def _stamp(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _inspect(role, path, binary):
    parts = _parts(role, path)
    binary = Path(binary).absolute()
    info = binary.stat()
    if (not stat.S_ISREG(info.st_mode) or info.st_size <= 0 or not os.access(binary, os.X_OK)
            or info.st_mode & (stat.S_ISUID | stat.S_ISGID)):
        raise DistilError("An executable nonprivileged local server is required")
    files = [binary, *parts]
    stamps = []
    for item in files:
        info = item.stat()
        if not stat.S_ISREG(info.st_mode) or not info.st_size:
            raise DistilError("Missing or invalid local file")
        stamps.append(_stamp(info))
    if len({s[:2] for s in stamps}) != len(stamps):
        raise DistilError("Repeated local shard or executable")
    return files, stamps


def _unchanged(files, stamps):
    if any(_stamp(item.stat()) != stamp for item, stamp in zip(files, stamps)):
        raise DistilError("Local files changed during the run")


def _fingerprint(files, stamps):
    model_hash, binary_hash = hashlib.sha256(), hashlib.sha256()
    for i, (file, stamp) in enumerate(zip(files, stamps)):
        checksum = model_hash if i else binary_hash
        with file.open("rb") as stream:
            if _stamp(os.fstat(stream.fileno())) != stamp:
                raise DistilError("Local file replaced while opening")
            header = stream.read(4)
            if i and header != b"GGUF":
                raise DistilError("Invalid GGUF magic")
            checksum.update(header)
            while chunk := stream.read(4 * _MIB):
                checksum.update(chunk)
            if stream.tell() != stamp[2] or _stamp(os.fstat(stream.fileno())) != stamp:
                raise DistilError("Local file changed while hashing")
    _unchanged(files, stamps)
    return {"sha256": model_hash.hexdigest(), "binary_sha256": binary_hash.hexdigest(),
            "bytes": sum(s[2] for s in stamps[1:]), "files": len(files) - 1}


def identify(paths: dict[str, Path], binary: Path) -> dict:
    """Fingerprint exactly three roles. Shared secondary shards are permitted."""
    if not isinstance(paths, dict) or set(paths) != set(ROLES):
        raise DistilError("Expected all three local model roles")
    try:
        inspected = {role: _inspect(role, paths[role], binary) for role in ROLES}
        if len({stamps[1][:2] for _, stamps in inspected.values()}) != len(ROLES):
            raise DistilError("Models must use distinct first files")
        result = {role: _fingerprint(*pair) for role, pair in inspected.items()}
        if len({v["sha256"] for v in result.values()}) != len(ROLES):
            raise DistilError("Repeated model weights")
        if len({v["binary_sha256"] for v in result.values()}) != 1:
            raise DistilError("Server binary changed during identification")
        return result
    except (OSError, OverflowError):
        raise DistilError("Cannot verify all local files") from None


def _groups(root, membership):
    # Cover both the visible namespace root and stricter ancestor limits.
    groups = {root, root / "memory", root / "cpu"}
    if membership.is_file():
        for line in membership.read_text().splitlines():
            _, controllers, relative = line.split(":", 2)
            for controller in (controllers.split(",") if controllers else [""]):
                if controller not in ("", "memory", "cpu"):
                    continue
                group = root / controller
                for part in Path(relative).parts:
                    if part not in ("/", ".", ".."):
                        group /= part
                        groups.add(group)
    return groups


def _resources(meminfo=Path("/proc/meminfo"), root=Path("/sys/fs/cgroup"),
               membership=Path("/proc/self/cgroup")):
    value = re.search(r"^MemAvailable:\s+([0-9]+) kB$", meminfo.read_text(), re.M)
    if not value:
        raise DistilError("Cannot establish available RAM")
    available = int(value[1]) * 1024
    threads = min(4, len(os.sched_getaffinity(0)))
    for group in _groups(root, membership):
        for cap, used in (("memory.max", "memory.current"), ("memory.high", "memory.current"),
                          ("memory.limit_in_bytes", "memory.usage_in_bytes")):
            if not (group / cap).is_file():
                continue
            limit = (group / cap).read_text().strip()
            if limit == "max":
                continue
            # Streaming GGUF hashes can populate the page cache. Only credit
            # inactive file pages that can be discarded without swapping.
            reclaim = 0
            stats = group / "memory.stat"
            if stats.is_file():
                reclaim = int(dict(line.split() for line in stats.read_text().splitlines())
                              .get("inactive_file", 0))
            current = int((group / used).read_text())
            available = min(available, int(limit) - max(0, current - reclaim))
        if (group / "cpu.max").is_file():
            quota, period = (group / "cpu.max").read_text().split()
            if quota != "max":
                threads = min(threads, max(1, int(quota) // int(period)))
        elif (group / "cpu.cfs_quota_us").is_file():
            quota = int((group / "cpu.cfs_quota_us").read_text())
            if quota > 0:
                period = int((group / "cpu.cfs_period_us").read_text())
                threads = min(threads, max(1, quota // period))
    return available, threads


def _port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _owns_listener(pid, port):
    # The port was released before exec. Verify the child owns the listener
    # before even the first authenticated readiness request.
    proc = Path("/proc") / str(pid)
    target = f"0100007F:{port:04X}"
    try:
        sockets = set()
        for line in (proc / "net/tcp").read_text().splitlines()[1:]:
            columns = line.split()
            if len(columns) >= 10 and columns[1] == target and columns[3] == "0A":
                sockets.add("socket:[" + columns[9] + "]")
        if sockets:
            for descriptor in (proc / "fd").iterdir():
                try:
                    if os.readlink(descriptor) in sockets:
                        return True
                except FileNotFoundError:
                    continue
    except OSError:
        return False
    return False


def _stop(child):
    if child.poll() is not None:
        return
    child.terminate()
    try:
        child.wait(timeout=15)
    except subprocess.TimeoutExpired:
        child.kill()
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            raise DistilError("Temporary server failed to stop") from None


def _launch(files, port, role, key, work, threads):
    count = str(threads)
    # No inherited shell, proxy, credentials, server flags or GPU configuration.
    env = {"HOME": work, "TMPDIR": work, "PATH": "/usr/bin:/bin", "LC_ALL": "C",
           "LLAMA_API_KEY": key, "HF_HUB_OFFLINE": "1", "CUDA_VISIBLE_DEVICES": "",
           "LLAMA_ARG_CACHE_RAM": "0", "OMP_NUM_THREADS": count, "OPENBLAS_NUM_THREADS": "1"}
    args = ["/usr/bin/nice", "-n", "10", str(files[0]), "--model", str(files[1]),
            "--host", "127.0.0.1", "--port", str(port), "--alias", role, "--offline",
            "--ctx-size", "4096", "-np", "1", "--threads", count, "--threads-batch", count,
            "--threads-http", "1", "--n-gpu-layers", "0", "--device", "none",
            "--batch-size", "256", "--ubatch-size", "128", "--no-webui"]
    return subprocess.Popen(args, env=env, cwd=work, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            close_fds=True, start_new_session=True)


@contextmanager
def serve(role, path, binary, identity):
    """Run one private server per Linux user. Never attach to a running service."""
    if os.getuid() == 0 or os.geteuid() == 0:
        raise DistilError("Run the temporary server as an unprivileged user")
    # Abstract sockets automatically release the per-user lock on process exit.
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as guard:
        try:
            guard.bind(b"\0distil-gguf-" + str(os.geteuid()).encode())
        except OSError:
            raise DistilError("Cannot reserve an exclusive temporary model session") from None
        try:
            files, stamps = _inspect(role, path, binary)
            available, threads = _resources()
            required = sum(s[2] for s in stamps[1:]) + _RESERVE
            if available < required or not 1 <= threads <= 4:
                raise ModelUnavailable("Insufficient CPU or RAM for the local model")
            if (not isinstance(identity, dict) or type(identity.get("files")) is not int
                    or type(identity.get("bytes")) is not int or _fingerprint(files, stamps) != identity):
                raise DistilError("Model or executable fingerprint changed")
            port, key = _port(), secrets.token_urlsafe(32)
        except (OSError, OverflowError, ZeroDivisionError):
            raise DistilError("Cannot verify local model resources") from None
        with tempfile.TemporaryDirectory(prefix="distil-gguf-") as work:
            try:
                child = _launch(files, port, role, key, work, threads)
            except OSError:
                raise DistilError("Temporary local server could not start") from None
            try:
                model = VpsModel(port, role, key)
                deadline = time.monotonic() + _START_TIMEOUT
                while time.monotonic() < deadline:
                    if child.poll() is not None:
                        raise ModelUnavailable("Temporary server exited before readiness")
                    if _owns_listener(child.pid, port) and model.ready():
                        break
                    time.sleep(0.5)
                else:
                    raise ModelUnavailable("Temporary model startup timed out")
                try:
                    _unchanged(files, stamps)
                    if child.poll() is not None or not _owns_listener(child.pid, port):
                        raise DistilError("Temporary server identity unavailable")
                    if _resources()[0] < 256 * _MIB:
                        raise ModelUnavailable("Not enough RAM left for the local checks")
                except OSError:
                    raise DistilError("Cannot verify the temporary model session") from None
                yield model
                try:
                    _unchanged(files, stamps)
                except OSError:
                    raise DistilError("Local files unavailable after inference") from None
            finally:
                _stop(child)

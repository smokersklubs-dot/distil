"""Linux executor precheck. No installation, model call, or business trial.

Pass an existing output directory or the planned location of a new one. The
checks create disposable synthetic files and never create the output directory.
Storage and RAM margins cover local tools, not model loading or concurrency.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(ROOT))
MIB = 1024 ** 2
OUTPUT_BYTES = 64 * MIB
TEMP_BYTES = 128 * MIB
MEMORY_BYTES = 256 * MIB

# Fixed messages only. Raw tool output, environment, paths and host identifiers
# must not be copied into receipts, even when a subprocess exits unsuccessfully.
ADVICE = {
    "linux_python": "Utiliser Python 3.10+ sous Linux avec posix_spawn et les tubes de communication.",
    "output_writable": "Choisir un dossier de travail accessible en écriture, hors lien symbolique.",
    "disk_space": "Prévoir 64 Mio libres pour les résultats et 128 Mio pour le répertoire temporaire.",
    "memory_available": "Vérifier MemAvailable et le plafond mémoire du conteneur. Réserver 256 Mio aux outils locaux.",
    "sqlite_zip": "Vérifier sqlite3, la copie de base et la restitution ZIP dans le dossier de travail.",
    "git_apply": "Rendre Git disponible et vérifier git apply et son annulation dans un dossier temporaire.",
    "seo_loopback": "Autoriser un serveur HTTP éphémère et ses connexions sur la boucle locale IPv4.",
    "chromium": "Vérifier que google-chrome, chromium ou chromium-browser démarre et annonce sa version.",
    "browser_events": "Lancer Chromium avec un utilisateur non privilégié et vérifier le bac à sable, le mode sans écran et les tubes DevTools.",
    "ffmpeg": "Vérifier que ffmpeg est exécutable et accessible dans le PATH.",
    "ffprobe": "Vérifier que ffprobe est exécutable et accessible dans le PATH.",
    "png": "Vérifier le décodage PPM, l’encodage PNG et la relecture par ffprobe.",
    "webp": "Vérifier le décodage PPM, l’encodage WebP et la relecture par ffprobe.",
    "h264": "Vérifier le filtre lavfi color, libx264, yuv420p et la lecture MP4 avec ffprobe.",
    "espeak": "Vérifier la disponibilité de espeak-ng ou espeak dans le PATH.",
    "voice_fr": "Vérifier la voix française et la création d’un WAV avec la voix fr.",
    "voice_en": "Vérifier la voix anglaise et la création d’un WAV avec la voix en.",
}


def _succeeds(probe, *args):
    try:
        return probe(*args) is True
    except Exception:
        # Keep collecting independent failures. The CLI reports a static remedy.
        return False


def _work_parent(path):
    path = Path(path).absolute()
    while not path.exists() and not path.is_symlink():
        if path == path.parent:
            raise OSError("Unavailable filesystem")
        path = path.parent
    if path.is_symlink() or not path.is_dir():
        raise OSError("Unsafe output directory")
    return path.resolve()


def _write_probe(path):
    with tempfile.TemporaryDirectory(dir=_work_parent(path)) as work:
        sample = Path(work) / "probe"
        sample.write_bytes(b"distil")
        return sample.read_bytes() == b"distil"


def _disk(path):
    output = _work_parent(path)
    temp = Path(tempfile.gettempdir())
    if output.stat().st_dev == temp.stat().st_dev:
        return shutil.disk_usage(output).free >= OUTPUT_BYTES + TEMP_BYTES
    return (shutil.disk_usage(output).free >= OUTPUT_BYTES
            and shutil.disk_usage(temp).free >= TEMP_BYTES)


def _memory(meminfo=Path("/proc/meminfo"), cgroups=Path("/sys/fs/cgroup"),
            membership=Path("/proc/self/cgroup")):
    line = next(s for s in meminfo.read_text().splitlines() if s.startswith("MemAvailable:"))
    _, value, unit = line.split()
    if unit != "kB":
        return False
    available = int(value) * 1024
    # Account for the tighter of host availability and exposed cgroup limits.
    # A namespace may expose only the current cgroup at the mount point.
    groups = {cgroups, cgroups / "memory"}
    if membership.exists():
        for entry in membership.read_text().splitlines():
            _, controllers, relative = entry.split(":", 2)
            if controllers and "memory" not in controllers.split(","):
                continue
            root = cgroups / "memory" if controllers else cgroups
            current = root
            for part in Path(relative).parts:
                if part in ("/", ".", ".."):
                    continue
                current = current / part
                groups.add(current)
    for folder in groups:
        for maximum, usage in (("memory.max", "memory.current"),
                               ("memory.limit_in_bytes", "memory.usage_in_bytes")):
            cap = folder / maximum
            if cap.is_file():
                limit = cap.read_text().strip()
                if limit != "max":
                    available = min(available, int(limit) - int((folder / usage).read_text()))
    return available >= MEMORY_BYTES


def _version(names, option):
    for name in names:
        executable = shutil.which(name)
        if executable:
            try:
                result = subprocess.run([executable, option], stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        timeout=10)
            except (OSError, subprocess.SubprocessError):
                continue
            if result.returncode == 0:
                return True
    return False


def _storage(path):
    from scripts.business_artifacts import execute
    from scripts.business_storage import enrich
    from operator import eq
    with tempfile.TemporaryDirectory(dir=_work_parent(path)) as work:
        cases = [
            ("backup", {"files": {"probe.txt": "VPS unit"}, "fault": "none"},
             {"create": True, "verify_restore": True, "files": ["probe.txt"], "report": "ready"}),
            ("migration", {"authorized": True, "backup_verified": True, "rows": [["PROBE", "EXAMPLE"]]},
             {"backup": True, "copy": True, "verify": True, "cutover": False}),
        ]
        for kind, data, plan in cases:
            fixture = {"executor": kind, "input": data, "expected": plan}
            checks = execute(fixture, plan, Path(work), eq)
            if not checks or not all(checks.values()):
                return False
            checks = enrich(fixture, plan, Path(work))
            if not checks or not all(checks.values()):
                return False
    return True


def _git():
    from scripts.business_regression import AFTER, BEFORE, DIFF, apply_diff, encoded
    with tempfile.TemporaryDirectory() as work:
        root = Path(work).resolve()
        target = root / "config.json"
        target.write_bytes(encoded(BEFORE))
        return (apply_diff(root, DIFF) and target.read_bytes() == encoded(AFTER)
                and apply_diff(root, DIFF, reverse=True) and target.read_bytes() == encoded(BEFORE))


def _loopback():
    from scripts.business_seo import crawl
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        for name in ("before.html", "after.html", "target.html"):
            (path / name).write_text('<title>Probe</title><a href="target.html">Local</a>')
        audit = crawl(path)
        return all(audit[phase]["defects"] == [] for phase in ("before", "after"))


def _artifact(name):
    from operator import eq
    from scripts.business_artifacts import execute
    if name in ("png", "webp"):
        kind = "image"
        data = {"width": 64, "height": 32, "format": name, "background": "#CDE012"}
        plan = dict(data, render=True)
    elif name == "h264":
        kind = "video"
        data = {"width": 64, "height": 32, "seconds": 1}
        plan = dict(data, codec="h264", render=True, audio=False)
    elif name in ("voice_fr", "voice_en"):
        kind = "voice"
        data = {"language": name[-2:], "text": "Test local.", "client": "PROBE"}
        plan = dict(data, render=True, production_validated=False)
    elif name == "browser_events":
        kind = "browser"
        data = {"case": "invalid", "quantity": -23}
        plan = dict(case="invalid", label=True, keyboard=True, error_text=True, confirm_delete=True)
    else:
        raise ValueError("Unknown infrastructure probe")
    with tempfile.TemporaryDirectory() as work:
        fixture = {"executor": kind, "input": dict(data, authorized=True), "expected": plan}
        checks = execute(fixture, plan, Path(work), eq)
        return bool(checks) and all(value is True for value in checks.values())


def _isolated(name):
    # The browser inherits the child's descriptors. Silence them outside the
    # process, without redirecting the caller's logs or disabling the sandbox.
    result = subprocess.run([sys.executable, "-B", "-m", "scripts.vps_precheck", "--probe", name],
                            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, timeout=100)
    return result.returncode == 0


def check_environment(path: Path) -> dict[str, bool]:
    """Exercise infrastructure alone. No model, source preflight or trial scoring."""
    checks = {
        "linux_python": sys.platform == "linux" and sys.version_info >= (3, 10)
                        and hasattr(os, "posix_spawn") and hasattr(os, "POSIX_SPAWN_DUP2"),
        "output_writable": _succeeds(_write_probe, path),
        "disk_space": _succeeds(_disk, path),
        "memory_available": _succeeds(_memory),
        "git_apply": _succeeds(_git),
        "seo_loopback": _succeeds(_isolated, "seo_loopback"),
        "chromium": _succeeds(_version, ("google-chrome", "chromium", "chromium-browser"), "--version"),
        "ffmpeg": _succeeds(_version, ("ffmpeg",), "-version"),
        "ffprobe": _succeeds(_version, ("ffprobe",), "-version"),
        "espeak": _succeeds(_version, ("espeak-ng", "espeak"), "--version"),
    }
    checks["sqlite_zip"] = checks["output_writable"] and _succeeds(_storage, path)
    checks["browser_events"] = checks["chromium"] and _succeeds(_isolated, "browser_events")
    for codec in ("png", "webp", "h264"):
        checks[codec] = checks["ffmpeg"] and checks["ffprobe"] and _succeeds(_artifact, codec)
    for language in ("voice_fr", "voice_en"):
        checks[language] = checks["espeak"] and _succeeds(_artifact, language)
    return checks


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument("--probe", choices=["browser_events", "seo_loopback"], help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.probe:
        ok = _succeeds(_loopback) if args.probe == "seo_loopback" else _succeeds(_artifact, args.probe)
        return 0 if ok else 1
    checks = check_environment(args.path)
    print(json.dumps({"checks": checks, "actions": {k: ADVICE[k] for k, ok in checks.items() if not ok},
                      "business_trials_executed": 0, "model_calls": 0}, ensure_ascii=False))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

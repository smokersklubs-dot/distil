"""One real, sandboxed browser exercise per disposable Linux guest.

The host keeps model weights and credentials. Only the pinned fixture ID and
one real generation travel to this guest. The full V5 artifact path runs here.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

from distil_engine.core import canonical, digest
from scripts.business_artifacts import browser_trial
from scripts.business_model import valid_receipt
from scripts.vps_campaign import REVISION, execute_trial, prepare, require, slot


def probe():
    with tempfile.TemporaryDirectory() as work:
        conf = dict(quantity=-23, label=True, keyboard=True, error_text=True,
                    confirm_delete=True, inert=False)
        path = Path(work)
        checks = browser_trial("/usr/bin/chromium", path, conf, "invalid")
        trace = json.loads((path / "browser-audit.json").read_text())
        capture = (path / "form.png").read_bytes()
        require(checks and all(v is True for v in checks.values()) and trace["events"]
                and trace["checks"] == checks and capture.startswith(b"\x89PNG\r\n\x1a\n"),
                "Invalid browser probe")
        print("DISTIL_PROBE:PASS", len(trace["events"]), len(capture),
              hashlib.sha256(capture).hexdigest(), flush=True)


def exchange():
    fixtures, skills, _ = prepare()
    print("DISTIL_READY", flush=True)
    name = input().strip()
    f, = [f for f in fixtures if f.get("executor") == "browser" and slot(f) == name]
    used = False

    def request(prompt, response_format):
        nonlocal used
        require(not used, "Only one generation per browser trial")
        used = True
        print("DISTIL_QUERY", digest(prompt), digest(response_format), flush=True)
        packet = json.loads(base64.b64decode(input().strip(), validate=True))
        require(valid_receipt(packet["receipt"]), "Invalid generation")
        request.receipt = packet["receipt"]
        return packet["text"]

    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        row = execute_trial(f, skills[f["skill_id"]], request, path, REVISION)
        require(used, "No model call")
        files = {p.name: base64.b64encode(p.read_bytes()).decode() for p in path.iterdir()}
        response = canonical({"row": row, "files": files}).encode()
        print("DISTIL_RESULT", base64.b64encode(response).decode(), flush=True)


if __name__ == "__main__":
    try:
        require(os.getuid() != 0 and os.geteuid() != 0, "Privileged guest")
        if "distil.probe=1" in Path("/proc/cmdline").read_text().split():
            probe()
        else:
            exchange()
    except Exception as exc:
        print("DISTIL_FAILURE", type(exc).__name__, flush=True)
        raise

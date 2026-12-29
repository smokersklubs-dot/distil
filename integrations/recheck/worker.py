"""Run three independent analytics trials. Only the local pipe carries model I/O."""
import json
import os
import secrets
import sys
from pathlib import Path

from distil_engine.core import canonical
from integrations.recheck.report import SKILL, load_primary, recheck_policy
from scripts.business_model import MAX_BYTES
from scripts.vps_campaign import ROLES, compare, manifest, prepare, record, require, slot
from scripts.vps_isolated import transport_failed
from scripts.vps_model import VpsModel, _reject_constant, _unique


class LocalPipe(VpsModel):
    def __init__(self, role):
        # Authentication is entirely local to the existing model process namespace.
        super().__init__(8080, role, secrets.token_urlsafe(32))

    def _request(self, payload=None):
        data = canonical(payload).encode()
        require(len(data) <= MAX_BYTES, "Invalid request size")
        sys.stdout.buffer.write(data + b"\n")
        sys.stdout.buffer.flush()
        body = sys.stdin.buffer.readline(MAX_BYTES + 2)
        require(1 < len(body) <= MAX_BYTES + 1 and body.endswith(b"\n"), "Invalid reply size")
        reply = json.loads(body.decode(), object_pairs_hook=_unique, parse_constant=_reject_constant)
        require(isinstance(reply, dict) and "error" not in reply, "Request refused")
        return reply


def cases(fixtures):
    by_trial = {f["trial"]: f for f in fixtures if f["skill_id"] == SKILL}
    require(set(by_trial) == {1, 2, 3}, "Missing analytics case")
    return [by_trial[i] for i in (2, 1, 3)]


def main(role):
    os.umask(0o077)
    require(role in ROLES, "Unknown role")
    primary = load_primary(Path("/primary"))
    out = Path("/retry")
    fixtures, skills, _ = prepare()
    run = manifest(out, recheck_policy(primary), primary["models"])
    selected = cases(fixtures)
    compare(out, run, selected, skills)
    model = LocalPipe(role)
    if not model.ready():
        return 12
    for f in selected:
        name = slot(f)
        if (out / role / name).exists():
            continue
        print("START", role, name, file=sys.stderr, flush=True)
        result = record(out, run, role, f, skills, model)
        row = result["row"]
        print("CHECK", role, name, row["status"], row.get("revision_action", "-"),
              len(result["calls"]), round(result["wall_ns"] / 1e9, 2),
              row.get("error", ""), file=sys.stderr, flush=True)
        if transport_failed(result):
            return 2
    status = compare(out, run, selected, skills)["models"][role]
    require(status["verified_records"] == 3, "Incomplete recheck")
    return 0 if status["passed"] == 3 else 10


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1]))
    except Exception as exc:
        print("RECHECK_ERROR", type(exc).__name__, file=sys.stderr)
        raise SystemExit(2)

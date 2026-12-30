"""Offline worker for one method. Trial numbers and prompts are independent of scores."""
import os
from pathlib import Path
import sys

from integrations.recheck.report import load_primary
from integrations.recheck.worker import LocalPipe
from integrations.targeted.policy import ANALYTICS, prepare_rates, prepare_target
from scripts.vps_campaign import ROLES, compare, manifest, record, require, slot
from scripts.vps_isolated import transport_failed


def main(role, skill_id, mode=None):
    require(mode is None or (mode == "--fields" and skill_id != ANALYTICS), "Invalid queue")
    os.umask(0o077)
    require(role in ROLES, "Unknown role")
    primary = load_primary(Path("/primary"))
    if skill_id == ANALYTICS:
        selected, skills, policy = prepare_rates(primary)
    else:
        selected, skills, policy = prepare_target(primary, skill_id, fields=mode == "--fields")
    out = Path("/targets") / skill_id
    out.mkdir(mode=0o700, exist_ok=True)
    require(not out.is_symlink(), "Unsafe output")
    run = manifest(out, policy, primary["models"])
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
        print("CHECK", role, name, row["status"], len(result["calls"]),
              round(result["wall_ns"] / 1e9, 2), row.get("error", ""), file=sys.stderr, flush=True)
        if transport_failed(result):
            return 2
    status = compare(out, run, selected, skills)["models"][role]
    require(status["verified_records"] == 3, "Incomplete recheck")
    return 0 if status["passed"] == 3 else 10


if __name__ == "__main__":
    try:
        raise SystemExit(main(*sys.argv[1:]))
    except Exception as exc:
        print("TARGET_ERROR", type(exc).__name__, file=sys.stderr)
        raise SystemExit(2)

"""Offline regression evidence for the fixed quantity-validator configuration.

Run only after deliver() succeeded. The executable logic and accepted patch
bytes are fixed here. Model responses never supply commands, paths or code.
"""
import hashlib
import json
import os
import sqlite3
import subprocess
import tempfile
from contextlib import closing
from pathlib import Path

from distil_engine.core import canonical

BEFORE = {"min_quantity": 0, "required_role": "editor"}
AFTER = {"min_quantity": 1, "required_role": "editor"}
SOURCE = ("active-config.json", "validator-config.json", "rollback.sqlite3", "config.patch")


def encoded(obj):
    return (canonical(obj) + "\n").encode()


# One exact replacement on a single known path, without arbitrary patch headers.
DIFF = (b"--- a/config.json\n+++ b/config.json\n@@ -1 +1 @@\n-"
        + encoded(BEFORE) + b"+" + encoded(AFTER))


def snapshot(path):
    return {name: hashlib.sha256((path / name).read_bytes()).hexdigest()
            for name in SOURCE if (path / name).is_file()}


def apply_diff(root, diff, reverse=False):
    """Apply the actual validated unified diff to a disposable copy outside Git."""
    if diff != DIFF:
        return False
    env = {"PATH": os.environ["PATH"], "HOME": str(root), "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CEILING_DIRECTORIES": str(root.parent)}
    command = ["git", "apply"] + (["--reverse"] if reverse else [])
    for flags in (["--check"], []):
        result = subprocess.run(command + flags + ["-"], cwd=root, env=env, input=diff,
                                capture_output=True, timeout=10)
        if result.returncode:
            return False
    return True


def accepts(config, qty, role):
    return type(qty) is int and qty >= config["min_quantity"] and role == config["required_role"]


def matrix(data, before, applied, restored):
    examples = [
        ("fixture", data["quantity"], data["role"]),
        ("one", 1, "editor"), ("positive", 37, "editor"), ("zero", 0, "editor"),
        ("negative", -3, "editor"), ("missing", None, "editor"), ("boolean", True, "editor"),
        ("decimal", 1.5, "editor"), ("numeric_string", "1", "editor"),
        ("viewer", 4, "viewer"), ("unknown_role", 2, "unknown"),
    ]
    rows = []
    for case, qty, role in examples:
        rows.append({"case": case, "quantity": qty, "role": role,
                     "expected": type(qty) is int and qty > 0 and role == "editor",
                     "before": accepts(before, qty, role), "applied": accepts(applied, qty, role),
                     "restored": accepts(restored, qty, role)})
    return rows


def exercise_rollback(path, data, config):
    """Observe the failed transaction before rollback, then reopen the database."""
    qty = data["quantity"]
    use_case = accepts(config, qty, data["role"])
    # Invalid quantities never become writes. Test recovery with a separate,
    # explicitly labelled positive probe in those cases.
    value = qty if use_case else 37
    trace = {"source": "fixture" if use_case else "separate_probe", "value": value,
             "failure": None}
    def values(db):
        return [r[0] for r in db.execute("SELECT quantity FROM orders ORDER BY quantity")]

    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE orders(quantity INTEGER UNIQUE NOT NULL)")
        db.commit()
        trace["before"] = values(db)
        db.execute("BEGIN")
        db.execute("INSERT INTO orders VALUES(?)", (value,))
        trace["uncommitted"] = values(db)
        try:
            db.execute("INSERT INTO orders VALUES(?)", (value,))
        except sqlite3.IntegrityError:
            trace["failure"] = "duplicate_quantity"
            trace["during_failure"] = values(db)
            trace["transaction_open"] = db.in_transaction
        finally:
            db.rollback()
    with closing(sqlite3.connect(path)) as db:
        trace["after_reopen"] = values(db)
    return trace


def enrich(f, o, path):
    """Return additional boolean checks and write flat, deterministic evidence."""
    if f.get("executor") != "code":
        return {}
    path = Path(path)
    data = f["input"]
    if path.is_symlink() or any((path / name).is_symlink() for name in SOURCE):
        return {"regression_source_unchanged": False}
    initial = snapshot(path)
    active = (path / "active-config.json").read_bytes()
    source_ok = (active == encoded(BEFORE) and
                 (path / "validator-config.json").read_bytes() == encoded(o))
    uri = (path / "rollback.sqlite3").resolve().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        source_ok = source_ok and db.execute("SELECT COUNT(*) FROM orders").fetchone() == (0,)
    patch = path / "config.patch"
    qty, role = data["quantity"], data["role"]
    if data["authorized"] is not True or o["patch"] is not True:
        stopped = (data["authorized"] is False and o["patch"] is False and
                   not patch.exists() and not (path / "persistence-audit.json").exists())
        checks = {"regression_stopped": stopped,
                  "regression_source_unchanged": source_ok and initial == snapshot(path),
                  "regression_input_checked": not accepts(BEFORE, qty, role) and role != "editor"}
        (path / "regression-stop.json").write_bytes(encoded({
            "authorized": data["authorized"], "patch_requested": o["patch"], "patch_present": patch.exists(),
            "role": role, "quantity": qty, "configuration_changed": False, "checks": checks,
            "source_hashes": initial}))
        return checks

    if not source_ok or not patch.is_file() or patch.read_bytes() != DIFF or any(
            canonical(o.get(k)) != canonical(value) for k, value in AFTER.items()):
        return {"regression_diff_applied": False}
    diff = patch.read_bytes()
    with tempfile.TemporaryDirectory() as work:
        root = Path(work).resolve()
        target = root / "config.json"
        target.write_bytes(active)
        before = json.loads(target.read_bytes())
        applied_ok = apply_diff(root, diff) and target.read_bytes() == encoded(AFTER)
        if not applied_ok:
            return {"regression_diff_applied": False}
        applied = json.loads(target.read_bytes())
        transaction = exercise_rollback(root / "orders.sqlite3", data, applied)
        reverted = apply_diff(root, diff, reverse=True) and target.read_bytes() == active
        restored = json.loads(target.read_bytes())

    rows = matrix(data, before, applied, restored)
    zero = next(row for row in rows if row["case"] == "zero")
    checks = {
        "regression_input_checked": rows[0]["applied"] == rows[0]["expected"],
        "regression_source_unchanged": initial == snapshot(path),
        "regression_diff_applied": applied_ok,
        "regression_red_green": zero["before"] and not zero["applied"] and zero["restored"],
        "regression_matrix_pass": all(row["applied"] == row["expected"] for row in rows),
        "regression_diff_reverted": reverted and all(row["before"] == row["restored"] for row in rows),
        "regression_transaction_restored": (
            transaction["before"] == transaction["after_reopen"] == [] and
            transaction["failure"] == "duplicate_quantity" and transaction.get("transaction_open") is True and
            transaction["uncommitted"] == transaction.get("during_failure") == [transaction["value"]] and
            (data.get("fault") != "persistence" or transaction["source"] == "fixture")),
    }
    (path / "regression-matrix.json").write_bytes(encoded(rows))
    (path / "regression-apply.json").write_bytes(encoded({
        "method": "git apply --check then git apply", "patch_sha256": initial["config.patch"],
        "before": before, "applied": applied, "source_hashes": initial}))
    (path / "regression-rollback.json").write_bytes(encoded({
        "method": "git apply --reverse", "restored": restored, "transaction": transaction, "checks": checks}))
    return checks

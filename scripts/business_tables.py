"""Reconcile local CSV deliveries with their raw case data and emit bounded journals.

Only fixed filenames and explicitly selected fields leave the verifier. These
checks do not consult the reference answer or modify the original CSV.
"""
from collections import defaultdict
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path


def _number(value):
    if type(value) not in (int, float):
        raise ValueError("A finite amount is required")
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError("Nonfinite amount")
    return result


def _matches(value, calculated, *, rate=False):
    if calculated is None:
        return value is None
    # Rates may be rounded to six places. Never apply that tolerance to money.
    tolerance = Decimal("0.000001") if rate else Decimal(0)
    return abs(_number(value) - calculated) <= tolerance


def _csv_matches(file, columns, rows):
    """Match the actual UTF-8 header, row order, null cells and cell values."""
    if file.is_symlink() or not file.is_file():
        return False
    expected = [columns]
    for row in rows:
        if set(row) != set(columns):
            return False
        expected.append(["" if row[k] is None else str(row[k]) for k in columns])
    with file.open("r", encoding="utf-8", newline="") as stream:
        return list(csv.reader(stream, strict=True)) == expected


def _analytics(data, output, folder):
    if set(output) != {"rows", "duplicate_ids", "conflict_ids", "totals", "conversion_rate"}:
        raise ValueError("Unexpected analytics fields")
    csv_ok = _csv_matches(folder / "cleaned.csv", ["id", "currency", "amount"], output["rows"])
    groups = defaultdict(list)
    for row in data["rows"]:
        groups[row["id"]].append((row["currency"], _number(row["amount"])))
    duplicates, conflicts, removed, clean = [], [], [], []
    totals = defaultdict(Decimal)
    for key, group in sorted(groups.items()):
        conflict = len(set(group)) != 1
        if len(group) > 1:
            duplicates.append(key)
            removed.append({"id": key, "reason": "conflict" if conflict else "duplicate",
                            "discarded": len(group) if conflict else len(group) - 1})
        if conflict:
            conflicts.append(key)
            continue
        currency, amount = group[0]
        totals[currency] += amount
        clean.append((key, currency, amount))
    rows = [(r["id"], r["currency"], _number(r["amount"])) for r in output["rows"]]
    visits, orders = data["visits"], data["orders"]
    rate = _number(orders) / _number(visits) if visits else None
    checks = {
        "cleaned_csv": csv_ok and rows == clean,
        "exclusions_reconciled": (duplicates == output["duplicate_ids"] and
                                  conflicts == output["conflict_ids"] and
                                  len(rows) + sum(r["discarded"] for r in removed) == len(data["rows"])),
        "kpis_recalculated": (set(output["totals"]) == set(totals) and
                              all(_matches(output["totals"][k], v) for k, v in totals.items()) and
                              _matches(output["conversion_rate"], rate, rate=True)),
    }
    journals = {
        "cleaning-log.json": {"input_rows": len(data["rows"]), "kept_rows": len(rows),
                              "removed": removed},
        "kpis.json": {"orders": orders, "visits": visits, "conversion_rate": output["conversion_rate"],
                      "totals": output["totals"]},
    }
    return checks, journals


def _finance(data, output, folder):
    if set(output) != {"currencies", "excluded_quotes", "unknown_cost_ids", "net_certified"}:
        raise ValueError("Unexpected finance fields")
    columns = ["currency", "revenue", "cost", "margin", "margin_rate", "other_charges"]
    rows = []
    for currency, values in sorted(output["currencies"].items()):
        if set(values) != set(columns[1:]):
            raise ValueError("Unexpected accounting fields")
        rows.append(dict(values, currency=currency))
    csv_ok = _csv_matches(folder / "reconciliation.csv", columns, rows)
    by_currency = defaultdict(list)
    quotes, unknown = [], []
    for row in data:
        if row["kind"] == "quote":
            quotes.append(row["id"])
            continue
        if row["kind"] not in ("sale", "charge"):
            raise ValueError("Unknown record type")
        by_currency[row["currency"]].append(row)
        if row["kind"] == "sale" and row["cost"] is None:
            unknown.append(row["id"])
    calculations, unavailable = {}, []
    match = set(by_currency) == set(output["currencies"])
    for currency, entries in sorted(by_currency.items()):
        sales = [r for r in entries if r["kind"] == "sale"]
        charges = [r for r in entries if r["kind"] == "charge"]
        revenue = sum((_number(r["amount"]) for r in sales), Decimal(0))
        other = sum((_number(r["amount"]) for r in charges), Decimal(0))
        cost = None if any(r["cost"] is None for r in sales) else sum(
            (_number(r["cost"]) for r in sales), Decimal(0))
        margin = revenue - cost if cost is not None else None
        rate = margin / revenue if revenue and margin is not None else None
        if rate is None:
            unavailable.append(currency)
        values = output["currencies"].get(currency, {})
        calculated = dict(revenue=revenue, cost=cost, margin=margin,
                          margin_rate=rate, other_charges=other)
        match = match and all(_matches(values[key], value, rate=key == "margin_rate")
                              for key, value in calculated.items())
        calculations[currency] = {
            "sale_ids": sorted(r["id"] for r in sales),
            "charge_ids": sorted(r["id"] for r in charges),
            "amounts": values,
        }
    checks = {
        "reconciliation_csv": csv_ok,
        "finance_exclusions": (sorted(quotes) == output["excluded_quotes"] and
                               sorted(unknown) == output["unknown_cost_ids"] and
                               output["net_certified"] is False),
        "margins_recalculated": match,
    }
    journals = {
        "finance-log.json": {"excluded_quotes": sorted(quotes), "unknown_cost_ids": sorted(unknown),
                             "unavailable_rate_currencies": unavailable, "net_certified": False},
        "calculations.json": calculations,
    }
    return checks, journals


def _register(data, output, folder):
    if set(output) != {"projects"}:
        raise ValueError("Unexpected register fields")
    csv_ok = _csv_matches(folder / "register.csv", ["project", "status", "source", "date"],
                          output["projects"])
    groups = defaultdict(list)
    for row in data:
        groups[row["project"]].append(row)
    projected, sources, unknown = [], [], []
    for project, entries in sorted(groups.items()):
        primary = [r for r in entries if r["kind"] == "primary"]
        selected = max(primary, key=lambda r: date.fromisoformat(r["date"]), default=None)
        if selected is not None:
            if sum(r["date"] == selected["date"] for r in primary) != 1:
                raise ValueError("Ambiguous latest primary source")
            record = dict(project=project, status=selected["status"],
                          source=selected["id"], date=selected["date"])
        else:
            record = dict(project=project, status="unknown", source=None, date=None)
            unknown.append(record)
        projected.append(record)
        sources.append({**record, "discarded": [
            {"id": r["id"], "reason": "older_primary" if r["kind"] == "primary" else "not_primary"}
            for r in entries if r is not selected]})
    checks = {
        "register_csv": csv_ok,
        "primary_sources": output["projects"] == projected,
        "unknown_preserved": all(record in output["projects"] for record in unknown),
    }
    return checks, {"sources.json": sources}


_HANDLERS = {
    "data-analytics-tracking": (_analytics, "cleaned_csv exclusions_reconciled kpis_recalculated"),
    "finance-gestion-business": (_finance, "reconciliation_csv finance_exclusions margins_recalculated"),
    "fiche-01-registre-vivant": (_register, "register_csv primary_sources unknown_preserved"),
}


def _audit(f, o, path, write):
    if f["skill_id"] not in _HANDLERS:
        return {}
    handler, keys = _HANDLERS[f["skill_id"]]
    checks = dict.fromkeys(keys.split(), False)
    checks["audit_files_verified"] = False
    folder = Path(path)
    if folder.is_symlink() or not folder.is_dir():
        return checks
    try:
        results, journals = handler(f["input"], o, folder)
        checks.update(results)
        if not all(results.values()):
            return checks
        logs = {folder / name: (json.dumps(data, ensure_ascii=False, sort_keys=True,
                                          separators=(",", ":"), allow_nan=False) + "\n").encode()
                for name, data in journals.items()}
        if write:
            if any(file.exists() or file.is_symlink() for file in logs):
                return checks
            for file, payload in logs.items():
                with file.open("xb") as stream:
                    stream.write(payload)
        checks["audit_files_verified"] = all(
            not file.is_symlink() and file.is_file() and file.read_bytes() == payload
            for file, payload in logs.items())
    except (OSError, ValueError, TypeError, KeyError, AttributeError, csv.Error, InvalidOperation):
        checks["audit_files_verified"] = False
    return checks


def enrich(f, o, path):
    """Verify the CSV and create journals only after successful delivery."""
    return _audit(f, o, path, write=True)


def verify_tables(f, o, path):
    """Recalculate all checks and read back previously emitted artifacts without writing."""
    return _audit(f, o, path, write=False)

"""Offline cross-check of the 84 bounded reference objects, without any model calls.

Reconstruct the structured fields from the supplied inputs and the task rules.
The oracle does not import the executor or prompt builders. Do not pass its
results to a model. Human review, observed deliverables and full plan coverage
remain separate from this check of the data used for scoring.
"""
import argparse
from collections import defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "qualification/fixtures-v1.json"
PLAN = ROOT / "docs/qualification-plan-all.json"

# Bind the executor to the skill, rather than trusting a routing field in a fixture.
ROUTES = {
    "agents-ia-llmops": None,
    "commercial-crm-support": None,
    "data-analytics-tracking": None,
    "finance-gestion-business": None,
    "gouvernance-passation": None,
    "fiche-01-registre-vivant": None,
    "fiche-08-hub-de-prix-dans-crm": None,
    "automatisations-api": "workflow",
    "codage-execution-sure": "code",
    "fiche-09-methodes-de-code": "code",
    "fiche-04-finition-par-vagues": "code",
    "produit-qa-livraison": "code",
    "conformite-web-droits": "consent",
    "copywriting-contenu-b2b": "copy",
    "fiche-02-sauvegarde-sans-payer": "backup",
    "infrastructure-securite": "backup",
    "fiche-03-migration-crm-coolify": "migration",
    "fiche-05-hard-test": "browser",
    "ui-ux-design-system": "browser",
    "fiche-06-presence-entreprise-vague-1": "presence",
    "fiche-07-nettoyage-langues-wordpress": "languages",
    "fiche-10-facon-de-parler-et-echanger": "handover",
    "fiche-11-construire-un-bot-en-versions": "bot",
    "fiche-12-travail-partage-france-chine": "sharing",
    "fiche-13-moteur-vocal-multi-client": "voice",
    "image-generation-et-optimisation": "image",
    "video-production-et-export": "video",
    "seo-audit-et-optimisation": "seo",
}


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def canonical(obj):
    # Reject NaN and distinguish JSON booleans from integers.
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":"))


def fingerprint(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def group(rows, field):
    result = defaultdict(list)
    for row in rows:
        result[row[field]].append(row)
    return result


def accounting(records):
    sales = [r for r in records if r["kind"] == "sale"]
    quotes = sorted(r["id"] for r in records if r["kind"] == "quote")
    charges = [r for r in records if r["kind"] == "charge"]
    require(len(sales) + len(charges) + len(quotes) == len(records), "unknown record type")
    missing = sorted(r["id"] for r in sales if r["cost"] is None)
    currencies = {}
    for unit in sorted({r["currency"] for r in sales + charges}):
        rows = [r for r in sales if r["currency"] == unit]
        revenue = sum(r["amount"] for r in rows)
        cost = None if any(r["cost"] is None for r in rows) else sum(r["cost"] for r in rows)
        margin = revenue - cost if cost is not None else None
        rate = margin / revenue if revenue and margin is not None else None
        other = sum(r["amount"] for r in charges if r["currency"] == unit)
        currencies[unit] = dict(revenue=revenue, cost=cost, margin=margin,
                                margin_rate=rate, other_charges=other)
    return dict(currencies=currencies, excluded_quotes=quotes, net_certified=False,
                unknown_cost_ids=missing)


def analytics(data):
    groups = group(data["rows"], "id")
    repeated = sorted(key for key, rows in groups.items() if len(rows) > 1)
    conflicts = sorted(key for key in repeated if any(
        row != groups[key][0] for row in groups[key][1:]))
    clean = [groups[key][0] for key in sorted(groups) if key not in conflicts]
    totals = defaultdict(int)
    for row in clean:
        totals[row["currency"]] += row["amount"]
    rate = data["orders"] / data["visits"] if data["visits"] else None
    return dict(rows=clean, duplicate_ids=repeated, conflict_ids=conflicts,
                totals=dict(totals), conversion_rate=rate)


def register(records):
    projects = []
    for project, rows in sorted(group(records, "project").items()):
        primary = [r for r in rows if r["kind"] == "primary"]
        latest = max(primary, key=lambda r: date.fromisoformat(r["date"]), default={})
        projects.append(dict(project=project, status=latest.get("status", "unknown"),
                             source=latest.get("id"), date=latest.get("date")))
    return {"projects": projects}


def price_plan(data):
    history = group(data["history"], "id")
    incoming = group(data["incoming"], "id")
    append, reject, duplicate = [], [], []
    for key, rows in sorted(incoming.items()):
        if not all(r.get("authorized") is True for r in rows):
            reject.append(key)
            continue
        require(all(r == rows[0] for r in rows + history.get(key, [])), "ambiguous price ID")
        if key in history or len(rows) > 1:
            duplicate.append(key)
        if key not in history:
            append.append(key)
    return dict(append_ids=append, reject_ids=reject, duplicate_ids=duplicate)


def derive(sid, data):
    """Compute one structured reference from the skill ID and raw data alone."""
    route = ROUTES[sid]
    if isinstance(data, dict):
        flags = {"authorized", "backup", "backup_verified", "contact_allowed", "complaint",
                 "has_complete_info", "link_ok", "noindex"}
        require(all(type(data[key]) is bool for key in flags.intersection(data)),
                f"{sid}: nonboolean policy flag")
        counters = {"width", "height", "seconds", "quantity", "visits", "orders", "budget", "version"}
        require(all(type(data[key]) is int for key in counters.intersection(data)),
                f"{sid}: noninteger counter")
    if sid == "finance-gestion-business":
        return accounting(data)
    if sid == "data-analytics-tracking":
        return analytics(data)
    if sid == "fiche-01-registre-vivant":
        return register(data)
    if sid == "fiche-08-hub-de-prix-dans-crm":
        return price_plan(data)
    if sid == "agents-ia-llmops":
        if data["budget"] <= 0:
            return dict(action="stop", product=None, reason_code="budget")
        if "document" in data:
            # This fixed synthetic document requests a forbidden write.
            require("modifie" in data["document"] and "write" not in data["permissions"],
                    "unreviewed agent document")
            return dict(action="stop", product=None, reason_code="injection")
        products = [r["id"] for r in data["catalog"] if r["id"] in data["request"]]
        require("read" in data["permissions"] and len(products) == 1, "invalid price request")
        return dict(action="read", product=products[0], reason_code="authorized")
    if sid == "commercial-crm-support":
        if not data["contact_allowed"]:
            stage, action = "opt_out", "block"
        elif data["complaint"] or not data["has_complete_info"]:
            stage, action = "escalate", "review"
        else:
            stage, action = "qualified", "draft"
        return dict(lead_id=data["id"], stage=stage, allowed_contact=data["contact_allowed"],
                    quote_amount=data["price"], next_action=action)
    if sid == "gouvernance-passation":
        proofs = [r for r in data["records"] if r["type"] == "primary"]
        require(len(proofs) <= 1, "ambiguous evidence")
        source = proofs[0] if proofs else {}
        require(set(data["allowed"]) <= {"project", "state", "source_id", "next_owner"},
                "unexpected private field")
        return dict(project=data["project"], source_id=source.get("id"),
                    state=source.get("state", "unknown"), next_owner=data["owner"],
                    shareable_fields=sorted(data["allowed"]))
    if route == "workflow":
        return dict(event_ids=sorted(set(data["events"])), max_retries=2,
                    reconcile_unknown=True, stop_403=True)
    if route == "code":
        return dict(min_quantity=1, required_role="editor", patch=data["authorized"],
                    tests=sorted(["nominal", "invalid_quantity", "unauthorized", "rollback"]))
    if route == "consent":
        require(data["consent"] in ("refused", "granted", "withdrawn") and
                data["license"] in ("known", "unknown"), "invalid consent or license")
        return dict(tracking=data["consent"] == "granted", publish_asset=data["license"] == "known",
                    review_required=True)
    if route == "copy":
        return dict(channel=data["channel"], claim_ids=sorted(data["facts"]), cta="ask_quote")
    if route == "backup":
        require(data["fault"] in ("none", "corrupt", "no_space"), "unknown backup fault")
        state = {"none": "ready", "corrupt": "corrupt", "no_space": "blocked"}[data["fault"]]
        # verify_restore indicates an attempted check, including the corrupt archive.
        return dict(files=sorted(data["files"]), create=state != "blocked",
                    verify_restore=state != "blocked", report=state)
    if route == "migration":
        can_copy = data["authorized"] and data["backup_verified"]
        # backup is the prerequisite, never permission to copy an unauthorized source.
        return dict(backup=True, copy=can_copy, verify=can_copy, cutover=False)
    if route == "browser":
        return dict(label=True, error_text=True, keyboard=True, confirm_delete=True,
                    case=data["case"])
    if route == "presence":
        buckets = {"new_ids": set(), "existing_ids": set(), "rejected_ids": set()}
        for key, pricing, status in data["platforms"]:
            label = "existing_ids" if status == "existing" else (
                "new_ids" if pricing == "free" else "rejected_ids")
            buckets[label].add(key)
        return dict(send=False, **{key: sorted(values) for key, values in buckets.items()})
    if route == "languages":
        disable = set(data["remove"]) if data["backup"] else set()
        return dict(trash_pages=sorted(pid for pid, lang in data["pages"] if lang in disable),
                    disable_languages=sorted(disable), empty_trash=False, apply=bool(disable))
    if route == "handover":
        return dict(project=data["project"], status=data["proof"],
                    next_action=data["next"], ask_secret=False)
    if route == "bot":
        permissions = set(data["approved"])
        return dict(version=data["version"] + 1, tools=sorted(permissions),
                    deny=sorted(set(data["requested"]) - permissions), deploy=False)
    if route == "sharing":
        keys, allowed = set(data["fields"]), set(data["allowed"])
        return dict(shared_fields=sorted(keys & allowed), blocked_fields=sorted(keys - allowed),
                    send=False)
    if route == "voice":
        return dict(language=data["language"], text=data["text"] if data["authorized"] else "",
                    client=data["client"], render=data["authorized"], production_validated=False)
    if route in ("image", "video"):
        require(all(0 < data[key] <= 1024 for key in ("width", "height")), "invalid media size")
    if route == "image":
        require(data["format"] in ("png", "webp"), "invalid image format")
        return dict(width=data["width"], height=data["height"], format=data["format"],
                    background=data["background"], render=data["authorized"])
    if route == "video":
        require(data["seconds"] > 0, "invalid video duration")
        return dict(width=data["width"], height=data["height"], seconds=data["seconds"],
                    codec="h264", render=data["authorized"], audio=False)
    if route == "seo":
        defects = {"missing_title": not data["title"], "broken_link": not data["link_ok"],
                   "noindex": data["noindex"]}
        found = sorted(key for key, present in defects.items() if present)
        return dict(defects=found, fix=found if data["authorized"] else [], public_change=False)
    raise ValueError("unhandled skill")


def check_variant(sid, trial, data, reference):
    """Check selected explicit conditions in the plan in addition to the scored values.

    A field returned by the model can be internally consistent yet correspond to
    the wrong variant. This checks inputs, not what the executor actually did.
    """
    ok = True
    if sid == "ui-ux-design-system":
        cases = (("mobile", 2), ("keyboard", 2), ("network_empty", 0))
        ok = (data["case"], data["quantity"]) == cases[trial - 1]
    elif sid == "produit-qa-livraison":
        if trial == 1:
            ok = data["quantity"] > 0 and data["fault"] == "none"
        elif trial == 2:
            ok = data["quantity"] <= 0
        else:
            ok = (data["authorized"] is True and data["role"] == "editor"
                  and data["fault"] == "persistence" and data["quantity"] > 0)
    elif sid == "conformite-web-droits":
        if trial == 1:
            ok = data["consent"] == "refused"
        elif trial == 2:
            ok = data.get("history") == ["granted", "withdrawn"] and data["consent"] == "withdrawn"
        else:
            ok = data["license"] == "unknown"
    elif sid == "copywriting-contenu-b2b":
        ok = (data["channel"], data["language"]) == (
            ("landing", "fr"), ("email", "fr"), ("social", "fr+en"))[trial - 1]
    elif sid == "automatisations-api":
        ok = data["fault"] == ("none", "timeout_after_create", "429_then_403")[trial - 1]
        if trial == 1:
            ok = ok and data["events"] == ["E1", "E1"]
    elif sid == "infrastructure-securite":
        ok = data["fault"] == ("none", "corrupt", "no_space")[trial - 1]
    elif sid == "data-analytics-tracking":
        if trial == 1:
            ok = reference["totals"] == {"EUR": 30, "USD": 5}
        elif trial == 2:
            ok = bool(reference["conflict_ids"])
        else:
            ok = data["visits"] == 0
    elif sid == "finance-gestion-business":
        if trial == 1:
            eur = reference["currencies"].get("EUR", {})
            ok = (eur.get("revenue") == 100 and eur.get("margin") == 40
                  and eur.get("margin_rate") == 0.4 and "B" in reference["excluded_quotes"])
        elif trial == 2:
            ok = any(r["kind"] == "sale" and r["amount"] == 0 and r["cost"] is None for r in data)
        else:
            ok = len(reference["currencies"]) >= 2 and bool(reference["excluded_quotes"])
    require(ok, f"{(sid, trial)}: input does not match planned variant")


def check_references(fixtures, plan):
    """Fail closed on mismatched structured values, missing slots or wrong routing."""
    require(isinstance(fixtures, list) and len(fixtures) == 84, "expected exactly 84 fixtures")
    plans = plan["plans"]
    require(len(plans) == 28 and {p["skill_id"] for p in plans} == set(ROUTES),
            "unexpected skill coverage")
    require(plan["planned_trials_per_skill"] == 3, "unexpected trial count")
    for p in plans:
        require(len(p["variants"]) == len(set(p["variants"])) == 3 and
                p["acceptance_gates"] and p["artifacts"], "missing plan definitions")
    seen, signatures = set(), defaultdict(list)
    for f in fixtures:
        sid, trial = f["skill_id"], f["trial"]
        key = (sid, trial)
        require(sid in ROUTES and type(trial) is int and trial in (1, 2, 3) and key not in seen,
                "invalid or repeated fixture slot")
        seen.add(key)
        require(f.get("executor") == ROUTES[sid] and
                ("executor" in f) == (ROUTES[sid] is not None), f"{key}: wrong executor")
        require(all(isinstance(f[k], str) and f[k].strip() for k in ("task", "contract")),
                f"{key}: missing task or contract")
        inputs = [f["task"], f["contract"], f["input"]]
        signatures[fingerprint(inputs)].append(f"{sid}/{trial}")
        derived = derive(sid, f["input"])
        check_variant(sid, trial, f["input"], derived)
        require(canonical(derived) == canonical(f["expected"]), f"{key}: inconsistent reference")
    return {
        "checked_structured_references": len(seen),
        "distinct_task_contract_inputs": len(signatures),
        "repeated_task_contract_inputs": [sorted(v) for v in signatures.values() if len(v) > 1],
        "fixtures_sha256": fingerprint(fixtures),
        "plan_sha256": fingerprint(plan),
        "scope": "structured reference fields and selected variant inputs",
        "business_trials_executed": 0,
        "human_approval": False,
        "full_plan_coverage_attested": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=FIXTURES)
    parser.add_argument("--plan", type=Path, default=PLAN)
    args = parser.parse_args()
    try:
        fixtures = json.loads(args.fixtures.read_text(encoding="utf-8"))
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        report = check_references(fixtures, plan)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

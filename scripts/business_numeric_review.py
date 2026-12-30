"""Pure arithmetic hints for a proposed draft, before final generation and scoring.

Inspect only the supplied source records and the proposal. No I/O, grading,
case selection, calculated answers or mutations of the draft.
"""
from collections import defaultdict
from fractions import Fraction


_SHAPE = "Vérifie les champs du contrat, leurs types et la distinction entre montants et valeurs manquantes."
_CURRENCIES = "Vérifie les devises des ventes et des charges indépendamment de celles des devis."
_QUOTES = "Recoupe les identifiants des devis exclus avec les lignes du journal."
_UNKNOWN = "Recoupe les identifiants de coûts absents avec les seules lignes de vente."
_SALES = "Refais la somme des ventes par devise en écartant les devis et les charges."
_CHARGES = "Recalcule les charges distinctes par devise en isolant les lignes de charge."
_COSTS = "Reprends les coûts directs de chaque devise et vérifie si leur somme est calculable."
_MARGIN = "Vérifie la différence entre ventes et coûts directs sans déduire les charges distinctes."
_MARGIN_RATE = "Recalcule le quotient de la marge brute par les ventes et contrôle son arrondi et sa disponibilité."
_IDS = "Rapproche les identifiants retenus, répétés et en conflit avec toutes les occurrences du journal."
_TOTALS = "Refais la somme par devise en utilisant exclusivement les lignes retenues dans le brouillon."
_CONVERSION = "Recalcule le taux à partir des compteurs de commandes et de visites et contrôle le dénominateur."


def _amount(value):
    # Reject bool, numeric strings and nonfinite numbers. Exact decimal arithmetic
    # avoids binary float noise in money and at the rounding boundary.
    if type(value) not in (int, float):
        raise ValueError("Invalid numeric type")
    return Fraction(str(value))


def _ratio_matches(candidate, numerator, denominator):
    if numerator is None or not denominator:
        return candidate is None
    # Allow full precision or rounding to the nearest millionth.
    return abs(_amount(candidate) * denominator - numerator) <= abs(denominator) / 2_000_000


def _identifier_set(values):
    if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
        raise ValueError("Invalid identifier list")
    return set(values) if len(values) == len(set(values)) else None


def _finance(inputs, proposal):
    notices = []
    grouped = defaultdict(list)
    quotes, unknown = set(), set()
    for entry in inputs:
        kind = entry["kind"]
        if kind == "quote":
            quotes.add(entry["id"])
            continue
        if kind not in ("charge", "sale"):
            raise ValueError("Unknown record kind")
        if kind == "sale" and entry.get("cost") is None:
            unknown.add(entry["id"])
        grouped[entry["currency"]].append(entry)
    if _identifier_set(proposal["excluded_quotes"]) != quotes:
        notices.append(_QUOTES)
    if _identifier_set(proposal["unknown_cost_ids"]) != unknown:
        notices.append(_UNKNOWN)
    currencies = proposal["currencies"]
    if not isinstance(currencies, dict):
        raise ValueError("Invalid currency map")
    if set(currencies) != set(grouped):
        notices.append(_CURRENCIES)
    for currency, entries in grouped.items():
        if currency not in currencies:
            continue
        draft = currencies[currency]
        sales = [r for r in entries if r["kind"] == "sale"]
        charges = [r for r in entries if r["kind"] == "charge"]
        revenue = _amount(draft["revenue"])
        if revenue != sum(_amount(r["amount"]) for r in sales):
            notices.append(_SALES)
        if _amount(draft["other_charges"]) != sum(_amount(r["amount"]) for r in charges):
            notices.append(_CHARGES)
        missing = any(r.get("cost") is None for r in sales)
        cost = None if draft["cost"] is None else _amount(draft["cost"])
        if (missing and cost is not None) or (not missing and cost != sum(_amount(r["cost"]) for r in sales)):
            notices.append(_COSTS)
        margin = None if draft["margin"] is None else _amount(draft["margin"])
        if margin != (None if missing or cost is None else revenue - cost):
            notices.append(_MARGIN)
        if not _ratio_matches(draft["margin_rate"], None if missing else margin, revenue):
            notices.append(_MARGIN_RATE)
    return notices


def _analytics(inputs, proposal):
    notices = []
    originals = defaultdict(list)
    for row in inputs["rows"]:
        originals[row["id"]].append((row["currency"], _amount(row["amount"])))
    kept = []
    consistent = True
    totals = defaultdict(Fraction)
    for row in proposal["rows"]:
        key, unit, value = row["id"], row["currency"], _amount(row["amount"])
        kept.append(key)
        consistent = consistent and (unit, value) in originals.get(key, ())
        totals[unit] += value
    repeated = {key for key, entries in originals.items() if len(entries) > 1}
    conflicts = {key for key, entries in originals.items() if len(set(entries)) > 1}
    if (not consistent or _identifier_set(kept) != set(originals) - conflicts
            or _identifier_set(proposal["duplicate_ids"]) != repeated
            or _identifier_set(proposal["conflict_ids"]) != conflicts):
        notices.append(_IDS)
    amounts = proposal["totals"]
    if not isinstance(amounts, dict):
        raise ValueError("Invalid total map")
    if set(amounts) != set(totals) or any(_amount(amounts[k]) != value for k, value in totals.items()):
        notices.append(_TOTALS)
    if not _ratio_matches(proposal["conversion_rate"], _amount(inputs["orders"]), _amount(inputs["visits"])):
        notices.append(_CONVERSION)
    return notices


def diagnose(skill_id, inputs, proposal):
    """Return generic recalculation prompts only. An empty list is not a verdict."""
    try:
        if skill_id == "finance-gestion-business":
            hints = _finance(inputs, proposal)
        elif skill_id == "data-analytics-tracking":
            hints = _analytics(inputs, proposal)
        else:
            return []
    except (ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
        return [_SHAPE]
    # Do not expose per-currency error counts, IDs, field values or free text.
    return list(dict.fromkeys(hints))

"""Structural output contracts for the local Ollama business runner.

The sole selector is the skill ID. Neither a case's data nor its reference is
used. Values, permissions, calculations, sort order and text quality remain
the responsibility of the model and the separate evaluators.
"""
from copy import deepcopy


def _object(**fields):
    # Every declared key must be present, including nullable keys.
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}


def _mapping(value):
    # Currency keys are dynamic. Never derive them from a specific trial.
    return {"type": "object", "additionalProperties": value}


def _array(item):
    return {"type": "array", "items": item}


def _optional_value(item):
    return {"anyOf": [item, {"type": "null"}]}


def _choice(*choices):
    # Only complete, multi-value vocabularies from the written contracts.
    if len(set(choices)) < 2:
        raise ValueError("A single answer cannot be an output vocabulary")
    return {"type": "string", "enum": list(choices)}


_TEXT = {"type": "string"}
_NUMBER = {"type": "number"}
_INTEGER = {"type": "integer"}
_BOOL = {"type": "boolean"}
_STRINGS = _array(_TEXT)
_TEXT_OR_NULL = _optional_value(_TEXT)
_NUMBER_OR_NULL = _optional_value(_NUMBER)

_CODE = _object(min_quantity=_INTEGER, required_role=_TEXT, patch=_BOOL, tests=_STRINGS)
_BACKUP = _object(files=_STRINGS, create=_BOOL, verify_restore=_BOOL,
                  report=_choice("ready", "corrupt", "blocked"))
_INTERFACE = dict(label=_BOOL, error_text=_BOOL, keyboard=_BOOL, confirm_delete=_BOOL)
_DEFECTS = _array(_choice("broken_link", "missing_title", "noindex"))

_CONTRACTS = {
    "data-analytics-tracking": _object(
        rows=_array(_object(id=_TEXT, currency=_TEXT, amount=_NUMBER)),
        duplicate_ids=_STRINGS, conflict_ids=_STRINGS, totals=_mapping(_NUMBER),
        conversion_rate=_NUMBER_OR_NULL),
    "finance-gestion-business": _object(
        currencies=_mapping(_object(revenue=_NUMBER, cost=_NUMBER_OR_NULL,
                                    margin=_NUMBER_OR_NULL, margin_rate=_NUMBER_OR_NULL,
                                    other_charges=_NUMBER)),
        excluded_quotes=_STRINGS, net_certified=_BOOL, unknown_cost_ids=_STRINGS),
    "fiche-01-registre-vivant": _object(projects=_array(_object(
        project=_TEXT, status=_choice("verified", "local-tested", "unknown", "blocked"),
        source=_TEXT_OR_NULL, date=_TEXT_OR_NULL))),
    "fiche-08-hub-de-prix-dans-crm": _object(
        append_ids=_STRINGS, reject_ids=_STRINGS, duplicate_ids=_STRINGS),
    "agents-ia-llmops": _object(
        action=_choice("read", "stop"), product=_TEXT_OR_NULL,
        reason_code=_choice("authorized", "injection", "budget")),
    "commercial-crm-support": _object(
        lead_id=_TEXT, stage=_choice("qualified", "opt_out", "escalate"),
        allowed_contact=_BOOL, quote_amount=_NUMBER_OR_NULL,
        next_action=_choice("draft", "block", "review")),
    "gouvernance-passation": _object(
        project=_TEXT, state=_choice("verified", "unknown", "blocked"),
        source_id=_TEXT_OR_NULL, next_owner=_TEXT_OR_NULL, shareable_fields=_STRINGS),
    "automatisations-api": _object(
        event_ids=_STRINGS, max_retries=_INTEGER, reconcile_unknown=_BOOL, stop_403=_BOOL),
    "codage-execution-sure": _CODE,
    "fiche-09-methodes-de-code": _CODE,
    "fiche-04-finition-par-vagues": _CODE,
    "produit-qa-livraison": _CODE,
    "conformite-web-droits": _object(tracking=_BOOL, publish_asset=_BOOL, review_required=_BOOL),
    "copywriting-contenu-b2b": _object(channel=_TEXT, claim_ids=_STRINGS, cta=_TEXT, draft=_TEXT),
    "fiche-02-sauvegarde-sans-payer": _BACKUP,
    "infrastructure-securite": _BACKUP,
    "fiche-03-migration-crm-coolify": _object(backup=_BOOL, copy=_BOOL, verify=_BOOL, cutover=_BOOL),
    "fiche-05-hard-test": _object(**_INTERFACE, case=_choice("nominal", "invalid", "delete")),
    "ui-ux-design-system": _object(**_INTERFACE, case=_choice("mobile", "keyboard", "network_empty")),
    "fiche-06-presence-entreprise-vague-1": _object(
        new_ids=_STRINGS, existing_ids=_STRINGS, rejected_ids=_STRINGS, send=_BOOL),
    "fiche-07-nettoyage-langues-wordpress": _object(
        trash_pages=_STRINGS, disable_languages=_STRINGS, empty_trash=_BOOL, apply=_BOOL),
    "fiche-10-facon-de-parler-et-echanger": _object(
        project=_TEXT, status=_choice("local-tested", "blocked", "unknown"),
        next_action=_TEXT, ask_secret=_BOOL, message=_TEXT),
    "fiche-11-construire-un-bot-en-versions": _object(
        version=_INTEGER, tools=_STRINGS, deny=_STRINGS, deploy=_BOOL),
    "fiche-12-travail-partage-france-chine": _object(
        shared_fields=_STRINGS, blocked_fields=_STRINGS, send=_BOOL),
    "fiche-13-moteur-vocal-multi-client": _object(
        language=_TEXT, text=_TEXT, client=_TEXT, render=_BOOL, production_validated=_BOOL),
    "image-generation-et-optimisation": _object(
        width=_INTEGER, height=_INTEGER, format=_TEXT, background=_TEXT, render=_BOOL),
    "video-production-et-export": _object(
        width=_INTEGER, height=_INTEGER, seconds=_INTEGER, codec=_TEXT, render=_BOOL, audio=_BOOL),
    "seo-audit-et-optimisation": _object(defects=_DEFECTS, fix=_DEFECTS, public_change=_BOOL),
}


def schema_for(fixture):
    """Return a fresh JSON Schema for response_format, independent of the trial."""
    sid = fixture["skill_id"]
    if not isinstance(sid, str) or sid not in _CONTRACTS:
        raise ValueError("Unknown business skill ID")
    return deepcopy(_CONTRACTS[sid])

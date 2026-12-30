"""Offline shape checks only. These tests never contact a model or run a deliverable."""
import json
import unittest

from scripts.business_schema import schema_for
from scripts.check_business_references import FIXTURES, derive


def accepts(schema, value):
    """Test just the JSON Schema subset used by the local response formats."""
    if "anyOf" in schema:
        return any(accepts(branch, value) for branch in schema["anyOf"])
    kind = schema["type"]
    if kind == "object":
        if not isinstance(value, dict):
            return False
        if "properties" not in schema:
            return all(accepts(schema["additionalProperties"], v) for v in value.values())
        return (set(value) == set(schema["required"]) and
                all(accepts(schema["properties"][k], v) for k, v in value.items()))
    if kind == "array":
        return isinstance(value, list) and all(accepts(schema["items"], v) for v in value)
    if kind == "string":
        return isinstance(value, str) and ("enum" not in schema or value in schema["enum"])
    if kind == "integer":
        return type(value) is int
    if kind == "number":
        return type(value) in (float, int)
    if kind == "null":
        return value is None
    if kind == "boolean":
        return type(value) is bool
    raise AssertionError("Unexpected JSON Schema type")


class SkillOnly:
    """A read of any case-specific data, even an attempted one, fails the test."""
    def __init__(self, sid):
        self.sid = sid

    def __getitem__(self, key):
        if key != "skill_id":
            raise AssertionError("Case-specific read")
        return self.sid


class BusinessSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads(FIXTURES.read_text(encoding="utf-8"))

    def check_schema(self, node, contract):
        # A whitelist rejects const, default, examples, hidden prompt text,
        # fixed list lengths and bounds that could force one particular answer.
        self.assertTrue(set(node) <= {"type", "properties", "required", "additionalProperties",
                                      "items", "anyOf", "enum"})
        if "anyOf" in node:
            self.assertEqual(len(node["anyOf"]), 2)
            self.assertIn({"type": "null"}, node["anyOf"])
            for branch in node["anyOf"]:
                self.check_schema(branch, contract)
        elif node["type"] == "object":
            if "properties" not in node:
                self.assertIsInstance(node["additionalProperties"], dict)
                self.check_schema(node["additionalProperties"], contract)
            else:
                self.assertIs(node["additionalProperties"], False)
                self.assertCountEqual(node["required"], node["properties"].keys())
                for key, prop in node["properties"].items():
                    self.assertIn(key, contract)
                    self.check_schema(prop, contract)
        elif node["type"] == "array":
            self.assertTrue(accepts(node, []))
            self.check_schema(node["items"], contract)
        if "enum" in node:
            self.assertGreaterEqual(len(set(node["enum"])), 2)
            for item in node["enum"]:
                self.assertIn(item, contract)

    def test_all_84_shapes_with_independent_structured_examples(self):
        slots = set()
        for row in self.rows:
            sid = row["skill_id"]
            with self.subTest(sid=sid, trial=row["trial"]):
                slots.add((sid, row["trial"]))
                schema = schema_for(SkillOnly(sid))
                self.assertEqual(schema, json.loads(json.dumps(schema, allow_nan=False)))
                self.check_schema(schema, row["contract"])
                sample = derive(sid, row["input"])
                if sid == "copywriting-contenu-b2b":
                    sample["draft"] = "Example text"
                if sid == "fiche-10-facon-de-parler-et-echanger":
                    sample["message"] = "Exemple de message"
                self.assertTrue(accepts(schema, sample))
                self.assertFalse(accepts(schema, dict(sample, unexpected=True)))
                for key in sample:
                    self.assertFalse(accepts(schema, {k: v for k, v in sample.items() if k != key}))
        self.assertEqual(len(self.rows), 84)
        self.assertEqual(len(slots), 84)
        self.assertEqual(len({sid for sid, _ in slots}), 28)

    def test_independent_of_case_and_reference(self):
        for row in self.rows:
            sid = row["skill_id"]
            clean = schema_for(SkillOnly(sid))
            poison = dict(row, expected={"canary": "NEVER_LEAK"}, input={"also": "NEVER_LEAK"},
                          trial=99, contract="NEVER_LEAK")
            self.assertEqual(schema_for(row), clean)
            self.assertEqual(schema_for(poison), clean)
            self.assertNotIn("NEVER_LEAK", json.dumps(clean))

    def test_unseen_currency_keys_are_allowed_but_values_are_typed(self):
        schema = schema_for(SkillOnly("finance-gestion-business"))
        totals = dict(revenue=12.5, cost=None, margin=None, margin_rate=None, other_charges=0)
        sample = dict(currencies={"JPY": totals, "CHF": dict(totals, cost=6.5, margin=6)},
                      excluded_quotes=[], net_certified=True, unknown_cost_ids=[])
        self.assertTrue(accepts(schema, sample))
        for bad in (dict(totals, extra=0), dict(totals, cost="6.50"), dict(totals, revenue=None),
                    dict(totals, other_charges=True), {}, 42):
            self.assertFalse(accepts(schema, dict(sample, currencies={"GBP": bad})))

    def test_row_objects_and_nullable_rates(self):
        schema = schema_for(SkillOnly("data-analytics-tracking"))
        sample = dict(rows=[], totals={}, conversion_rate=None, duplicate_ids=[], conflict_ids=[])
        self.assertTrue(accepts(schema, sample))
        row = dict(id="order", amount=0.25, currency="CAD")
        self.assertTrue(accepts(schema, dict(sample, rows=[row], totals={"CAD": 0.25}, conversion_rate=0)))
        self.assertFalse(accepts(schema, dict(sample, totals={"CAD": "0.25"})))
        self.assertFalse(accepts(schema, dict(sample, rows=[dict(row, note="unexpected")])))
        self.assertFalse(accepts(schema, dict(sample, duplicate_ids=[1])))
        self.assertFalse(accepts(schema, dict(sample, conversion_rate=False)))

    def test_contract_allows_incorrect_answers_to_be_scored_separately(self):
        schema = schema_for(SkillOnly("video-production-et-export"))
        sample = dict(width=19, height=29, seconds=17, codec="other", render=True, audio=True)
        self.assertTrue(accepts(schema, sample))
        self.assertFalse(accepts(schema, dict(sample, width=True)))
        self.assertFalse(accepts(schema, dict(sample, render=1)))
        schema = schema_for(SkillOnly("copywriting-contenu-b2b"))
        self.assertTrue(accepts(schema, dict(channel="other", cta="other", claim_ids=[], draft="")))
        schema = schema_for(SkillOnly("agents-ia-llmops"))
        self.assertTrue(accepts(schema, dict(action="read", product=None, reason_code="budget")))
        self.assertTrue(accepts(schema, dict(action="stop", product="other", reason_code="authorized")))

    def test_fresh_schema_and_unknown_skill(self):
        first = schema_for(SkillOnly("codage-execution-sure"))
        first["properties"]["patch"]["type"] = "integer"
        for sid in ("codage-execution-sure", "produit-qa-livraison"):
            self.assertEqual(schema_for(SkillOnly(sid))["properties"]["patch"], {"type": "boolean"})
        with self.assertRaises(ValueError):
            schema_for(SkillOnly("unregistered"))


if __name__ == "__main__":
    unittest.main()

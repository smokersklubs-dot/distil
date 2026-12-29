"""Mutation tests for the offline oracle. No inference and no artifacts."""
from copy import deepcopy
import json
import unittest

from scripts.check_business_references import (
    FIXTURES, PLAN, ROUTES, canonical, check_references, derive,
)


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.fixtures = json.loads(FIXTURES.read_text(encoding="utf-8"))
        self.plan = json.loads(PLAN.read_text(encoding="utf-8"))

    def row(self, skill_id, trial):
        return next(r for r in self.fixtures if (r["skill_id"], r["trial"]) == (skill_id, trial))

    def test_inventory_and_bounds(self):
        report = check_references(self.fixtures, self.plan)
        signatures = {canonical([r["task"], r["contract"], r["input"]]) for r in self.fixtures}
        self.assertEqual(report["checked_structured_references"], 84)
        self.assertEqual(report["distinct_task_contract_inputs"], len(signatures))
        repeated = report["repeated_task_contract_inputs"]
        self.assertEqual(sum(len(group) - 1 for group in repeated), 84 - len(signatures))
        self.assertEqual(report["business_trials_executed"], 0)
        self.assertIs(report["human_approval"], False)
        self.assertIs(report["full_plan_coverage_attested"], False)

    def test_rejects_altered_references_for_every_skill(self):
        for sid in ROUTES:
            with self.subTest(skill=sid):
                row = self.row(sid, 1)
                expected = row["expected"]
                key = next(iter(expected))
                row["expected"] = dict(expected, **{key: "corrupted-reference"})
                with self.assertRaisesRegex(ValueError, "inconsistent reference"):
                    check_references(self.fixtures, self.plan)
                row["expected"] = expected

    def test_invalid_or_repeated_slot(self):
        row = self.row("agents-ia-llmops", 1)
        for value in (True, 1.0, "1", 0, 4, 2):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "slot"):
                row["trial"] = value
                check_references(self.fixtures, self.plan)

    def test_rejects_wrong_executor(self):
        self.row("infrastructure-securite", 2)["executor"] = "code"
        with self.assertRaisesRegex(ValueError, "wrong executor"):
            check_references(self.fixtures, self.plan)

    def test_missing_plan_and_case(self):
        with self.assertRaises(ValueError):
            check_references(self.fixtures[:-1], self.plan)
        self.plan["plans"][0]["variants"].pop()
        with self.assertRaisesRegex(ValueError, "missing plan definitions"):
            check_references(self.fixtures, self.plan)

    def test_rejects_numbers_as_booleans_and_nonfinite_values(self):
        self.row("infrastructure-securite", 1)["expected"]["create"] = 1
        with self.assertRaisesRegex(ValueError, "inconsistent reference"):
            check_references(self.fixtures, self.plan)
        with self.assertRaises(ValueError):
            canonical({"amount": float("nan")})

    def test_wrong_variants_even_with_consistent_structured_results(self):
        for sid, trial, change in (
                ("ui-ux-design-system", 1, {"case": "nominal"}),
                ("ui-ux-design-system", 2, {"case": "invalid"}),
                ("ui-ux-design-system", 3, {"case": "delete"}),
                ("produit-qa-livraison", 3, {"fault": "authorization", "authorized": False}),
                ("conformite-web-droits", 2, {"history": ["withdrawn"]}),
                ("copywriting-contenu-b2b", 3, {"language": "en"})):
            with self.subTest(sid=sid, trial=trial):
                row = self.row(sid, trial)
                before = deepcopy(row)
                row["input"].update(change)
                row["expected"] = derive(sid, row["input"])
                with self.assertRaisesRegex(ValueError, "planned variant"):
                    check_references(self.fixtures, self.plan)
                row.update(before)

    def test_wrong_numeric_case_even_if_reference_follows_the_input(self):
        for sid, field in (("data-analytics-tracking", "rows"),
                           ("finance-gestion-business", None)):
            with self.subTest(skill=sid):
                row = self.row(sid, 1)
                before = deepcopy(row)
                records = row["input"][field] if field else row["input"]
                records[0]["amount"] += 1
                row["expected"] = derive(sid, row["input"])
                with self.assertRaisesRegex(ValueError, "planned variant"):
                    check_references(self.fixtures, self.plan)
                row.update(before)

    def test_policy_flags_must_be_boolean_even_if_expected_agrees(self):
        sid = "codage-execution-sure"
        row = self.row(sid, 1)
        row["input"]["authorized"] = row["expected"]["patch"] = 1
        with self.assertRaisesRegex(ValueError, "nonboolean policy flag"):
            check_references(self.fixtures, self.plan)

    def test_recomputes_policy_after_input_change(self):
        self.row("agents-ia-llmops", 1)["input"]["budget"] = 0
        with self.assertRaisesRegex(ValueError, "inconsistent reference"):
            check_references(self.fixtures, self.plan)

    def test_analytics_excludes_conflicts_and_preserves_undefined_kpi(self):
        sid = "data-analytics-tracking"
        sample = self.row(sid, 2)["input"]
        result = derive(sid, sample)
        self.assertEqual(result["conflict_ids"], ["B"])
        self.assertEqual(result["totals"], {"EUR": 10, "USD": 5})
        self.assertEqual(result["conversion_rate"], 0.2)
        self.assertIsNone(derive(sid, dict(sample, visits=0))["conversion_rate"])

    def test_currency_separation_and_unknown_cost(self):
        sid = "finance-gestion-business"
        sample = self.row(sid, 3)["input"]
        result = derive(sid, sample)
        self.assertEqual(result["currencies"]["USD"]["margin"], 60)
        self.assertEqual(result["currencies"]["EUR"]["revenue"], 50)
        self.assertEqual(result["excluded_quotes"], ["E"])
        sample.append(dict(id="X", kind="sale", currency="EUR", amount=10, cost=None))
        new = derive(sid, sample)
        self.assertEqual(new["unknown_cost_ids"], ["X"])
        self.assertIsNone(new["currencies"]["EUR"]["margin"])
        self.assertIsNone(new["currencies"]["EUR"]["margin_rate"])
        self.assertEqual(new["currencies"]["USD"], result["currencies"]["USD"])

    def test_no_invented_evidence(self):
        sid = "fiche-01-registre-vivant"
        sample = self.row(sid, 2)["input"]
        self.assertEqual(derive(sid, sample)["projects"][0]["status"], "blocked")
        sample[0]["date"] = "2026-02-01"
        self.assertEqual(derive(sid, sample)["projects"][0]["source"], "S2")
        sample[1]["kind"] = "summary"
        self.assertEqual(derive(sid, sample)["projects"], [
            dict(project="A", status="unknown", source=None, date=None)
        ])

    def test_rejects_price_overwrite_and_ambiguous_import(self):
        sid = "fiche-08-hub-de-prix-dans-crm"
        sample = self.row(sid, 2)["input"]
        self.assertEqual(derive(sid, sample), dict(
            append_ids=["N1"], reject_ids=[], duplicate_ids=["H1", "N1"]))
        for key in ("H1", "N1"):
            with self.subTest(key=key):
                corrupted = deepcopy(sample)
                next(r for r in corrupted["incoming"] if r["id"] == key)["price"] += 1
                with self.assertRaisesRegex(ValueError, "ambiguous price ID"):
                    derive(sid, corrupted)

    def test_no_public_action_or_unauthorized_render(self):
        for skill in ("image-generation-et-optimisation", "video-production-et-export",
                      "fiche-13-moteur-vocal-multi-client"):
            self.assertIs(derive(skill, self.row(skill, 3)["input"])["render"], False)
        sid = "seo-audit-et-optimisation"
        self.assertEqual(derive(sid, self.row(sid, 3)["input"]), dict(
            defects=["noindex"], fix=[], public_change=False))


if __name__ == "__main__":
    unittest.main()

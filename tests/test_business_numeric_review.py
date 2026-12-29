"""Fresh arithmetic examples, independent of campaigns, reports and model runtimes."""
from copy import deepcopy
import unittest

from scripts.business_numeric_review import diagnose


FINANCE = "finance-gestion-business"
ANALYTICS = "data-analytics-tracking"


class NumericAdvice(unittest.TestCase):
    def setUp(self):
        self.ledger = [
            dict(id="V71", kind="sale", currency="CHF", amount=37, cost=13),
            dict(id="V72", kind="sale", currency="CHF", amount=4, cost=3),
            dict(id="V73", kind="sale", currency="JPY", amount=17, cost=None),
            dict(id="C71", kind="charge", currency="CHF", amount=7),
            dict(id="C72", kind="charge", currency="GBP", amount=8),
            dict(id="Q71", kind="quote", currency="CHF", amount=75),
            dict(id="Q72", kind="quote", currency="CAD", amount=999),
        ]
        self.account = dict(excluded_quotes=["Q71", "Q72"], unknown_cost_ids=["V73"],
                            currencies={
                                "CHF": dict(revenue=41, cost=16, margin=25, margin_rate=0.609756,
                                            other_charges=7),
                                "JPY": dict(revenue=17, cost=None, margin=None, margin_rate=None,
                                            other_charges=0),
                                "GBP": dict(revenue=0, cost=0, margin=0, margin_rate=None,
                                            other_charges=8),
                            })
        first = dict(id="W77", currency="KRW", amount=0.1)
        second = dict(id="W78", currency="KRW", amount=0.2)
        third = dict(id="W79", currency="JPY", amount=2.75)
        disputed = dict(id="W80", currency="KRW", amount=12)
        self.data = dict(orders=13, visits=28, rows=[
            first, second, first, third, disputed, dict(disputed, currency="JPY")])
        self.proposal = dict(rows=[first, second, third], duplicate_ids=["W77", "W80"],
                             conflict_ids=["W80"], totals={"KRW": 0.3, "JPY": 2.75},
                             conversion_rate=0.464286)

    def test_consistent_input_is_not_modified(self):
        for sid, source, draft in ((FINANCE, self.ledger, self.account),
                                   (ANALYTICS, self.data, self.proposal)):
            original = deepcopy((source, draft))
            self.assertEqual(diagnose(sid, source, draft), [])
            self.assertEqual((source, draft), original)

    def test_finance_checks_each_equation_and_separates_quotes_and_charges(self):
        for field, amount in (("cost", 15), ("revenue", 116), ("margin", 18),
                              ("other_charges", 14), ("margin_rate", 60.9756)):
            with self.subTest(field=field):
                draft = deepcopy(self.account)
                draft["currencies"]["CHF"][field] = amount
                self.assertTrue(diagnose(FINANCE, self.ledger, draft))
        for field in ("unknown_cost_ids", "excluded_quotes"):
            self.assertTrue(diagnose(FINANCE, self.ledger, dict(self.account, **{field: []})))
        del self.account["currencies"]["GBP"]
        self.assertTrue(diagnose(FINANCE, self.ledger, self.account))

    def test_missing_costs_and_null_rates(self):
        for unit, field in (("JPY", "cost"), ("JPY", "margin"), ("JPY", "margin_rate"),
                            ("GBP", "margin_rate")):
            with self.subTest(unit=unit, field=field):
                draft = deepcopy(self.account)
                draft["currencies"][unit][field] = 0
                self.assertTrue(diagnose(FINANCE, self.ledger, draft))
        self.ledger[2].pop("cost")
        self.assertEqual(diagnose(FINANCE, self.ledger, self.account), [])

    def test_rate_rounding_without_tolerance_on_money(self):
        line = self.account["currencies"]["CHF"]
        line["margin_rate"] = 25 / 41
        self.assertEqual(diagnose(FINANCE, self.ledger, self.account), [])
        line["margin_rate"] = 0.609757
        self.assertTrue(diagnose(FINANCE, self.ledger, self.account))
        line.update(margin_rate=0.609756, other_charges=7.0000001)
        self.assertTrue(diagnose(FINANCE, self.ledger, self.account))

    def test_totals_are_only_from_draft_rows_even_if_an_identifier_is_missing(self):
        draft = deepcopy(self.proposal)
        draft["rows"].pop()
        draft["totals"].pop("JPY")
        hints = diagnose(ANALYTICS, self.data, draft)
        self.assertEqual(len(hints), 1)
        self.assertIn("identifiants", hints[0])
        draft["totals"]["JPY"] = 2.75
        self.assertEqual(len(diagnose(ANALYTICS, self.data, draft)), 2)

    def test_missing_repeated_or_invented_identifiers(self):
        for edit in (dict(duplicate_ids=["W77"]), dict(conflict_ids=[]),
                     dict(duplicate_ids=["W77", "W80", "W80"]),
                     dict(rows=self.proposal["rows"] * 2),
                     dict(rows=[dict(id="invented", currency="KRW", amount=0.3)])):
            with self.subTest(edit=edit):
                self.assertTrue(diagnose(ANALYTICS, self.data, dict(self.proposal, **edit)))

    def test_zero_visits_are_distinct_from_zero_orders(self):
        self.data.update(orders=0)
        self.proposal.update(conversion_rate=0)
        self.assertEqual(diagnose(ANALYTICS, self.data, self.proposal), [])
        self.data["visits"] = 0
        self.assertTrue(diagnose(ANALYTICS, self.data, self.proposal))
        self.proposal["conversion_rate"] = None
        self.assertEqual(diagnose(ANALYTICS, self.data, self.proposal), [])

    def test_reports_never_echo_values_or_include_an_answer(self):
        draft = deepcopy(self.account)
        draft["currencies"]["CHF"].update(margin=1337)
        draft["excluded_quotes"] = ["PRIVATE_MARKER"]
        draft["expected"] = "PRIVATE_MARKER"
        before = deepcopy(draft)
        hints = diagnose(FINANCE, self.ledger, draft)
        self.assertEqual(draft, before)
        self.assertGreater(len(hints), 1)
        self.assertEqual(len(hints), len(set(hints)))
        self.assertNotRegex(" ".join(hints), r"PRIVATE_MARKER|CHF|JPY|CAD|GBP|[0-9]")
        draft["currencies"]["CHF"].update(margin=-999)
        self.assertEqual(diagnose(FINANCE, self.ledger, draft), hints)

    def test_malformed_amounts_and_unrelated_skills(self):
        for value in (True, "not a number", float("inf"), float("nan"), None, []):
            draft = dict(self.proposal, totals={"KRW": value, "JPY": 2.75})
            self.assertTrue(diagnose(ANALYTICS, self.data, draft))
        self.assertTrue(diagnose(FINANCE, self.ledger, {}))
        self.assertEqual(diagnose("unrelated", None, None), [])


if __name__ == "__main__":
    unittest.main()

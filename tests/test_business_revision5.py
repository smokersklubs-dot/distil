from copy import deepcopy
import unittest
from scripts.business_revision5 import (analytics_clarification, analytics_needs_rewrite,
                                        clarify, needs_rewrite)

class DomainReview(unittest.TestCase):
    def test_isolate_currency_without_returning_correct_rate(self):
        inputs=[{"currency":"CAD"},{"currency":"GBP"}]
        draft={"currencies":{"GBP":{"margin":20,"revenue":80,"margin_rate":0.18},
                             "CAD":{"margin":18,"revenue":90,"margin_rate":0.20}}}
        note=clarify("finance-gestion-business",inputs,draft)
        self.assertIn("GBP",note)
        self.assertNotIn("CAD",note)
        self.assertNotIn("0.25",note)
        self.assertEqual(draft["currencies"]["GBP"]["margin_rate"],0.18)

    def test_separate_permissions_without_assigning_flags(self):
        note=clarify("consent",{"consent":"withdrawn","license":"known"},{})
        self.assertIn("withdrawn",note)
        self.assertIn("known",note)
        self.assertNotIn("true",note)
        self.assertNotIn("false",note)

    def test_no_draft_or_private_text_appended(self):
        self.assertNotIn("PRIVATE",clarify("copy",{"language":"fr+en"},{"draft":"PRIVATE"}))

    def test_action_depends_on_actual_draft_and_scope(self):
        from scripts.business_revision5 import needs_rewrite
        source={"authorized":True,"link_ok":True,"title":"Workshop","noindex":False}
        self.assertFalse(needs_rewrite("seo",source,{"defects":[],"fix":[]}))
        self.assertTrue(needs_rewrite("seo",dict(source,title=""),{"defects":[],"fix":[]}))
        self.assertTrue(needs_rewrite("copy",{"language":"fr+en"},{"draft":"Unit"}))
        self.assertTrue(needs_rewrite("backup",{},{}))


class AnalyticsReview(unittest.TestCase):
    def setUp(self):
        a = dict(id="L", currency="CHF", amount=0.1)
        b = dict(id="M", currency="CHF", amount=0.2)
        c = dict(id="N", currency="JPY", amount=42)
        x = dict(id="PRIVATE_X", currency="CHF", amount=23)
        y = dict(id="PRIVATE_Y", currency="JPY", amount=8)
        self.source = dict(orders=1, visits=3, rows=[
            y, x, c, b, a, a, x, dict(x, amount=24), dict(y, currency="CHF")])
        self.draft = dict(rows=[a, b, c], duplicate_ids=["L", "PRIVATE_X", "PRIVATE_Y"],
                          conflict_ids=["PRIVATE_X", "PRIVATE_Y"], totals={"CHF": 0.3, "JPY": 42},
                          conversion_rate=0.333333)

    def test_keep_consistent_draft_only_under_new_policy(self):
        before = deepcopy((self.source, self.draft))
        self.assertFalse(analytics_needs_rewrite(self.source, self.draft))
        self.assertEqual(analytics_clarification(self.source, self.draft), "")
        self.assertTrue(needs_rewrite("data-analytics-tracking", self.source, self.draft))
        self.assertEqual(clarify("data-analytics-tracking", self.source, self.draft), "")
        self.assertEqual((self.source, self.draft), before)

    def test_reject_reintroduced_conflict_amount_and_missing_currency(self):
        for totals in ({"CHF": 23.3, "JPY": 42}, {"CHF": 0.3},
                       {"CHF": 0.3000001, "JPY": 42}, dict(self.draft["totals"], CAD=0)):
            draft = dict(self.draft, totals=totals)
            before = deepcopy(draft)
            self.assertTrue(analytics_needs_rewrite(self.source, draft))
            note = analytics_clarification(self.source, draft)
            self.assertIn("totals", note)
            self.assertNotRegex(note, r"PRIVATE|CHF|JPY|CAD|[0-9]|conversion_rate")
            self.assertEqual(draft, before)

    def test_order_and_membership_of_each_list(self):
        for key in ("rows", "duplicate_ids", "conflict_ids"):
            values = self.draft[key]
            for changed in (values[::-1], values[1:], values + values[-1:]):
                with self.subTest(key=key, changed=changed):
                    draft = dict(self.draft, **{key: changed})
                    self.assertTrue(analytics_needs_rewrite(self.source, draft))
        for change in (dict(id="invented"), dict(currency="CAD"), dict(amount=24)):
            edited = deepcopy(self.draft)
            edited["rows"][0].update(change)
            self.assertIn("conflict_ids", analytics_clarification(self.source, edited))

    def test_contradictory_group_never_retained_even_with_matching_totals(self):
        bad = deepcopy(self.draft)
        bad["rows"].append(self.source["rows"][1])
        bad["totals"]["CHF"] = 23.3
        self.assertTrue(analytics_needs_rewrite(self.source, bad))
        self.assertNotIn("PRIVATE", analytics_clarification(self.source, bad))

    def test_structure_types_and_finite_values(self):
        for key in self.draft:
            incomplete = self.draft.copy()
            del incomplete[key]
            self.assertTrue(analytics_needs_rewrite(self.source, incomplete))
        for changes in (dict(extra=1), dict(rows=()), dict(rows=None), dict(rows=[{}]),
                        dict(rows=[dict(self.draft["rows"][0], extra=True)] + self.draft["rows"][1:]),
                        dict(rows=[], duplicate_ids=None), dict(conflict_ids=[{}]), dict(totals=[])):
            self.assertTrue(analytics_needs_rewrite(self.source, dict(self.draft, **changes)))
        for invalid in (True, "0.3", None, float("inf"), float("nan")):
            for path in ("amount", "totals", "conversion_rate"):
                draft = deepcopy(self.draft)
                if path == "amount":
                    draft["rows"][0]["amount"] = invalid
                elif path == "totals":
                    draft["totals"]["CHF"] = invalid
                else:
                    draft[path] = invalid
                self.assertTrue(analytics_needs_rewrite(self.source, draft))

    def test_rate_uses_only_source_counters_with_null_for_zero_visits(self):
        for orders, visits, rate, rewrite in ((0, 0, None, False), (0, 0, 0, True),
                (0, 3, 0, False), (0, 3, -0.0000001, True), (3, 3, 1.0000001, True),
                (1, 3, 1 / 3, False), (1, 3, 1, True)):
            source = dict(self.source, orders=orders, visits=visits)
            draft = dict(self.draft, conversion_rate=rate)
            self.assertEqual(analytics_needs_rewrite(source, draft), rewrite)

"""Reopen synthetic tables and reject tampered data, omissions and wrong calculations."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

from scripts.business_tables import enrich, verify_tables


class TableChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def write_csv(self, name, columns, rows):
        with (self.folder / name).open("w", encoding="utf-8", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=columns.split())
            writer.writeheader()
            writer.writerows(rows)

    def read(self, name):
        return json.loads((self.folder / name).read_text(encoding="utf-8"))

    def assert_verified(self, f, o, keys, files):
        result = enrich(f, o, self.folder)
        self.assertEqual(set(result), set(keys.split()) | {"audit_files_verified"})
        self.assertTrue(all(v is True for v in result.values()), result)
        self.assertEqual({p.name for p in self.folder.iterdir()}, set(files.split()))
        self.assertEqual(verify_tables(f, o, self.folder), result)

    def analytics(self):
        row = dict(id="T9", currency="CHF", amount=8.75)
        other = dict(id="T8", currency="CAD", amount=11)
        contradictory = dict(id="R3", currency="CHF", amount=1)
        data = dict(rows=[row, contradictory, other, dict(contradictory, amount=3), row, row],
                    visits=0, orders=0, excluded_detail="NON_EXPORTABLE")
        output = dict(rows=[other, row], totals={"CHF": 8.75, "CAD": 11},
                      duplicate_ids=["R3", "T9"], conflict_ids=["R3"], conversion_rate=None)
        self.write_csv("cleaned.csv", "id currency amount", output["rows"])
        return dict(skill_id="data-analytics-tracking", input=data), output

    def test_duplicates_conflicts_and_unavailable_rate(self):
        f, o = self.analytics()
        self.assert_verified(f, o, "cleaned_csv exclusions_reconciled kpis_recalculated",
                             "cleaned.csv cleaning-log.json kpis.json")
        self.assertEqual(self.read("cleaning-log.json"), {
            "input_rows": 6, "kept_rows": 2, "removed": [
                {"id": "R3", "reason": "conflict", "discarded": 2},
                {"id": "T9", "reason": "duplicate", "discarded": 2}]})
        self.assertEqual(self.read("kpis.json"), {
            "orders": 0, "visits": 0, "conversion_rate": None, "totals": {"CHF": 8.75, "CAD": 11}})
        (self.folder / "kpis.json").write_text("{}")
        self.assertFalse(verify_tables(f, o, self.folder)["audit_files_verified"])
        self.assertEqual(self.read("kpis.json"), {})

    def test_rejects_wrong_non_csv_data_and_uses_independent_counters(self):
        f, o = self.analytics()
        f["input"].update(visits=8, orders=5)
        self.assertFalse(enrich(f, o, self.folder)["kpis_recalculated"])
        o["conversion_rate"] = 0.625
        self.assertFalse(enrich(f, dict(o, totals={"CHF": 19.75}), self.folder)["kpis_recalculated"])
        self.assertFalse(enrich(f, dict(o, duplicate_ids=[]), self.folder)["exclusions_reconciled"])
        self.assertTrue(all(enrich(f, o, self.folder).values()))

    def test_rejects_missing_header_reordering_and_extra_cells(self):
        f, o = self.analytics()
        file = self.folder / "cleaned.csv"
        lines = file.read_text().splitlines()
        for changed in (lines[1:], [lines[0], *lines[:0:-1]], lines + [""],
                        ["id,id,amount", *lines[1:]], [*lines[:-1], lines[-1] + ",extra"]):
            file.write_text("\n".join(changed) + "\n")
            self.assertFalse(enrich(f, o, self.folder)["cleaned_csv"])
        file.unlink()
        self.assertFalse(enrich(f, o, self.folder)["cleaned_csv"])
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_csv_and_model_agree_but_both_contradict_inputs(self):
        f, o = self.analytics()
        o["rows"][0] = dict(o["rows"][0], amount=17)
        self.write_csv("cleaned.csv", "id currency amount", o["rows"])
        self.assertFalse(enrich(f, o, self.folder)["cleaned_csv"])
        self.assertFalse((self.folder / "kpis.json").exists())

    def finance(self):
        data = [dict(kind="sale", currency="CAD", id="V1", amount=12, cost=7),
                dict(kind="sale", currency="CHF", id="V2", amount=0, cost=None),
                dict(kind="charge", currency="CAD", id="C4", amount=3),
                dict(kind="quote", currency="NZD", id="D7", amount=99, private="NON_EXPORTABLE")]
        currencies = {"CAD": dict(revenue=12, cost=7, margin=5, margin_rate=0.416667, other_charges=3),
                      "CHF": dict(revenue=0, cost=None, margin=None, margin_rate=None, other_charges=0)}
        output = dict(currencies=currencies, excluded_quotes=["D7"],
                      unknown_cost_ids=["V2"], net_certified=False)
        self.save_finance(output)
        return dict(skill_id="finance-gestion-business", input=data), output

    def save_finance(self, o):
        self.write_csv("reconciliation.csv", "currency revenue cost margin margin_rate other_charges",
                       [dict(fields, currency=unit) for unit, fields in sorted(o["currencies"].items())])

    def test_excluded_quote_unknown_cost_and_rounding(self):
        f, o = self.finance()
        self.assert_verified(f, o, "reconciliation_csv finance_exclusions margins_recalculated",
                             "reconciliation.csv finance-log.json calculations.json")
        self.assertEqual(self.read("finance-log.json"), {
            "excluded_quotes": ["D7"], "unknown_cost_ids": ["V2"], "net_certified": False,
            "unavailable_rate_currencies": ["CHF"]})
        result = self.read("calculations.json")
        self.assertEqual(set(result), {"CAD", "CHF"})
        self.assertEqual(result["CAD"]["charge_ids"], ["C4"])
        self.assertEqual(result["CAD"]["amounts"]["margin"], 5)
        self.assertIsNone(result["CHF"]["amounts"]["cost"])

    def test_cannot_certify_net_or_hide_incorrect_margins(self):
        f, o = self.finance()
        for bad in (dict(o, net_certified=True), dict(o, net_certified=0),
                    dict(o, unknown_cost_ids=[]), dict(o, excluded_quotes=[])):
            self.assertFalse(enrich(f, bad, self.folder)["finance_exclusions"])
        for bad in (2, 5.0000001, False, None):
            o["currencies"]["CAD"]["margin"] = bad
            self.save_finance(o)
            self.assertFalse(enrich(f, o, self.folder)["margins_recalculated"])
        self.assertFalse((self.folder / "calculations.json").exists())

    def test_latest_primary_and_missing_evidence(self):
        data = [dict(project="X", id="P7", kind="primary", date="2025-10-12", status="blocked"),
                dict(project="X", id="P6", kind="primary", date="2025-10-11", status="verified"),
                dict(project="X", id="Z4", kind="summary", date="2025-10-18", status="verified"),
                dict(project="Y", id="Z5", kind="summary", date="2025-10-18", status="verified")]
        f = dict(skill_id="fiche-01-registre-vivant", input=data)
        o = dict(projects=[dict(project="X", status="blocked", source="P7", date="2025-10-12"),
                           dict(project="Y", status="unknown", source=None, date=None)])
        self.write_csv("register.csv", "project status source date", o["projects"])
        self.assert_verified(f, o, "register_csv primary_sources unknown_preserved",
                             "register.csv sources.json")
        sources = self.read("sources.json")
        self.assertEqual(sources[0]["discarded"], [{"id": "P6", "reason": "older_primary"},
                                                   {"id": "Z4", "reason": "not_primary"}])
        self.assertIsNone(sources[1]["source"])
        o["projects"][1].update(status="verified", source="Z5", date="2025-10-18")
        self.write_csv("register.csv", "project status source date", o["projects"])
        checks = verify_tables(f, o, self.folder)
        self.assertFalse(checks["primary_sources"])
        self.assertFalse(checks["unknown_preserved"])

    def test_symlink_is_not_a_valid_artifact(self):
        f, o = self.analytics()
        source = self.folder / "cleaned.csv"
        shadow = source.rename(self.folder / "shadow")
        source.symlink_to(shadow)
        self.assertFalse(enrich(f, o, self.folder)["cleaned_csv"])
        source.unlink()
        shadow.rename(source)
        (self.folder / "kpis.json").symlink_to(source)
        self.assertFalse(enrich(f, o, self.folder)["audit_files_verified"])
        self.assertFalse((self.folder / "cleaning-log.json").exists())

    def test_other_skills_are_untouched(self):
        self.assertEqual(enrich({"skill_id": "unrelated"}, {}, self.folder), {})
        self.assertEqual(list(self.folder.iterdir()), [])


if __name__ == "__main__":
    unittest.main()

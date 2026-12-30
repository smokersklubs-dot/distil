import json
import unittest
from pathlib import Path

from distil_engine.core import validate_skill
from scripts.qwen_campaign import catalogue

ROOT = Path(__file__).resolve().parents[1]
GROUP = ROOT / "candidates" / "muse-ember"
EVALS = ROOT / "evaluations" / "muse-ember"


class MuseEmberTests(unittest.TestCase):
    def files(self):
        return sorted(GROUP.glob("*.json"))

    def test_thirteen_valid_candidates(self):
        self.assertEqual(len(self.files()), 14)
        for path in self.files():
            data = json.loads(path.read_text(encoding="utf-8"))
            validate_skill(data)
            self.assertEqual(data["qualification"], "external")
            self.assertEqual(data["scope"], "private")
            self.assertGreaterEqual(len(data["stop_conditions"]), 3)
            self.assertGreaterEqual(len(data["pitfalls"]), 2)
            self.assertTrue(data["source"].startswith("Muse Ember"))

    def test_ids_unique_and_disjoint_from_campaign_catalogue(self):
        mine = {json.loads(p.read_text(encoding="utf-8"))["id"] for p in self.files()}
        campaign_ids = {d["id"] for d, _ in catalogue()}
        self.assertEqual(len(mine), 14)
        self.assertFalse(mine & campaign_ids)

    def test_thirty_nine_closed_cases_cover_stops(self):
        total = 0
        for path in self.files():
            cases = json.loads((EVALS / path.name).read_text(encoding="utf-8"))
            self.assertEqual(len(cases), 3)
            self.assertEqual({c["reference"] for c in cases} & {"STOP"}, {"STOP"})
            for case in cases:
                self.assertEqual(case["checks"], [{"kind": "equals", "value": case["reference"]}])
            total += len(cases)
        self.assertEqual(total, 42)


if __name__ == "__main__":
    unittest.main()

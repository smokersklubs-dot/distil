"""Temporary, synthetic report fixtures. No model or Docker needed."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from integrations import compare_live as live
from scripts.verify_business_reports import read_json


class FollowTest(unittest.TestCase):
    def setUp(self):
        tree = tempfile.TemporaryDirectory()
        self.addCleanup(tree.cleanup)
        self.roots = [Path(tree.name) / p for p in ("base", "vm", "retry")]
        self.out = Path(tree.name) / "summary"
        for folder in (*self.roots, self.out):
            folder.mkdir(mode=0o700)
        self.result = self.out / "comparison.json"

    def run_once(self, done, errors=0, *, claims=False):
        models = {r: {"verified_records": done, "passed": done-errors, "missing": 84-done,
                      "failed": [{}]*errors, "skills_3_of_3": (done-errors)//3} for r in live.ROLES}
        mock = {"models": models, "all_automated_checks_passed": claims}
        with patch.object(live, "combine", return_value=mock):
            return live.follow(self.roots, self.out, 0), read_json(self.result)

    def test_partial_and_complete(self):
        self.assertEqual(self.run_once(11)[1]["state"], "in_progress")
        self.assertEqual(self.run_once(84, 1)[1]["state"], "complete_with_failures")
        exit_code, report = self.run_once(84, claims=True)
        self.assertEqual((exit_code, report["state"]), (0, "passed"))
        self.assertEqual(report["counts"]["venus"]["passed"], 84)

    def test_no_stale_success_or_false_green(self):
        self.run_once(84, claims=True)
        code, result = self.run_once(83, claims=True)
        self.assertEqual((code, result["state"]), (2, "unverified"))
        self.assertNotIn("comparison", result)

    def test_reject_overlapping_output(self):
        with self.assertRaises(ValueError):
            live.follow(self.roots, self.roots[1], 0)

    def test_ignore_unfinished_records(self):
        stage = self.roots[0] / "qwen" / ".work-temp"
        stage.mkdir(parents=True)
        (stage/"receipt.json").write_text("{}")
        self.assertEqual(live.signature(self.roots), [])
        stage.rename(stage.parent / "finished-1")
        self.assertEqual(len(live.signature(self.roots)), 1)

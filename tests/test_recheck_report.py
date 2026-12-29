"""Synthetic, temporary inputs to the composite report. No model or VM is started."""
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from distil_engine.core import canonical, digest
from integrations.recheck import report
from scripts import vps_campaign as c


class SyntheticClient:
    def __init__(self, *values):
        self.values = iter(values)
        self.calls = []

    def __call__(self, prompt, response_format):
        raw = canonical(next(self.values))
        self.receipt = {"prompt_eval_count": 11, "eval_count": 3, "total_duration": 200}
        self.calls.append({"receipt": self.receipt, "schema_hash": digest(response_format),
                           "raw_hash": digest(raw), "prompt_hash": digest(prompt)})
        return raw


class RecheckReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_list, cls.skills, cls.base = c.prepare()
        cls.fixtures = {c.slot(f): f for f in cls.fixture_list}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.primary, self.ui, self.retry = [Path(tmp.name) / n for n in ("primary", "ui", "retry")]
        self.primary.mkdir()
        self.retry.mkdir()
        # Freeze the local code snapshot during each test.
        stub = patch.object(c, "prepare", return_value=(self.fixture_list, self.skills, self.base))
        stub.start()
        self.addCleanup(stub.stop)
        weights = {role: {"sha256": digest(role), "binary_sha256": digest("test-binary"),
                          "bytes": 17, "files": 1} for role in c.ROLES}
        policy = dict(self.base, code=report.LEGACY_CODE, tools_image="sha256:" + digest("tools"),
                      engine_image="sha256:" + digest("engine"))
        self.first = c.manifest(self.primary, policy, weights)
        self.third = c.manifest(self.retry, report.recheck_policy(self.first), weights)
        self.f = self.fixtures[report.SKILL + "-2"]
        self.good = self.f["expected"]
        self.bad = dict(self.good, totals={**self.good["totals"], "EUR": 30})

    def browser(self):
        self.ui.mkdir(exist_ok=True)
        policy = dict(self.first["policy"], tools_image="sha256:" + digest("VM tools"),
                      browser_vm="tcg-v1-chromium-180s", primary_run=digest(self.first))
        return c.manifest(self.ui, policy, self.first["models"])

    def combine(self):
        return report.combine(self.primary, self.ui, self.retry)

    def put(self, primary, *answers, role="qwen", fixture=None):
        root, run = (self.primary, self.first) if primary else (self.retry, self.third)
        return c.record(root, run, role, fixture or self.f, self.skills, SyntheticClient(*answers))

    def test_partial_report_is_read_only_before_chromium(self):
        self.assertEqual(report.load_primary(self.primary), self.first)
        self.assertEqual(self.third["policy"]["target"], 9)
        self.assertEqual(self.third["policy"]["business_revision"], 6)
        self.assertEqual(self.third["policy"]["primary_run"], digest(self.first))
        output = StringIO()
        with patch("sys.argv", ["report", str(self.primary), str(self.ui), str(self.retry)]), redirect_stdout(output):
            self.assertEqual(report.main(), 1)
        result = json.loads(output.getvalue())
        self.assertFalse(result["all_automated_checks_passed"])
        self.assertEqual(result["fully_qualified"], 0)
        self.assertEqual(sum(m["missing"] for m in result["models"].values()), 252)
        self.assertFalse(self.ui.exists())
        for root in (self.primary, self.retry):
            self.assertEqual([p.name for p in root.iterdir()], ["run.json"])
        self.ui.mkdir()
        self.assertEqual(self.combine(), result)
        self.assertEqual(self.combine_after_browser()["models"], result["models"])

    def combine_after_browser(self):
        second = self.browser()
        combined = self.combine()
        self.assertEqual(combined["secondary_run"], second["id"])
        return combined

    def test_all_nine_replace_the_whole_skill_without_double_counting_calls(self):
        other = self.fixtures["agents-ia-llmops-1"]
        self.put(True, other["expected"], fixture=other)
        for role in c.ROLES:
            for n in (1, 2, 3):
                f = self.fixtures[report.SKILL + "-" + str(n)]
                good = f["expected"]
                old = self.put(True, good, self.bad if n == 2 else good, role=role, fixture=f)
                self.assertEqual(old["row"]["revision_action"], "rewrite")
                new = self.put(False, good, role=role, fixture=f)
                self.assertEqual(new["row"]["revision_action"], "retain")
        status = self.combine()
        self.assertFalse(status["all_automated_checks_passed"])
        for role, model in status["models"].items():
            count = 4 if role == "qwen" else 3
            self.assertEqual((model["verified_records"], model["completed"], model["passed"],
                              model["calls_completed"]), (count,) * 4)
            self.assertEqual((model["prompt_tokens"], model["generated_tokens"]), (count * 11, count * 3))
            self.assertEqual(model["missing"], 84 - count)
            self.assertEqual(model["skills_3_of_3"], 1)
            self.assertEqual(model["recheck"]["passed"], 3)
            self.assertFalse(model["failed"])

    def test_better_old_answer_cannot_replace_missing_or_failed_retry(self):
        self.put(True, self.good, self.good)
        model = self.combine()["models"]["qwen"]
        self.assertEqual(model["passed"], 0)
        self.assertIn(c.slot(self.f), model["missing_slots"])
        c.atomic(self.retry / "comparison.json", {"all_automated_checks_passed": True})
        self.put(False, self.bad, self.bad)
        model = self.combine()["models"]["qwen"]
        self.assertEqual((model["passed"], model["calls_completed"], model["recheck"]["missing"]), (0, 2, 2))
        self.assertEqual(model["failed"][0]["slot"], c.slot(self.f))

    def test_old_receipt_and_fresh_artifacts_are_reopened(self):
        self.put(True, self.good, self.bad)
        self.put(False, self.good)
        old = self.primary / "qwen" / c.slot(self.f) / "answers.json"
        answers = c.read_json(old)
        c.atomic(old, [answers[0], answers[0]])
        with self.assertRaises(ValueError):
            self.combine()
        c.atomic(old, answers)
        csv = self.retry / "qwen" / c.slot(self.f) / "artifacts" / c.slot(self.f) / "cleaned.csv"
        csv.write_text("changed\n")
        with self.assertRaises(ValueError):
            self.combine()

    def test_reject_foreign_slot_and_copied_v5_receipt(self):
        self.put(True, self.good, self.good)
        shutil.copytree(self.primary / "qwen", self.retry / "qwen")
        with self.assertRaises(ValueError):
            self.combine()
        (self.retry / "qwen" / c.slot(self.f)).rename(self.retry / "qwen" / "agents-ia-llmops-1")
        with self.assertRaises(ValueError):
            self.combine()

    def test_reject_wrong_parent_or_recheck_protocol_and_weights(self):
        second = self.browser()
        for key, value in (("primary_run", digest("different")), ("business_revision", 5),
                           ("code", report.LEGACY_CODE), ("recheck_code", digest("changed")),
                           ("tools_image", second["policy"]["tools_image"]), ("target", 1),
                           ("skill", "other"), ("extra", True)):
            with self.subTest(key=key):
                c.atomic(self.retry / "run.json", dict(self.third, policy={**self.third["policy"], key: value}))
                with self.assertRaises(ValueError):
                    self.combine()
        models = self.third["models"]
        for update in ({"models": dict(models, qwen=dict(models["qwen"], bytes=42))},
                       {"id": self.first["id"]}, {"id": second["id"]}):
            c.atomic(self.retry / "run.json", {**self.third, **update})
            with self.assertRaises(ValueError):
                self.combine()

    def test_reject_unknown_primary_code_and_inconsistent_browser(self):
        second = self.browser()
        c.atomic(self.ui / "run.json", dict(second, policy=dict(second["policy"], primary_run=digest("wrong"))))
        with self.assertRaises(ValueError):
            self.combine()
        unknown = dict(self.first, policy=dict(self.first["policy"], code=digest("unknown")))
        c.atomic(self.primary / "run.json", unknown)
        with self.assertRaises(ValueError):
            report.load_primary(self.primary)
        with self.assertRaises(ValueError):
            report.recheck_policy(unknown)

    def test_reject_unrecognised_browser_data_before_manifest(self):
        self.ui.mkdir()
        (self.ui / "qwen").mkdir()
        with self.assertRaises(ValueError):
            self.combine()

"""Temporary synthetic trials. No model, VM or network is used."""
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from distil_engine.core import canonical, digest
from integrations.recheck import report as analytics
from integrations.targeted import policy, report
from scripts import vps_campaign as c


class SyntheticClient:
    def __init__(self, value):
        self.value = value
        self.calls = []

    def __call__(self, prompt, response_format):
        raw = canonical(self.value)
        self.receipt = {"prompt_eval_count": 13, "eval_count": 5, "total_duration": 200}
        self.calls.append({"receipt": self.receipt, "schema_hash": digest(response_format),
                           "raw_hash": digest(raw), "prompt_hash": digest(prompt)})
        return raw


class TargetedReportTests(unittest.TestCase):
    sid = "agents-ia-llmops"

    @classmethod
    def setUpClass(cls):
        cls.fs, cls.skills, cls.base = c.prepare()
        cls.cases = {c.slot(f): f for f in cls.fs}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paths = [Path(tmp.name) / n for n in ("primary", "browser", "retry", "targets")]
        self.primary, self.ui, self.retry, self.targets = self.paths
        self.target = self.targets / self.sid
        self.primary.mkdir()
        self.retry.mkdir()
        weights = {role: {"sha256": digest(role), "binary_sha256": digest("test-binary"),
                          "bytes": 17, "files": 1} for role in c.ROLES}
        baseline = dict(self.base, code=analytics.LEGACY_CODE, tools_image="sha256:" + digest("tools"),
                        engine_image="sha256:" + digest("engine"))
        self.first = c.manifest(self.primary, baseline, weights)
        self.third = c.manifest(self.retry, analytics.recheck_policy(self.first), weights)
        self.f = self.cases[self.sid + "-2"]

    def start(self):
        self.target.mkdir(parents=True, exist_ok=True)
        self.batch, self.updated, expected = policy.prepare_target(self.first, self.sid)
        self.run = c.manifest(self.target, expected, self.first["models"])

    def combine(self):
        return report.combine(*self.paths)

    def test_missing_and_empty_folders_never_reuse_old_successes(self):
        for role in c.ROLES:
            for n in (1, 2, 3):
                f = self.cases[self.sid + "-" + str(n)]
                c.record(self.primary, self.first, role, f, self.skills, SyntheticClient(f["expected"]))
        output = StringIO()
        with patch("sys.argv", ["report", *map(str, self.paths)]), redirect_stdout(output):
            self.assertEqual(report.main(), 1)
        result = json.loads(output.getvalue())
        self.assertFalse(self.targets.exists())
        self.assertFalse(result["all_automated_checks_passed"])
        self.assertEqual(result["fully_qualified"], 0)
        self.assertIsNone(result["targeted_runs"][self.sid])
        for model in result["models"].values():
            self.assertEqual((model["verified_records"], model["missing"], model["passed"]), (0, 84, 0))
            self.assertEqual(model["targeted"][self.sid]["missing"], 3)
            self.assertEqual(len(set(model["missing_slots"])), 84)
        self.target.mkdir(parents=True)
        self.assertEqual(result, self.combine())

    def test_new_trials_replace_complete_skill_across_all_roles(self):
        self.start()
        for role in c.ROLES:
            for f in self.batch:
                c.record(self.primary, self.first, role, f, self.skills, SyntheticClient(f["expected"]))
                c.record(self.target, self.run, role, f, self.updated, SyntheticClient(f["expected"]))
        f = self.cases[analytics.SKILL + "-2"]
        c.record(self.retry, self.third, "qwen", f, self.skills, SyntheticClient(f["expected"]))
        result = self.combine()
        self.assertEqual(result["targeted_runs"][self.sid], self.run["id"])
        self.assertEqual(result["targeted_policies"][self.sid], self.run["policy"])
        for role, model in result["models"].items():
            n = 4 if role == "qwen" else 3
            self.assertEqual((model["verified_records"], model["completed"], model["passed"],
                              model["calls_completed"]), (n,) * 4)
            self.assertEqual((model["generated_tokens"], model["prompt_tokens"]), (5 * n, 13 * n))
            self.assertEqual(model["targeted"][self.sid]["passed"], 3)
            self.assertEqual(model["recheck"]["passed"], n - 3)
            self.assertEqual(model["skills_3_of_3"], 1)

    def test_failed_replacement_is_counted_even_if_original_succeeded(self):
        self.start()
        c.record(self.primary, self.first, "qwen", self.f, self.skills, SyntheticClient(self.f["expected"]))
        wrong = dict(self.f["expected"], reason_code="budget")
        c.record(self.target, self.run, "qwen", self.f, self.updated, SyntheticClient(wrong))
        c.atomic(self.target / "comparison.json", {"all_automated_checks_passed": True})
        model = self.combine()["models"]["qwen"]
        self.assertEqual((model["passed"], model["missing"]), (0, 83))
        self.assertEqual(model["failed"][0]["slot"], c.slot(self.f))
        self.assertEqual(model["targeted"][self.sid]["failed"], model["failed"])
        c.atomic(self.primary / "qwen" / c.slot(self.f) / "answers.json", [])
        with self.assertRaises(ValueError):
            self.combine()

    def test_chromium_and_analytics_keep_their_own_contracts(self):
        self.ui.mkdir()
        vm_policy = dict(self.first["policy"], tools_image="sha256:" + digest("vm tools"),
                         browser_vm="tcg-v1-chromium-180s", primary_run=digest(self.first))
        second = c.manifest(self.ui, vm_policy, self.first["models"])
        f = self.cases["ui-ux-design-system-1"]
        # Fails the reference check before any Chromium startup.
        c.record(self.ui, second, "qwen", f, self.skills, SyntheticClient(dict(f["expected"], case="bad")))
        result = self.combine()
        self.assertEqual(result["secondary_run"], second["id"])
        self.assertEqual(result["models"]["qwen"]["failed"][0]["slot"], c.slot(f))
        c.atomic(self.retry / "run.json", dict(self.third, id=second["id"]))
        with self.assertRaises(ValueError):
            self.combine()

    def test_invalid_assignments_never_become_targets(self):
        for bad in ((self.sid, self.sid), (analytics.SKILL,), ("ui-ux-design-system",), ("unknown",)):
            with self.subTest(skills=bad), patch.object(policy, "SKILLS", bad), self.assertRaises(ValueError):
                self.combine()

    def test_reject_copied_receipts_and_unassigned_slots(self):
        self.start()
        c.record(self.primary, self.first, "qwen", self.f, self.skills, SyntheticClient(self.f["expected"]))
        shutil.copytree(self.primary / "qwen", self.target / "qwen")
        with self.assertRaises(ValueError):
            self.combine()
        (self.target / "qwen" / c.slot(self.f)).rename(self.target / "qwen" / (analytics.SKILL + "-2"))
        with self.assertRaises(ValueError):
            self.combine()

    def test_reject_wrong_run_code_weights_or_scope(self):
        self.start()
        models = self.run["models"]
        for update in ({"id": self.first["id"]}, {"id": self.third["id"]},
                       {"models": dict(models, qwen=dict(models["qwen"], bytes=42))},
                       {"policy": dict(self.run["policy"], code=digest("wrong"))},
                       {"policy": dict(self.run["policy"], target=1)}):
            c.atomic(self.target / "run.json", {**self.run, **update})
            with self.assertRaises(ValueError):
                self.combine()

    def test_incomplete_or_linked_replacements_fail_closed(self):
        self.targets.mkdir()
        self.target.symlink_to(self.retry, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.combine()
        self.target.unlink()
        (self.target / "qwen").mkdir(parents=True)
        with self.assertRaises(ValueError):
            self.combine()

    def test_stray_files_and_undeclared_campaigns_are_rejected(self):
        self.targets.mkdir()
        stray = self.targets / "other"
        stray.write_text("foreign")
        with self.assertRaises(ValueError):
            self.combine()
        stray.unlink()
        stray.mkdir()
        with self.assertRaises(ValueError):
            self.combine()

    def test_empty_manifest_is_pending_but_stage_without_receipt_is_invalid(self):
        self.start()
        for model in self.combine()["models"].values():
            self.assertEqual(model["targeted"][self.sid]["missing"], 3)
        (self.target / "qwen" / c.slot(self.f)).mkdir(parents=True)
        with self.assertRaises(ValueError):
            self.combine()

    def test_rehashed_forged_tool_traces_are_rejected_for_read_and_stop(self):
        self.start()
        for n in (1, 2, 3):
            f = self.cases[self.sid + "-" + str(n)]
            c.record(self.target, self.run, "qwen", f, self.updated, SyntheticClient(f["expected"]))
            slot = c.slot(f)
            stage = self.target / "qwen" / slot
            folder = stage / "artifacts" / slot
            trace = folder / "tool-trace.json"
            original = c.read_json(trace)
            receipt = c.read_json(stage / "receipt.json")
            forged = [{"tool": "read_catalog", "result": [{"id": "P1", "price": -1}]}]
            with self.subTest(trial=n):
                c.atomic(trace, forged)
                receipt["row"]["artifact_hashes"] = c.hashes(folder)
                c.atomic(stage / "receipt.json", receipt)
                with self.assertRaisesRegex(ValueError, "Tool trace"):
                    self.combine()
                c.atomic(trace, original)
                receipt["row"]["artifact_hashes"] = c.hashes(folder)
                c.atomic(stage / "receipt.json", receipt)
        self.assertEqual(self.combine()["models"]["qwen"]["targeted"][self.sid]["passed"], 3)

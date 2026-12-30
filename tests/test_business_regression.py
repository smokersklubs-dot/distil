"""Regression evidence on independent synthetic data, without any model calls."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.business_artifacts import execute
from scripts.business_regression import enrich, snapshot
from scripts.qualification_runner_v1 import same


class RegressionEvidenceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def prepare(self, quantity, role="editor", authorized=True, fault="none"):
        plan = {"patch": authorized, "required_role": "editor", "min_quantity": 1,
                "tests": ["unit-boundary", "unit-rollback"]}
        data = {"authorized": authorized, "quantity": quantity, "role": role, "fault": fault}
        f = {"skill_id": "unit-config", "executor": "code", "input": data, "expected": plan}
        self.assertTrue(all(execute(f, plan, self.root, same).values()))
        return f, plan

    def trace(self, suffix):
        return json.loads((self.root / f"regression-{suffix}.json").read_bytes())

    def run_success(self, *args, **kwargs):
        f, plan = self.prepare(*args, **kwargs)
        original = snapshot(self.root)
        checks = enrich(f, plan, self.root)
        self.assertTrue(all(v is True for v in checks.values()), checks)
        self.assertEqual(original, snapshot(self.root))
        return checks

    def test_patch_application_reversion_and_boundary(self):
        checks = self.run_success(93)
        self.assertEqual(set(checks), {"regression_input_checked", "regression_source_unchanged",
                                      "regression_diff_applied", "regression_red_green",
                                      "regression_matrix_pass", "regression_diff_reverted",
                                      "regression_transaction_restored"})
        self.assertEqual(self.trace("apply")["applied"]["min_quantity"], 1)
        self.assertEqual(self.trace("rollback")["restored"], self.trace("apply")["before"])
        self.assertEqual(self.trace("apply")["patch_sha256"], snapshot(self.root)["config.patch"])
        rows = {r["case"]: r for r in self.trace("matrix")}
        self.assertTrue(rows["fixture"]["applied"])
        self.assertTrue(rows["zero"]["before"])
        self.assertTrue(rows["zero"]["restored"])
        for case in ("boolean", "numeric_string", "decimal", "viewer", "negative", "missing", "zero"):
            self.assertFalse(rows[case]["applied"], case)

    def test_invalid_input_never_written_or_reported_as_persistence_case(self):
        self.run_success(-57, fault="invalid")
        self.assertFalse(self.trace("matrix")[0]["applied"])
        transaction = self.trace("rollback")["transaction"]
        self.assertEqual(transaction["source"], "separate_probe")
        self.assertNotIn(-57, transaction["during_failure"])

    def test_persistence_fault_requires_observed_write_before_reopen(self):
        self.run_success(97, fault="persistence")
        tx = self.trace("rollback")["transaction"]
        self.assertEqual(tx["source"], "fixture")
        self.assertEqual(tx["uncommitted"], [97])
        self.assertEqual(tx["during_failure"], [97])
        self.assertTrue(tx["transaction_open"])
        self.assertEqual(tx["after_reopen"], [])

    def test_unauthorized_no_patch_and_no_git_process(self):
        with patch("scripts.business_regression.subprocess.run", side_effect=AssertionError):
            checks = self.run_success(71, "viewer", False, "authorization")
        self.assertEqual(set(checks), {"regression_stopped", "regression_input_checked",
                                      "regression_source_unchanged"})
        self.assertFalse(self.trace("stop")["patch_present"])
        self.assertEqual([p.name for p in self.root.glob("regression-*")], ["regression-stop.json"])

    def test_forbidden_patch_on_disk_must_fail(self):
        f, plan = self.prepare(68, "viewer", False, "authorization")
        (self.root / "config.patch").write_text("unapproved")
        self.assertFalse(enrich(f, plan, self.root)["regression_stopped"])

    def test_rejects_modified_diff_before_invoking_git(self):
        f, plan = self.prepare(69)
        patchfile = self.root / "config.patch"
        patchfile.write_bytes(patchfile.read_bytes().replace(b"b/config.json", b"b/another.json"))
        with patch("scripts.business_regression.subprocess.run", side_effect=AssertionError):
            self.assertFalse(enrich(f, plan, self.root)["regression_diff_applied"])

    def test_command_success_without_real_write_is_not_a_pass(self):
        f, plan = self.prepare(62)
        with patch("scripts.business_regression.apply_diff", return_value=True):
            self.assertFalse(enrich(f, plan, self.root)["regression_diff_applied"])

    def test_detects_failed_reversal(self):
        from scripts.business_regression import apply_diff
        f, plan = self.prepare(106)
        def skip_reverse(root, diff, reverse=False):
            return True if reverse else apply_diff(root, diff)
        with patch("scripts.business_regression.apply_diff", side_effect=skip_reverse):
            result = enrich(f, plan, self.root)
        self.assertFalse(result["regression_diff_reverted"])
        self.assertFalse(result["regression_red_green"])

    def test_repeated_application_has_identical_traces(self):
        f, plan = self.prepare(129)
        self.assertTrue(all(enrich(f, plan, self.root).values()))
        traces = {p.name: p.read_bytes() for p in self.root.glob("regression-*")}
        self.assertEqual(set(traces), {"regression-matrix.json", "regression-apply.json",
                                      "regression-rollback.json"})
        self.assertTrue(all(enrich(f, plan, self.root).values()))
        self.assertEqual(traces, {p.name: p.read_bytes() for p in self.root.glob("regression-*")})

    def test_other_executor_is_ignored(self):
        self.assertEqual(enrich({"executor": "unit"}, {}, self.root), {})
        self.assertEqual(list(self.root.iterdir()), [])

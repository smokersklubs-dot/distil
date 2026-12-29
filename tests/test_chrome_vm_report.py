"""Private temporary unit inputs only. No VM, browser, network or model."""
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from distil_engine.core import canonical, digest
from integrations.chrome_vm import report
from scripts import vps_campaign as c


class SyntheticClient:
    def __init__(self, value):
        self.value = value
        self.calls = []

    def __call__(self, prompt, response_format):
        if self.value is None:
            raise TimeoutError
        raw = canonical(self.value)
        self.receipt = {"prompt_eval_count": 15, "eval_count": 7, "total_duration": 200}
        self.calls.append({"receipt": self.receipt, "schema_hash": digest(response_format),
                           "raw_hash": digest(raw), "prompt_hash": digest(prompt)})
        return raw


class CombinedReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.primary = Path(tmp.name) / "primary"
        self.secondary = Path(tmp.name) / "browser"
        self.primary.mkdir()
        self.secondary.mkdir()
        self.bot = "fiche-11-construire-un-bot-en-versions"
        self.ui = "ui-ux-design-system"
        self.skills = {sid: {"title": "unit"} for sid in
                       [self.bot, self.ui, "fiche-05-hard-test", *(f"unit-{n}" for n in range(25))]}
        self.fixtures = []
        for sid in self.skills:
            browser = sid in (self.ui, "fiche-05-hard-test")
            for n in (1, 2, 3):
                self.fixtures.append({
                    "skill_id": sid, "trial": n, "executor": "browser" if browser else "bot",
                    "task": "Synthetic input", "contract": "unit",
                    "input": {"case": "unit", "quantity": 97} if browser else {"approved": ["unit-action"]},
                    "expected": {"case": "unit"} if browser else
                                {"version": n, "tools": ["unit-action"], "deny": [], "deploy": False},
                })
        base = {"code": digest("unit-code"), "business_revision": 5, "target": 252}
        stub = patch.object(c, "prepare", return_value=(self.fixtures, self.skills, base))
        stub.start()
        self.addCleanup(stub.stop)
        weights = {role: {"sha256": digest(role), "binary_sha256": digest("unit-binary"),
                          "bytes": 12, "files": 1} for role in c.ROLES}
        first = dict(base, tools_image="sha256:" + digest("unit tools"), engine_image="sha256:" + digest("engine"))
        self.first = c.manifest(self.primary, first, weights)
        second = dict(first, tools_image="sha256:" + digest("VM tools"), browser_vm="tcg-v1-chromium-180s",
                      primary_run=digest(self.first))
        self.second = c.manifest(self.secondary, second, weights)

    def combine(self):
        return report.combine(self.primary, self.secondary)

    def put(self, sid, n, seconds, value, primary=None):
        f = next(f for f in self.fixtures if f["skill_id"] == sid and f["trial"] == n)
        if primary is None:
            primary = sid == self.bot
        root, run = (self.primary, self.first) if primary else (self.secondary, self.second)
        with patch("scripts.vps_campaign.time.monotonic_ns", side_effect=[1000, 1000 + seconds * 10**9]):
            c.record(root, run, "qwen", f, self.skills, SyntheticClient(value))
        return root / "qwen" / c.slot(f)

    def test_empty_manifests_are_partial_and_cli_is_read_only(self):
        output = StringIO()
        with patch("sys.argv", ["report", str(self.primary), str(self.secondary)]), redirect_stdout(output):
            self.assertEqual(report.main(), 1)
        result = json.loads(output.getvalue())
        self.assertFalse(result["all_automated_checks_passed"])
        self.assertEqual(result["fully_qualified"], 0)
        self.assertEqual(sum(m["missing"] for m in result["models"].values()), 252)
        self.assertIsNone(result["models"]["qwen"]["median_trial_seconds"])
        for root in (self.primary, self.secondary):
            self.assertEqual([p.name for p in root.iterdir()], ["run.json"])

    def test_combines_all_trials_including_error_and_does_not_average_medians(self):
        for n in (1, 2, 3):
            self.put(self.bot, n, n, {"version": n, "tools": ["unit-action"], "deny": [], "deploy": False})
        # Deliberately wrong browser answer. The rejection occurs before browser startup.
        self.put(self.ui, 1, 101, {"case": "wrong"})
        self.put(self.ui, 2, 201, None)
        with patch.object(c, "verify_record", wraps=c.verify_record) as verify:
            result = self.combine()
            self.assertEqual(verify.call_count, 5)
        model = result["models"]["qwen"]
        self.assertEqual(model["verified_records"], 5)
        self.assertEqual(model["completed"], 4)
        self.assertEqual(model["passed"], 3)
        self.assertEqual(model["missing"], 79)
        self.assertIn(self.ui + "-3", model["missing_slots"])
        self.assertEqual(model["skills_3_of_3"], 1)
        self.assertEqual(model["median_trial_seconds"], 3.0)
        self.assertEqual(model["elapsed_trial_seconds"], 308.0)
        self.assertEqual((model["prompt_tokens"], model["generated_tokens"]), (60, 28))
        self.assertEqual(model["failed"][0]["fields"], ["case"])
        self.assertEqual(model["failed"][0]["failed_checks"], ["reference_match"])
        self.assertEqual(model["failed"][1]["error"], "inference_error")
        self.assertFalse(result["all_automated_checks_passed"])
        self.assertEqual(result["models"]["venus"]["verified_records"], 0)

    def test_cannot_substitute_a_better_secondary_answer(self):
        self.put(self.bot, 1, 1, None)
        self.put(self.bot, 1, 1, {"version": 1, "tools": ["unit-action"], "deny": [], "deploy": False},
                 primary=False)
        with self.assertRaises(ValueError):
            self.combine()

    def test_misplaced_browser_receipt_is_not_accepted_even_if_unique(self):
        self.put(self.ui, 2, 2, None, primary=True)
        with self.assertRaises(ValueError):
            self.combine()

    def test_moved_receipt_cannot_be_relabelled(self):
        folder = self.put(self.ui, 3, 5, {"case": "wrong"})
        (self.secondary / "muse").mkdir()
        shutil.move(folder, self.secondary / "muse" / folder.name)
        with self.assertRaises(ValueError):
            self.combine()

    def test_reopens_evidence_instead_of_trusting_saved_counts(self):
        folder = self.put(self.ui, 3, 5, {"case": "wrong"})
        c.atomic(self.secondary / "comparison.json", {"all_automated_checks_passed": True})
        self.assertFalse(self.combine()["all_automated_checks_passed"])
        c.atomic(folder / "answers.json", ["another answer"])
        with self.assertRaises(ValueError):
            self.combine()

    def test_wrong_parent_vm_code_or_image_is_rejected(self):
        for key, value in [("primary_run", digest("unrelated")),
                           ("browser_vm", "different"), ("code", digest("new")),
                           ("engine_image", "sha256:" + digest("another")),
                           ("tools_image", self.first["policy"]["tools_image"]),
                           ("tools_image", "latest"), ("extra", True)]:
            with self.subTest(key=key):
                c.atomic(self.secondary / "run.json", dict(self.second, policy={**self.second["policy"], key: value}))
                with self.assertRaises(ValueError):
                    self.combine()

    def test_model_and_run_identity_must_match_contract(self):
        weights = self.second["models"]
        other = dict(weights, qwen=dict(weights["qwen"], sha256=digest("new weight")))
        for update in ({"models": other}, {"id": self.first["id"]}):
            c.atomic(self.secondary / "run.json", {**self.second, **update})
            with self.assertRaises(ValueError):
                self.combine()

    def test_changes_to_primary_code_cannot_be_approved_by_matching_parent_hash(self):
        first = dict(self.first, policy=dict(self.first["policy"], code=digest("different")))
        second = dict(self.second, policy=dict(self.second["policy"], code=digest("different"),
                                               primary_run=digest(first)))
        c.atomic(self.primary / "run.json", first)
        c.atomic(self.secondary / "run.json", second)
        with self.assertRaises(ValueError):
            self.combine()

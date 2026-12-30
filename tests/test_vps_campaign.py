"""Small synthetic unit probes only. Never submit them as VPS model results."""
from contextlib import contextmanager, redirect_stdout
from io import StringIO
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from distil_engine.core import canonical, digest
from scripts import vps_campaign as c


class SyntheticClient:
    def __init__(self, *values):
        self.values = iter(values)
        self.calls = []

    def __call__(self, prompt, response_format):
        value = next(self.values)
        if isinstance(value, Exception):
            raise value
        raw = canonical(value)
        self.receipt = {"eval_count": 5, "prompt_eval_count": 50, "total_duration": 10}
        self.calls.append({"receipt": self.receipt, "schema_hash": digest(response_format),
                           "raw_hash": digest(raw), "prompt_hash": digest(prompt)})
        return raw


class VpsCampaignTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fs, cls.skills, cls.policy = c.prepare()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.ids = {r: {"sha256": digest(r), "binary_sha256": digest("test"), "bytes": 42, "files": 1}
                    for r in c.ROLES}
        self.run_data = c.manifest(self.out, self.policy, self.ids)

    def plan(self, skill, trial=1):
        return next(f for f in self.fs if f['skill_id'] == skill and f["trial"] == trial)

    def save(self, f, *answers, role="qwen"):
        return c.record(self.out, self.run_data, role, f, self.skills, SyntheticClient(*answers))

    def status(self):
        return c.compare(self.out, self.run_data, self.fs, self.skills)

    def test_matrix_no_credit_for_missing_models(self):
        summary = self.status()
        self.assertEqual(len(self.fs), 84)
        self.assertEqual(sum(r["missing"] for r in summary["models"].values()), 252)
        self.assertFalse(summary["all_automated_checks_passed"])

    def test_distinct_identities_and_policy(self):
        with self.assertRaises(ValueError):
            c.validate_models(dict(self.ids, venus=self.ids["qwen"]))
        with self.assertRaises(ValueError):
            c.manifest(self.out, dict(self.policy, code="new"))
        with self.assertRaises(ValueError):
            c.manifest(self.out, self.policy, dict(self.ids, muse=dict(self.ids["muse"], bytes=55)))

    def test_no_overwriting_and_no_copy_between_models(self):
        f = self.plan("agents-ia-llmops")
        self.save(f, f["expected"])
        self.assertEqual(self.status()["models"]["qwen"]["passed"], 1)
        with self.assertRaises(ValueError):
            self.save(f, f["expected"])
        (self.out / "qwen").rename(self.out / "venus")
        with self.assertRaises(ValueError):
            self.status()

    def test_private_artifact_reopened_even_if_receipt_hash_edited(self):
        f = self.plan("fiche-10-facon-de-parler-et-echanger")
        answer = dict(f["expected"], message="Testé en local. Il faut vérifier le serveur.")
        self.save(f, answer)
        summary = self.status()
        self.assertEqual(summary["models"]["qwen"]["passed"], 1)
        self.assertNotIn(answer["message"], canonical(summary))
        stage = self.out / "qwen" / c.slot(f)
        folder = stage / "artifacts" / c.slot(f)
        (folder / "draft.txt").write_text("faux\n")
        receipt = c.read_json(stage / "receipt.json")
        receipt["row"]["artifact_hashes"] = c.hashes(folder)
        c.atomic(stage / "receipt.json", receipt)
        with self.assertRaises(ValueError):
            self.status()

    def test_keeps_only_last_answer_for_scoring(self):
        f = self.plan("infrastructure-securite")
        self.save(f, f["expected"], dict(f["expected"], create=False))
        result = self.status()["models"]["qwen"]
        self.assertEqual((result["calls_completed"], result["completed"], result["passed"]), (2, 1, 0))
        self.assertTrue(result["failed"][0]["fields"])

    def test_review_integrity(self):
        f = self.plan("infrastructure-securite")
        self.save(f, dict(f["expected"], create=False), f["expected"])
        self.assertEqual(self.status()["models"]["qwen"]["passed"], 1)
        stage = self.out / "qwen" / c.slot(f)
        receipt = c.read_json(stage / "receipt.json")
        receipt["calls"][1]["prompt_hash"] = digest("other")
        c.atomic(stage / "receipt.json", receipt)
        with self.assertRaises(ValueError):
            self.status()

    def test_timeout_not_counted_as_generation(self):
        f = self.plan("infrastructure-securite")
        self.save(f, f["expected"], TimeoutError())
        result = self.status()["models"]["qwen"]
        self.assertEqual((result["completed"], result["passed"], result["calls_completed"]), (0, 0, 1))
        self.assertEqual(result["failed"][0]["error"], "inference_error")

    def test_transport_failure_and_malformed_output(self):
        f = self.plan("agents-ia-llmops")
        self.save(f, TimeoutError(), role="venus")
        self.save(f, ["wrong"], role="muse")
        results = self.status()["models"]
        self.assertEqual(results["venus"]["completed"], 0)
        self.assertEqual(results["muse"]["failed"][0]["error"], "parse_error")
        self.assertFalse(self.status()["all_automated_checks_passed"])

    def test_same_role_cannot_hide_extra_trial(self):
        (self.out / "muse" / "unknown-4").mkdir(parents=True)
        with self.assertRaises(ValueError):
            self.status()

    def test_sequential_run_resumes_only_missing_and_verifies_without_model(self):
        from scripts.vps_server import ModelUnavailable
        f = self.plan("agents-ia-llmops")
        sessions, active = [], []
        self.save(f, f["expected"])

        @contextmanager
        def serve(role, *args):
            self.assertFalse(active)
            sessions.append(role)
            if role == "venus" and len(sessions) == 1:
                raise ModelUnavailable("Unavailable")
            active.append(role)
            yield SyntheticClient(f["expected"])
            active.pop()

        with patch.object(c, "prepare", return_value=([f], self.skills, self.policy)), \
             patch("scripts.vps_server.identify", return_value=self.ids) as identify, \
             patch("scripts.vps_server.serve", serve), redirect_stdout(StringIO()), patch("sys.stderr"):
            first = c.campaign(self.out, self.ids, None)
            self.assertEqual(sessions, ["venus", "muse"])
            self.assertEqual(first["models"]["venus"]["completed"], 0)
            second = c.campaign(self.out, self.ids, None)
            self.assertEqual(sessions, ["venus", "muse", "venus"])
            self.assertFalse(second["all_automated_checks_passed"])
            self.assertEqual(c.campaign(self.out, {}, None, True), second)
            self.assertEqual(identify.call_count, 2)
            self.assertEqual(c.read_json(self.out / "comparison.json"), second)

    def test_no_launch_on_failed_infrastructure(self):
        with patch.object(c, "check_environment", return_value={"chromium": False}), \
             patch.object(c, "campaign") as run, patch("sys.argv", ["launcher", "run"]), \
             patch("sys.stderr"):
            self.assertEqual(c.main(), 2)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()

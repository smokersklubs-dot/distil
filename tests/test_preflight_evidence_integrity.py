"""Synthetic verification tests. No model calls, no campaign output files."""
import unittest

from distil_engine.benchmark import run_benchmark
from distil_engine.core import digest
from scripts.verify_preflight import MODEL_DIGESTS, verify_report


class PreflightIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.skill = {
            "id": "unit-verify", "title": "Synthetic", "description": "Synthetic case",
            "source": "unit", "scope": "private", "qualification": "external",
            "steps": ["Observe"], "checks": ["Review"],
        }
        self.cases = [{
            "prompt": "Unit case. Choisis KEEP ou REJECT.",
            "reference": "KEEP",
            "checks": [{"kind": "equals", "value": "KEEP"},
                       {"kind": "absent", "value": "REJECT"}],
        }]
        self.commit = "d" * 40
        self.protocol = "full-procedure-qwen14-v7"
        self.model = "qwen3:14b"
        self.identity = {"name": self.model, "digest": MODEL_DIGESTS[self.model]}
        self.report = run_benchmark(
            {**self.skill, "hash": digest(self.skill)}, self.cases, lambda _: "KEEP",
            self.model, mode="local-model",
        )
        self.report.update(git_sha=self.commit, protocol=self.protocol, model_identity=self.identity)

    def verify(self):
        # Recompute the outer hash in every negative test to exercise the inner checks.
        attempt = {"report": self.report, "version": 1, "iteration": 0,
                   "benchmark_id": digest({"key": self.skill["id"], "version": 1, "report": self.report})}
        data = {"skill_id": self.skill["id"], "qualification": "preflight-only", "model": self.identity,
                "protocol": self.protocol, "attempts": [attempt], "status": "preflight-pass"}
        return verify_report(data, self.skill, self.cases, self.commit, self.model, self.protocol)

    def test_matched_reference(self):
        self.assertTrue(self.verify()["pass"])

    def test_wrong_choice_hash_with_all_true_scores(self):
        self.report["results"][1]["output_hash"] = digest("REJECT")
        with self.assertRaisesRegex(ValueError, "disagrees"):
            self.verify()

    def test_unknown_choice_hash_in_baseline(self):
        self.report["results"][0]["output_hash"] = digest("THIRD_OPTION")
        with self.assertRaisesRegex(ValueError, "unknown choice"):
            self.verify()

    def test_wrong_partial_scores_in_baseline(self):
        row = self.report["results"][0]
        row.update(output_hash=digest("REJECT"), checks=[False, True], match=False)
        self.report["baseline_rate"] = 2/3
        with self.assertRaisesRegex(ValueError, "disagrees"):
            self.verify()

    def test_duplicate_valid_references(self):
        self.cases[0]["checks"] = [{"kind": "absent", "value": "IMPOSSIBLE"}]
        self.report["case_hash"] = digest(self.cases)
        with self.assertRaisesRegex(ValueError, "exactly one"):
            self.verify()

    def test_wrong_weights_with_matching_identity_fields(self):
        self.identity["digest"] = "0"*64
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            self.verify()

    def test_wrong_protocol_model(self):
        self.identity.update(name="qwen3:8b", digest=MODEL_DIGESTS["qwen3:8b"])
        self.model = self.report["model"] = "qwen3:8b"
        with self.assertRaisesRegex(ValueError, "unexpected model"):
            self.verify()

    def test_bool_trial_cannot_impersonate_int(self):
        self.report["results"][0]["trial"] = False
        with self.assertRaisesRegex(ValueError, "row keys"):
            self.verify()

    def test_error_in_baseline_still_blocks_perfect_skill(self):
        row = self.report["results"][0]
        del row["output_hash"]
        row.update(error="model_or_output_error", checks=[], match=False)
        self.report["baseline_rate"] = 2/3
        self.assertFalse(self.verify()["pass"])

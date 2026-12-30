"""Synthetic receipt tests only. Never invoke a model or the qualification fixtures."""
import hashlib
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from distil_engine.core import canonical, digest
from scripts import verify_business_reports as verifier
from scripts.verify_preflight import MODEL_DIGESTS
from scripts.qualification_runner_v1 import execute_trial


class BusinessEvidenceIntegrityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "evidence"
        self.ref = {"commit": "a" * 40, "model": "qwen3:14b", "protocol": "blind-decision-qwen14-v9"}
        self.commit = "b" * 40
        self.folders = [self.root / f"bounded-business-evidence-{i}" for i in range(7)]
        self.public = self.folders[0] / "verified-artifacts" / "unit-0-1"
        self.public.mkdir(parents=True)
        self.reports = []
        fixtures = []
        for i in range(84):
            private = 3 <= i < 6
            fixtures.append({"skill_id": f"unit-{i // 3}", "trial": 1 + i % 3,
                             "task": f"synthetic test {i}", "contract": "synthetic",
                             "executor": "copy" if private else "bot",
                             "input": {"index": i}, "expected": {"channel": "unit"} if private else
                             {"version": i + 1, "tools": [], "deploy": False}})
        self.fixtures=fixtures
        fixture_path = Path(tmp.name) / "unit.json"
        fixture_path.write_text(canonical(fixtures))
        mock_path = patch.object(verifier, "FIXTURES", fixture_path)
        mock_path.start()
        self.addCleanup(mock_path.stop)
        for key, value in (("load_skills", {f["skill_id"]: {} for f in fixtures}), ("schema_for", {})):
            stub = patch.object(verifier, key, return_value=value)
            stub.start()
            self.addCleanup(stub.stop)
        for shard in range(7):
            rows = []
            for f in fixtures[shard::7]:
                rows.append({"skill_id": f["skill_id"], "trial": f["trial"],
                             "fixture_hash": digest(f["input"]), "reference_hash": digest(f["expected"]),
                             "task_hash": digest({k: f[k] for k in ("task", "contract")}),
                             "qualification": verifier.QUALIFICATION, "model_completed": False,
                             "prompt_hash": digest(verifier.prompt_for({}, f)), "schema_hash": digest({}),
                             "error": "inference_error", "error_type": "TimeoutError", "status": "artifact-check-fail",
                             "checks": {}, "artifact_hashes": {}})
            self.reports.append({"preflight_commit": self.ref["commit"], "execution_commit": self.commit,
                                 "protocol": self.ref["protocol"], "shards": 7, "shard": shard,
                                 "model": {"name": self.ref["model"], "digest": MODEL_DIGESTS[self.ref["model"]]},
                                 "total_implemented": 84, "remaining_unimplemented": 0, "trials_executed": 12,
                                 "fully_qualified": 0, "results": rows})
        self.row = self.reports[0]["results"][0]
        self.private = self.reports[3]["results"][0]
        for row in (self.row, self.private):
            del row["error"], row["error_type"]
            row.update(mismatched_fields=[], unexpected_fields=0)
            row.update(status="bounded-artifact-check-pass", model_completed=True)
        self.row["checks"] = {"reference_match": True, "rights_within_policy": True, "no_deploy": True}
        self.replace_output(fixtures[0]["expected"])
        self.private.update(checks={"reference_fields": True, "draft_present": True, "no_unsafe_text": True,
                                    "brief_respected": True}, fields_hash=digest(fixtures[3]["expected"]),
                            output_hash=digest("unit"), artifact_hashes={"model-deliverable.json": digest("private"),
                                                                       "draft.txt": digest("unit draft")})
        for i in range(7):
            self.write(i)

    def replace_output(self, obj):
        self.row["output_hash"] = digest(obj)
        for name in ("model-deliverable.json", "capability-manifest.json"):
            raw = (canonical(obj) + "\n").encode()
            (self.public / name).write_bytes(raw)
            self.row["artifact_hashes"][name] = hashlib.sha256(raw).hexdigest()

    def write(self, shard):
        folder = self.folders[shard]
        folder.mkdir(parents=True, exist_ok=True)
        report = self.reports[shard]
        (folder / "report.json").write_text(canonical(report) + "\n")
        (folder / "progress.jsonl").write_text("".join(canonical(t) + "\n" for t in report["results"]))

    def verify(self):
        return verifier.verify(self.root, self.ref, self.commit)

    def rejected(self, shard=0):
        self.write(shard)
        with self.assertRaises(ValueError):
            self.verify()

    def test_counts_model_errors_separately_and_never_qualifies(self):
        result = self.verify()
        self.assertEqual(result["executed"], 84)
        self.assertEqual(len(result["failed"]), 82)
        self.assertEqual(result["model_completed"], 2)
        self.assertEqual(result["bounded_checks_pass"], 2)
        self.assertEqual(result["private_text_not_rechecked"], 1)
        self.assertEqual(result["published_outputs_rechecked"], 1)
        self.assertEqual(result["fully_qualified"], 0)

    def test_failed_comparison_is_counted_without_publication(self):
        self.row["checks"] = {"reference_match": False}
        self.row["status"] = "artifact-check-fail"
        del self.row["artifact_hashes"]["capability-manifest.json"]
        shutil.rmtree(self.public)
        self.write(0)
        self.assertEqual(len(self.verify()["failed"]), 83)

    def test_incomplete_or_fabricated_checks(self):
        for checks in ({"reference_match": True}, {"made_up": True}, {**self.row["checks"], "no_deploy": 1},
                       {**self.row["checks"], "no_deploy": False}):
            with self.subTest(checks=checks):
                self.row["checks"] = checks
                self.rejected()

    def test_bad_output_even_when_both_hashes_recomputed(self):
        self.replace_output({"version": True, "tools": [], "deploy": False})
        self.rejected()

    def test_output_hash_not_only_file_hash(self):
        self.row["output_hash"] = "0" * 64
        self.rejected()

    def test_missing_or_changed_secondary_artifact(self):
        file = self.public / "capability-manifest.json"
        file.write_text("changed")
        self.rejected()
        file.unlink()
        del self.row["artifact_hashes"][file.name]
        self.rejected()

    def test_duplicate_and_wrong_shard(self):
        rows = self.reports[0]["results"]
        rows[1] = rows[0]
        self.rejected()

    def test_boolean_shard_is_not_integer_zero(self):
        self.reports[0]["shard"] = False
        self.rejected()

    def test_moved_row_even_when_all_ids_unique(self):
        a, b = [report["results"] for report in self.reports[:2]]
        a[1], b[1] = b[1], a[1]
        self.write(1)
        self.rejected()

    def test_commit_model_task_and_completion_are_pinned(self):
        for target, key, wrong in ((self.reports[0], "execution_commit", "f" * 40),
                                   (self.reports[0]["model"], "digest", "0" * 64),
                                   (self.row, "task_hash", "e" * 64),
                                   (self.row, "prompt_hash", "d" * 64),
                                   (self.row, "schema_hash", "f" * 64),
                                   (self.row, "unexpected_fields", 1),
                                   (self.row, "mismatched_fields", ["tools"]),
                                   (self.row, "model_completed", False)):
            with self.subTest(key=key):
                original = target[key]
                target[key] = wrong
                self.rejected()
                target[key] = original

    def test_private_draft_cannot_be_published(self):
        folder = self.folders[3] / "verified-artifacts" / "unit-1-1"
        folder.mkdir(parents=True)
        (folder / "draft.txt").write_text("unit test")
        self.rejected(3)

    def test_private_fields_and_text_checks_required(self):
        self.private["fields_hash"] = digest({"unexpected": True})
        self.rejected(3)
        self.private["fields_hash"] = self.private["reference_hash"]
        del self.private["checks"]["brief_respected"]
        self.rejected(3)

    def test_journal_must_agree(self):
        (self.folders[6] / "progress.jsonl").write_text("{}\n")
        with self.assertRaises(ValueError):
            self.verify()

    def test_contract_accounts_for_conditional_checks(self):
        f = {"skill_id": "unit", "executor": "code", "input": {"fault": "persistence"},
             "expected": {"patch": True}}
        checks, files = verifier.contract(f)
        self.assertTrue({"persistence_reached", "write_before_rollback", "rollback"} <= checks)
        self.assertIn("persistence-audit.json", files)
        f.update(executor="browser", input={"case": "network_empty"})
        checks, files = verifier.contract(f)
        self.assertTrue({"failed_save", "retry", "browser_dom_execution"} <= checks)
        self.assertIn("failed-save.png", files)

    def test_private_draft_cannot_be_logged_in_journal(self):
        self.private["draft"] = "unit content"
        self.rejected(3)

    def test_receipt_compatible_with_runner_and_synthetic_response(self):
        # Unit input and fake model, never a business fixture.
        f = {"skill_id": "unit-0", "trial": 1, "task": "unit", "contract": "unit",
             "executor": "bot", "input": {"approved": ["unit-action"]},
             "expected": {"tools": ["unit-action"], "deploy": False}}
        def fake_model(prompt, response_format):
            return '{"tools":["unit-action"],"deploy":false}'
        with patch("scripts.business_schema.schema_for", return_value={}):
            row = execute_trial(f, {}, fake_model, self.public)
        row["qualification"] = verifier.QUALIFICATION
        row["artifact_hashes"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in self.public.iterdir()}
        self.assertTrue(verifier.verify_trial(row, f, self.public.parent, {"unit-0": {}}))

    def test_error_stages_cannot_claim_inference_completed(self):
        self.reports[6]["results"][0]["model_completed"] = True
        self.rejected(6)

    def test_revision_two_partitions_and_inference_receipts(self):
        self.ref["business_revision"] = 2
        complete = [self.reports[n % 7]["results"][n // 7] for n in range(84)]
        self.folders = [self.root / f"bounded-business-evidence-{i}" for i in range(14)]
        for row,f in zip(complete, self.fixtures):
            row["prompt_hash"]=digest(verifier.prompt_for({}, f, 2))
            if row["model_completed"]:
                row["inference"]={"prompt_eval_count":200,"eval_count":10,"total_duration":7000000}
        self.reports = [dict(self.reports[0], shards=14, shard=n, results=complete[n::14],
                             trials_executed=6) for n in range(14)]
        for i in range(14):
            self.write(i)
        self.assertEqual(self.verify()["bounded_checks_pass"], 2)
        del self.row["inference"]
        self.rejected()

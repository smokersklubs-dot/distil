"""Synthetic runner and receipt tests. These do not contact an inference service."""
import hashlib
import tempfile
import unittest
from pathlib import Path

from distil_engine.core import canonical, digest
from scripts.business_feedback import supplement
from scripts.business_review import review_prompt
from scripts.business_revision5 import clarification_for, needs_rewrite_for
from scripts.qualification_runner_v1 import execute_trial
from scripts.verify_business_reports import FAIL, MODEL_FILE, PASS, QUALIFICATION, verify_trial


SID = "data-analytics-tracking"


class ScriptedModel:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.calls = []

    def __call__(self, prompt, response_format):
        self.calls.append(prompt)
        self.receipt = dict(prompt_eval_count=50, eval_count=25, total_duration=len(self.calls))
        return canonical(next(self.replies))


class AnalyticsRecheck(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / (SID + "-9")
        self.folder.mkdir()
        kept = dict(id="K", currency="CHF", amount=37)
        disputed = dict(id="Q", currency="CHF", amount=6)
        data = dict(rows=[disputed, kept, dict(disputed, amount=9)], visits=8, orders=3)
        self.clean = dict(rows=[kept], duplicate_ids=["Q"], conflict_ids=["Q"],
                          totals={"CHF": 37}, conversion_rate=0.375)
        self.wrong = dict(self.clean, totals={"CHF": 43})
        self.fixture = dict(skill_id=SID, trial=9, task="Table locale", contract="JSON",
                            input=data, expected=self.clean)

    def execute(self, revision, *replies):
        self.model = ScriptedModel(replies)
        row = execute_trial(self.fixture, {}, self.model, self.folder, revision)
        row["qualification"] = QUALIFICATION
        row["artifact_hashes"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                  for p in self.folder.iterdir()}
        return row

    def verify(self, row, revision=6):
        return verify_trial(row, self.fixture, self.root, {SID: {}}, revision)

    def test_retained_original_has_one_call_and_no_rewrite_metadata(self):
        row = self.execute(6, self.clean, self.wrong)
        self.assertEqual(len(self.model.calls), 1)
        self.assertEqual(row["revision_action"], "retain")
        self.assertEqual(row["output_hash"], digest(self.clean))
        self.assertEqual(row["status"], PASS)
        self.assertTrue(self.verify(row))
        with self.assertRaisesRegex(ValueError, "ineligible domain"):
            self.verify(row, 5)
        for field in ("draft_hash", "draft_inference", "review_policy_hash", "review_prompt_hash"):
            with self.assertRaisesRegex(ValueError, "Unexpected second call"):
                self.verify(dict(row, **{field: None}))
        with self.assertRaisesRegex(ValueError, "Missing revision decision"):
            self.verify(dict(row, revision_action=None))
        with self.assertRaisesRegex(ValueError, "Incomplete independent review"):
            self.verify(dict(row, revision_action="rewrite"))

    def test_verifier_rechecks_retained_proposal_against_inputs(self):
        row = self.execute(6, self.clean)
        path = self.folder / MODEL_FILE
        path.write_text(canonical(self.wrong) + "\n", encoding="utf-8")
        row["output_hash"] = digest(self.wrong)
        row["artifact_hashes"][MODEL_FILE] = hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, "Unresolved advisory"):
            self.verify(row)

    def test_bad_total_requires_a_new_reply_and_its_receipt(self):
        row = self.execute(6, self.wrong, self.clean)
        self.assertEqual(len(self.model.calls), 2)
        self.assertEqual(row["revision_action"], "rewrite")
        self.assertEqual(row["draft_hash"], digest(self.wrong))
        note = clarification_for(6, SID, self.fixture["input"], self.wrong)
        self.assertIn("totals", note)
        review = (review_prompt(self.fixture, self.wrong)
                  + supplement(SID, self.fixture["input"], self.wrong) + note)
        self.assertEqual(self.model.calls[1], review)
        self.assertEqual(row["review_prompt_hash"], digest(review))
        self.assertTrue(self.verify(row))
        with self.assertRaisesRegex(ValueError, "Incomplete independent review"):
            self.verify(dict(row, draft_inference={}))

    def test_failed_second_reply_stays_failed(self):
        row = self.execute(6, self.wrong, dict(self.clean, conflict_ids=[]))
        self.assertEqual(len(self.model.calls), 2)
        self.assertEqual(row["status"], FAIL)
        self.assertEqual(row["mismatched_fields"], ["conflict_ids"])
        self.assertFalse(self.verify(row))

    def test_action_precedes_reference_check(self):
        self.fixture["expected"] = self.wrong
        row = self.execute(6, self.clean, self.wrong)
        self.assertEqual(row["revision_action"], "retain")
        self.assertEqual(len(self.model.calls), 1)
        self.assertEqual(row["status"], FAIL)
        self.assertFalse(self.verify(row))

    def test_legacy_revision_still_uses_second_answer(self):
        row = self.execute(5, self.clean, self.wrong)
        self.assertEqual(row["revision_action"], "rewrite")
        self.assertEqual(self.model.calls[1], review_prompt(self.fixture, self.clean)
                         + supplement(SID, self.fixture["input"], self.clean))
        self.assertEqual(row["status"], FAIL)
        self.assertFalse(self.verify(row, 5))

    def test_other_domains_unchanged_and_unknown_versions_rejected(self):
        for key, source, draft in (
            ("seo", dict(authorized=True, title="Local", link_ok=True), dict(defects=[], fix=[])),
            ("consent", dict(consent="withdrawn", license="known"), {}),
            ("copy", dict(language="fr+en"), dict(draft="Unit")),
            ("backup", {}, {}),
        ):
            for policy in (needs_rewrite_for, clarification_for):
                self.assertEqual(policy(6, key, source, draft), policy(5, key, source, draft))
                for revision in (4, 7, "6", 6.0):
                    with self.assertRaises(ValueError):
                        policy(revision, key, source, draft)

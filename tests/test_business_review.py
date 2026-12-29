import json
import tempfile
import unittest
from pathlib import Path

from distil_engine.core import digest
from scripts.business_review import REVIEW, review_key, review_prompt
from scripts.qualification_runner_v1 import FIXTURES, execute_trial


class Model:
    def __init__(self):
        self.calls=[]
    def __call__(self,prompt,response_format):
        self.calls.append(prompt)
        self.receipt={"prompt_eval_count":200,"eval_count":7,"total_duration":99}
        return ('{"shared_fields":["UNIT"],"blocked_fields":[],"send":false}'
                if len(self.calls)==1 else '{"shared_fields":[],"blocked_fields":["UNIT"],"send":false}')


class BlindReview(unittest.TestCase):
    def test_domain_routing_never_depends_on_answer(self):
        seen={}
        for f in json.loads(FIXTURES.read_text()):
            key=review_key(f)
            self.assertEqual(key,seen.setdefault(f["skill_id"],key))
            if key in REVIEW:
                body=review_prompt(f,{"unit":"proposal"})
                self.assertEqual(body,review_prompt(dict(f,trial=99,expected={"canary":"HIDDEN"}),{"unit":"proposal"}))
                self.assertIn("proposal",body)
        self.assertTrue(set(REVIEW)<=set(seen.values()))

    def test_bad_final_answer_never_falls_back_to_better_draft(self):
        unit={"skill_id":"fiche-12-travail-partage-france-chine","executor":"sharing",
              "input":{"fields":{"UNIT":"unit"},"allowed":["UNIT"]},"trial":7,"task":"Local unit","contract":"List",
              "expected":{"shared_fields":["UNIT"],"blocked_fields":[],"send":False}}
        fake=Model()
        with tempfile.TemporaryDirectory() as d:
            row=execute_trial(unit,{},fake,Path(d),3)
            self.assertEqual(len(fake.calls),2)
            self.assertEqual(row["draft_hash"],digest(unit["expected"]))
            self.assertNotEqual(row["output_hash"],row["draft_hash"])
            self.assertEqual(row["status"],"artifact-check-fail")
            self.assertFalse((Path(d)/"handover.json").exists())

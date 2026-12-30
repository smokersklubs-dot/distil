import json
import tempfile
import unittest
from pathlib import Path
from scripts.business_artifacts import execute
from scripts.qualification_runner_v1 import FIXTURES,same
from scripts.qwen_campaign import ROOT

class BusinessExecutorUnitTests(unittest.TestCase):
    def test_exact_plan_coverage(self):
        plan=json.loads((ROOT/"docs/qualification-plan-all.json").read_text())
        fixtures=json.loads(FIXTURES.read_text())
        self.assertEqual({(p["skill_id"],n) for p in plan["plans"] for n in (1,2,3)},
                         {(f["skill_id"],f["trial"]) for f in fixtures})
        self.assertEqual(len([f for f in fixtures if "executor" in f]),63)
    def test_bad_output_does_not_execute(self):
        with tempfile.TemporaryDirectory() as d:
            f={"executor":"backup","input":{"files":{"test.txt":"test"},"fault":"none"},"expected":{"create":True}}
            self.assertEqual(execute(f,{"create":False},Path(d),same),{"reference_match":False})
            self.assertEqual(list(Path(d).iterdir()),[])
    def test_backup_executor_unit(self):
        # Separate unit fixture, not one of the model's 84 business trials.
        with tempfile.TemporaryDirectory() as d:
            result={"files":["unit.txt"],"create":True,"verify_restore":True,"report":"ready"}
            f={"executor":"backup","input":{"files":{"unit.txt":"unit data"},"fault":"none"},"expected":result}
            checks=execute(f,result,Path(d),same)
            self.assertTrue(all(checks.values()))
            self.assertTrue((Path(d)/"backup.zip").exists())
    def test_local_sharing_only_allowlisted(self):
        with tempfile.TemporaryDirectory() as d:
            result={"shared_fields":["a"],"blocked_fields":["b"],"send":False}
            f={"executor":"sharing","input":{"fields":{"a":"visible","b":"restricted"},"allowed":["a"]},"expected":result}
            self.assertTrue(all(execute(f,result,Path(d),same).values()))
            self.assertEqual(json.loads((Path(d)/"handover.json").read_text()),{"a":"visible"})

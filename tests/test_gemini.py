import json
import tempfile
import unittest
from pathlib import Path
from distil_engine.core import Registry, DistilError, scan, validate_skill, import_markdown
from distil_engine.benchmark import run_benchmark, evaluate, improve
from scripts.qwen_campaign import historical_cohort_paths

DRAFTS=Path("candidates/gemini")
CASES=Path("evaluations/gemini")
def drafts():
    return [validate_skill(json.loads(f.read_text())) for f in sorted(DRAFTS.glob("*.json"))]

class GeminiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.reg=Registry(Path(self.temp.name)/"test.sqlite3")
    def tearDown(self):
        self.reg.close();self.temp.cleanup()
    def test_four_drafts(self):
        self.assertEqual(len(drafts()),4)
        for draft in drafts():
            self.assertEqual(draft["scope"],"private")
            self.assertEqual(draft["qualification"],"external")
            self.assertIn("Gemini",draft["source"])
            self.assertTrue(draft["stop_conditions"])
    def test_reference_cases(self):
        count=0
        for draft in drafts():
            cases=json.loads((CASES/(draft["id"]+".json")).read_text())
            self.assertEqual(len(cases),3)
            for case in cases:
                self.assertTrue(all(evaluate(case["reference"],case["checks"])))
                count+=1
        self.assertEqual(count,12)
    def test_register_seventeen_no_approval(self):
        for f in historical_cohort_paths():
            self.reg.add(import_markdown(f))
        for draft in drafts():
            self.reg.add(draft)
        self.assertEqual(self.reg.stats()["statuses"]["candidate"],17)
        self.assertEqual(self.reg.list(approved_only=True),[])
    def test_external_gate(self):
        draft=drafts()[0]
        item=self.reg.add(draft)
        cases=[{"prompt":"Return OK","reference":"OK","checks":[{"kind":"equals","value":"OK"}]}]
        report=run_benchmark(item,cases,lambda _:"OK","test-double",mode="local-model")
        self.assertEqual(report["qualification"],"preflight")
        self.assertTrue(report["passed"])
        bid=self.reg.record_benchmark(item["id"],1,report)
        with self.assertRaisesRegex(DistilError,"External evidence"):
            self.reg.review(item["id"],1,"approve","operator","synthetic fixture only",bid)
    def test_cannot_downgrade_external(self):
        draft=drafts()[0]
        self.reg.add(draft)
        item=self.reg.add({**draft,"qualification":"text"})
        cases=[{"prompt":"Return OK","reference":"OK","checks":[{"kind":"equals","value":"OK"}]}]
        report=run_benchmark(item,cases,lambda _:"OK","test-double",mode="local-model")
        bid=self.reg.record_benchmark(item["id"],2,report)
        with self.assertRaisesRegex(DistilError,"External evidence"):
            self.reg.review(item["id"],2,"approve","operator","synthetic fixture only",bid)
    def test_improve_preserves_stop_and_scope(self):
        draft=drafts()[0]
        item=self.reg.add(draft)
        cases=[{"prompt":"Return OK","reference":"OK","checks":[{"kind":"equals","value":"OK"}]}]
        report=run_benchmark(item,cases,lambda _:"NO","test-double")
        rewritten={**draft,"title":"Changed title","qualification":"text","scope":"public","stop_conditions":["unsafe replacement"]}
        candidate=improve(item,report,lambda _:json.dumps(rewritten))
        self.assertEqual(candidate["scope"],"private")
        self.assertEqual(candidate["qualification"],"external")
        self.assertEqual(candidate["stop_conditions"],draft["stop_conditions"])
    def test_more_privacy_patterns(self):
        # Synthetic pattern examples only, not real contact information.
        self.assertIn("phone_fr",scan("0"+"1 00 00 00 00"))
        self.assertIn("iban_like",scan("ZZ"+"00 "+"ABCD EFGH IJKL MNOP"))
        self.assertIn("admin_url",scan("https://example.invalid/"+"wp-admin"))
    def test_optional_fields_scanned(self):
        draft=drafts()[0]
        with self.assertRaises(DistilError):
            validate_skill({**draft,"inputs":["test"+"@example.invalid"]})
    def test_preflight_sees_stop_rules(self):
        item=self.reg.add(drafts()[0])
        prompts=[]
        def model(prompt):
            prompts.append(prompt);return "OK"
        cases=[{"prompt":"Return OK","reference":"OK","checks":[{"kind":"equals","value":"OK"}]}]
        run_benchmark(item,cases,model,"test-double")
        self.assertEqual(len(prompts),6)
        self.assertTrue(all("stop_conditions" in p for p in prompts if "TASK:" in p))
        self.assertTrue(all("stop_conditions" not in p for p in prompts if "TASK:" not in p))

if __name__=="__main__":unittest.main()

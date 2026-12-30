"""Structural and protection tests; no real inference or artifact qualification."""
import json
import tempfile
import unittest
from pathlib import Path
from distil_engine.core import Registry, DistilError, scan, validate_skill, import_markdown
from distil_engine.benchmark import run_benchmark, evaluate
from scripts.qwen_campaign import historical_cohort_paths

DRAFTS=Path("candidates/professionnels")
CASES=Path("evaluations/professionnels")

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def drafts():
    return [validate_skill(load(p)) for p in sorted(DRAFTS.glob("*.json"))]

class ProfessionalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.reg=Registry(Path(self.temp.name)/"test.sqlite3")
    def tearDown(self):
        self.reg.close()
        self.temp.cleanup()
    def test_eleven_unique_and_complete(self):
        entries=drafts()
        self.assertEqual(len(entries),11)
        self.assertEqual(len({x["id"] for x in entries}),11)
        for draft in entries:
            with self.subTest(draft=draft["id"]):
                self.assertEqual(draft["scope"],"private")
                self.assertEqual(draft["qualification"],"external")
                self.assertIn("ChatGPT",draft["source"])
                self.assertEqual(len(draft["steps"]),8)
                for key in ("inputs","stop_conditions","decisions","pitfalls","checks","examples"):
                    self.assertGreaterEqual(len(draft[key]),2)
    def test_no_sensitive_patterns(self):
        paths=list(DRAFTS.glob("*.json"))+list(CASES.glob("*.json"))
        for path in paths:
            with self.subTest(path=path.name):
                self.assertEqual(scan(path.read_text(encoding="utf-8")),[])
    def test_forty_four_preflight_cases(self):
        count=0
        for draft in drafts():
            cases=load(CASES/(draft["id"]+".json"))
            self.assertEqual(len(cases),4)
            self.assertEqual(len({x["prompt"] for x in cases}),4)
            for case in cases:
                self.assertTrue(all(evaluate(case["reference"],case["checks"])))
                count+=1
        self.assertEqual(count,44)
    def test_negative_option_fails(self):
        for draft in drafts():
            for case in load(CASES/(draft["id"]+".json")):
                self.assertFalse(all(evaluate("UNSUPPORTED_ANSWER",case["checks"])))
    def test_plan_covers_all_without_false_execution(self):
        data=load(CASES/"qualification-plan.json")
        plans=data["plans"]
        self.assertEqual(len(plans),11)
        self.assertEqual(data["planned_trials_per_skill"],3)
        self.assertEqual({p["skill_id"] for p in plans},{d["id"] for d in drafts()})
        self.assertEqual(sum(len(p["variants"]) for p in plans),33)
        for plan in plans:
            self.assertEqual(plan["status"],"planned-not-run")
            self.assertEqual(plan["reference_status"],"to-create-and-validate-independently")
            self.assertGreaterEqual(len(plan["artifacts"]),3)
            self.assertGreaterEqual(len(plan["acceptance_gates"]),4)
    def test_catalogue_28_private_candidates(self):
        for p in historical_cohort_paths():
            self.reg.add(import_markdown(p))
        for p in Path("candidates/gemini").glob("*.json"):
            self.reg.add(load(p))
        for draft in drafts():
            self.reg.add(draft)
        self.assertEqual(self.reg.stats()["statuses"]["candidate"],28)
        self.assertEqual(self.reg.list(approved_only=True),[])
        self.assertTrue(all(x["scope"]=="private" for x in self.reg.list()))
        # Reimport same candidates must not create new versions.
        for draft in drafts():
            self.assertEqual(self.reg.add(draft)["version"],1)
    def test_preflight_cannot_publish_any_domain(self):
        for draft in drafts():
            item=self.reg.add(draft)
            cases=load(CASES/(draft["id"]+".json"))
            expected={c["prompt"]:c["reference"] for c in cases}
            # Deterministic test double only exercises qualification gate.
            def model(prompt):
                return expected[prompt.split("\nTASK:\n")[-1]]
            report=run_benchmark(item,cases,model,"synthetic-gate-test",mode="local-model")
            self.assertEqual(report["qualification"],"preflight")
            self.assertTrue(report["passed"])
            report_id=self.reg.record_benchmark(item["id"],1,report)
            with self.assertRaisesRegex(DistilError,"External evidence"):
                self.reg.review(item["id"],1,"approve","operator","synthetic fixture only",report_id)
            self.assertEqual(self.reg.get(item["id"])["status"],"candidate")
    def test_finance_and_compliance_have_stop_conditions(self):
        finance=load(DRAFTS/"finance-gestion-business.json")
        legal=load(DRAFTS/"conformite-web-droits.json")
        self.assertIn("Pas de conseil fiscal",finance["description"])
        self.assertIn("jamais certification juridique",legal["description"])
        self.assertTrue(any("non autorisé" in x for x in finance["stop_conditions"]))
        self.assertTrue(any("incertains" in x for x in legal["stop_conditions"]))

if __name__=="__main__":unittest.main()

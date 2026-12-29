import json
import unittest
from distil_engine.decision import parse_choices,render_decision,StructuredDecision
from distil_engine.benchmark import evaluate,run_benchmark
from distil_engine.core import DistilError,Registry
from scripts.qwen_campaign import catalogue
from pathlib import Path

class DecisionTests(unittest.TestCase):
    def test_all_95_choices_parse(self):
        count=0
        for item,p in catalogue():
            for case in json.loads(p.read_text()):
                scenario,choices=parse_choices(case["prompt"])
                self.assertIn(case["reference"],choices)
                a,order=render_decision(item,case["prompt"],"baseline",0)
                b,other=render_decision(item,case["prompt"],"skill",0)
                self.assertEqual(order,other)
                self.assertNotIn("RÈGLES PERTINENTES",a)
                self.assertIn("RÈGLES PERTINENTES",b)
                self.assertEqual(render_decision(item,case["prompt"],"skill",1)[1],order[::-1])
                count+=1
        self.assertEqual(count,95)
    def test_model_wrong_choice_stays_wrong(self):
        seen=[]
        def fake(prompt,response_format):
            seen.append(response_format)
            return '{"choice":"B"}'
        response=StructuredDecision(fake)("SCÉNARIO\nx\nOPTIONS:\nA\nB")
        self.assertEqual(response,"B")
        self.assertFalse(all(evaluate(response,[{"kind":"equals","value":"A"}])))
        self.assertEqual(seen[0]["properties"]["choice"]["enum"],["A","B"])
    def test_bad_output_rejected(self):
        for raw in ('{"choice":"C"}','{"choice":"A","extra":1}','A'):
            with self.subTest(raw=raw):
                with self.assertRaises((DistilError,ValueError)):
                    StructuredDecision(lambda *_a,**_k:raw)("x\nOPTIONS:\nA\nB")
    def test_no_reference_passed_to_prompt_builder(self):
        data,_=catalogue()[0]
        reg=Registry(":memory:")
        item=reg.add(data)
        seen=[]
        def render(_item,task,variant,trial):
            seen.append(task)
            return task
        case={"prompt":"actual prompt","reference":"hidden key","checks":[{"kind":"equals","value":"hidden key"}]}
        r=run_benchmark(item,[case],lambda p:"wrong","test",prompt_builder=render)
        self.assertEqual(seen,["actual prompt"]*6)
        self.assertFalse(r["passed"])
        reg.close()
if __name__=="__main__":unittest.main()

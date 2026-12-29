import json
import unittest
from distil_engine.core import digest
from distil_engine.decision_v4 import render_full
from scripts.qwen_campaign_v7 import revised_catalogue as old
from scripts.qwen_campaign_v10 import revised_catalogue

class RevisionIntegrity(unittest.TestCase):
    def test_intervention_and_unchanged_cases(self):
        changed=set()
        count=0
        for (prior,src),(skill,path) in zip(old(),revised_catalogue(),strict=True):
            self.assertEqual(src,path)
            if digest(prior)!=digest(skill):
                changed.add(skill['id'])
            for field in ('id','checks','scope','source','qualification'):
                self.assertEqual(skill[field],prior[field])
            cases=json.loads(path.read_text())
            for case in cases:
                count+=1
                for t in range(3):
                    a=json.loads(render_full(skill,case['prompt'],'baseline',t))
                    b=json.loads(render_full(skill,case['prompt'],'skill',t))
                    self.assertEqual(a['choices'],b['choices'])
                    self.assertEqual(a['scenario'],b['scenario'])
                    self.assertFalse(a['procedure'])
                    self.assertNotIn("reference",b)
        self.assertEqual(changed,{'ui-ux-design-system','agents-ia-llmops'})
        self.assertEqual(count,95)

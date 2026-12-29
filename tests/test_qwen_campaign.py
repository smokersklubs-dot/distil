import json
import unittest
from scripts.qwen_campaign import catalogue,repair_format
from distil_engine.core import validate_skill,scan
from distil_engine.benchmark import evaluate

class CampaignTests(unittest.TestCase):
    def test_complete_real_campaign_inputs(self):
        entries=catalogue()
        self.assertEqual(len(entries),28)
        self.assertEqual(len({d["id"] for d,_ in entries}),28)
        count=0
        for item,p in entries:
            validate_skill(item)
            cases=json.loads(p.read_text())
            self.assertTrue(cases)
            for c in cases:
                self.assertEqual(scan(c["prompt"]),[])
                self.assertTrue(all(evaluate(c["reference"],c["checks"])))
                count+=1
        self.assertEqual(count,95)
    def test_repair_does_not_change_substantive_rules(self):
        for item,_ in catalogue():
            changed=repair_format(item)
            validate_skill(changed)
            self.assertEqual(changed["checks"],item["checks"])
            self.assertEqual(changed.get("stop_conditions"),item.get("stop_conditions"))
            self.assertEqual(changed["steps"][:-1],item["steps"])
            self.assertEqual(changed["scope"],"private")
            self.assertEqual(changed["qualification"],"external")
            self.assertEqual(repair_format(changed),changed)

if __name__=="__main__":unittest.main()

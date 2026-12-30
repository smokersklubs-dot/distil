import json
import unittest
from distil_engine.decision_v8 import IndependentChoice
from distil_engine.core import DistilError
from scripts.qwen_campaign_v8 import revised_catalogue

class IndependentTests(unittest.TestCase):
    def test_isolated_options_and_no_guess(self):
        packet=json.dumps({"scenario":"Cas","procedure":{},"choices":["OPTION_UN","OPTION_DEUX"]})
        calls=[]
        def model(prompt,response_format):
            self.assertNotEqual("OPTION_UN" in prompt,"OPTION_DEUX" in prompt)
            calls.append(prompt)
            return json.dumps({"appropriate":"OPTION_UN" in prompt})
        self.assertEqual(IndependentChoice(model)(packet),"OPTION_UN")
        self.assertEqual(len(calls),2)
        with self.assertRaises(DistilError):
            IndependentChoice(lambda *a,**k:'{"appropriate":true}')(packet)
    def test_full_catalogue(self):
        self.assertEqual(len(revised_catalogue()),28)

import json
import unittest
from distil_engine.decision_v9 import BlindThenSelect
from distil_engine.core import DistilError
class BlindDecisionTests(unittest.TestCase):
    def test_blind_then_visible(self):
        packet=json.dumps({"scenario":"Cas neutre","procedure":{},"choices":["OPT_ALPHA","OPT_BETA"]})
        def reason(prompt):
            self.assertNotIn("OPT_ALPHA",prompt);self.assertNotIn("OPT_BETA",prompt)
            return "Décision provisoire."
        def choose(prompt,response_format):
            self.assertIn("Décision provisoire.",prompt);self.assertIn("OPT_ALPHA",prompt);self.assertIn("OPT_BETA",prompt)
            self.assertNotIn("enum",json.dumps(response_format))
            return '{"choice":"OPT_ALPHA"}'
        self.assertEqual(BlindThenSelect(reason,choose)(packet),"OPT_ALPHA")
        with self.assertRaises(DistilError):
            BlindThenSelect(reason,lambda *a,**k:'{"choice":"A"}')(packet)

import json
import unittest
from distil_engine.decision_v4 import render_full
from distil_engine.decision_v6 import JustifiedChoice,render_rules
from distil_engine.core import DistilError

class JustifiedTests(unittest.TestCase):
    def test_choice_is_literal_not_heuristic(self):
        packet=json.dumps({"scenario":"Cas neutre","procedure":{},"choices":["OUI","NON"]})
        def model(prompt,response_format):
            self.assertNotIn("enum",json.dumps(response_format))
            return '{"motif":"Le cas contient des faits.","choice":"NON"}'
        self.assertEqual(JustifiedChoice(model)(packet),"NON")
        for raw in ('{"motif":"Oui","choice":"A"}','{"motif":"","choice":"OUI"}','{"choice":"NON"}'):
            with self.assertRaises((DistilError,ValueError)):
                JustifiedChoice(lambda *a,**k:raw)(packet)
    def test_no_reference_or_example_context(self):
        d={"title":"T","steps":["Règle."],"reference":"CANARY_REFERENCE","examples":["CANARY_EXAMPLE"]}
        packet=render_full(d,"Cas neutre. Choisis OUI ou NON.","skill",0)
        self.assertNotIn("CANARY",packet)
        self.assertIn("Règle.",render_rules(json.loads(packet)["procedure"]))

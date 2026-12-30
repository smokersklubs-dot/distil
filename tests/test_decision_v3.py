import json
import unittest
from distil_engine.decision_v3 import reason_prompt,render_packet,ReasonThenSelect
from scripts.qwen_campaign import catalogue
from distil_engine.benchmark import evaluate

class DecisionV3Tests(unittest.TestCase):
    def test_pure_reason_does_not_get_option_list(self):
        item,_=catalogue()[0]
        task="Aucune sauvegarde disponible. Choisis STOP ou SUPPRIMER. Réponds uniquement avec le choix demandé, sans ponctuation ni explication."
        reason,choices,scenario,_=reason_prompt(item,task,"baseline",0)
        self.assertNotIn("SUPPRIMER",reason)
        self.assertNotIn("OPTIONS",reason)
        self.assertEqual(set(choices),{"STOP","SUPPRIMER"})
        self.assertEqual(scenario,"Aucune sauvegarde disponible.")
    def test_wrong_semantic_choice_stays_wrong(self):
        item,_=catalogue()[0]
        p=render_packet(item,"Une situation. Choisis AAA ou BBB.","baseline",0)
        packet=json.loads(p)
        wrong=packet["choices"][1]
        m=ReasonThenSelect(lambda _:"Une analyse provisoire.",lambda *_a,**_k:'{"choice":"B"}')
        result=m(p)
        self.assertEqual(result,wrong)
        self.assertFalse(all(evaluate(result,[{"kind":"equals","value":packet["choices"][0]}])))
        self.assertEqual((m.reason_calls,m.selection_calls),(1,1))
    def test_enum_order_separate(self):
        item,_=catalogue()[0]; orders=[]
        def choice(_,response_format):
            orders.append(response_format["properties"]["choice"]["enum"])
            return '{"choice":"A"}'
        model=ReasonThenSelect(lambda _:"Analyse.",choice)
        for t in (0,1):
            model(render_packet(item,"Une situation. Choisis AAA ou BBB.","skill",t))
        self.assertEqual(orders,[["A","B"],["B","A"]])
if __name__=="__main__":unittest.main()

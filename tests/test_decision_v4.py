import json, unittest
from distil_engine.decision_v4 import render_full,FullProcedureChoice
from distil_engine.core import DistilError
class V4Tests(unittest.TestCase):
    def test_full_context_and_baseline(self):
        item={'title':'Titre','steps':['Règle éloignée','Règle secondaire'],'examples':['do not include'],'reference':'SECRET_REFERENCE'}
        task='Situation fictive. Choisis OUI ou NON.'
        a=json.loads(render_full(item,task,'skill',0)); b=json.loads(render_full(item,task,'baseline',0))
        self.assertEqual(a['procedure']['steps'],item['steps'])
        self.assertEqual(b['procedure'],{})
        self.assertEqual(a['choices'],b['choices'])
        self.assertEqual(a['choices'],list(reversed(json.loads(render_full(item,task,'skill',1))['choices'])))
        self.assertNotIn('SECRET_REFERENCE',json.dumps(a))
        self.assertNotIn('do not include',json.dumps(a))
    def test_neutral_mapping_and_schema(self):
        def fake(prompt,response_format):
            self.assertNotIn('enum',json.dumps(response_format))
            return '{"choice":"B"}'
        packet=json.dumps({'scenario':'Situation','procedure':{},'choices':['OUI','NON']})
        self.assertEqual(FullProcedureChoice(fake)(packet),'NON')
        with self.assertRaises(DistilError):
            FullProcedureChoice(lambda *a,**k:'{"choice":"C"}')(packet)

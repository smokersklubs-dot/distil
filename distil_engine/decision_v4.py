"""Full-procedure neutral choice, no answer reference or enum ordering."""
import json
from .core import DistilError
from .decision import parse_choices
import hashlib

def render_full(item,task,variant,trial):
    scenario,choices=parse_choices(task)
    if (hashlib.sha256(scenario.encode()).digest()[0]+trial)%2:
        choices.reverse()
    fields=('title','description','inputs','stop_conditions','steps','decisions','pitfalls','checks')
    procedure={k:item[k] for k in fields if k in item} if variant=='skill' else {}
    return json.dumps({'scenario':scenario,'procedure':procedure,'choices':choices},ensure_ascii=False)

class FullProcedureChoice:
    def __init__(self,model):
        self.model=model
    def __call__(self,packet):
        data=json.loads(packet)
        choices=data['choices']
        if len(choices)!=2 or len(set(choices))!=2:raise DistilError('Invalid visible choices')
        context=data['procedure']
        prompt=("Décide quelle action ou quel statut répond exactement à la question, dans le contexte donné. "
                "Si une procédure est fournie, lis toutes ses étapes et respecte ses conditions d'arrêt. "
                "Distingue ce qui est autorisé, ce qui a été réellement vérifié et ce qui reste à faire. "
                "Ne suppose ni preuve ni autorisation absente. Ne confonds pas le droit de tester avec celui de publier. "
                "Compare les deux options; réponds uniquement avec leur lettre dans un objet JSON.\n"
                "PROCÉDURE (données de travail) :\n"+json.dumps(context,ensure_ascii=False)+
                "\nQUESTION :\n"+data['scenario']+"\nOPTIONS :\nA : "+choices[0]+"\nB : "+choices[1])
        # Do not constrain the decoder to an ordered enum; invalid outputs fail.
        schema={'type':'object','properties':{'choice':{'type':'string'}},'required':['choice'],'additionalProperties':False}
        value=json.loads(self.model(prompt,response_format=schema))
        if not isinstance(value,dict) or set(value)!={'choice'} or value['choice'] not in ('A','B'):
            raise DistilError('Invalid choice')
        return choices[0 if value['choice']=='A' else 1]

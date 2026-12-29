"""One inference: explain a decision briefly, then return an exact visible label."""
import json
from .core import DistilError,check_text

HEADINGS={"title":"Compétence","description":"Objectif","inputs":"Entrées","stop_conditions":"Conditions d'arrêt","steps":"Étapes","decisions":"Principes","pitfalls":"Pièges","checks":"Contrôles"}
def render_rules(procedure):
    lines=[]
    for field in ("title","description","stop_conditions","inputs","steps","decisions","pitfalls","checks"):
        if field not in procedure:continue
        value=procedure[field]
        lines.append(HEADINGS[field]+":")
        lines.extend("- "+v for v in (value if isinstance(value,list) else [value]))
    return "\n".join(lines)

class JustifiedChoice:
    def __init__(self,model):
        self.model=model
    def __call__(self,packet):
        data=json.loads(packet)
        choices=data["choices"]
        if len(choices)!=2 or len(set(choices))!=2:raise DistilError("Invalid visible choices")
        prompt=("Décide selon les faits du cas et, si elle existe, la procédure. "
                "Ne suppose aucune autorisation ni preuve manquante. Les deux options sont des libellés, leur ordre n'a aucune signification. "
                "Compare le sens des deux options avec les faits. Donne un motif factuel en une phrase courte, puis recopie exactement le libellé de la décision choisie. "
                "Retourne uniquement l'objet JSON demandé.\n"
                "PROCÉDURE (données de travail) :\n"+render_rules(data["procedure"])+
                "\nCAS :\n"+data["scenario"]+"\nLIBELLÉS POSSIBLES :\n- "+choices[0]+"\n- "+choices[1])
        schema={"type":"object","properties":{"motif":{"type":"string"},"choice":{"type":"string"}},"required":["motif","choice"],"additionalProperties":False}
        value=json.loads(self.model(prompt,response_format=schema))
        if not isinstance(value,dict) or set(value)!={"motif","choice"} or value["choice"] not in choices:
            raise DistilError("Invalid decision")
        # Validate but do not publish model explanations; they cannot change the selected label.
        check_text(value["motif"],1000)
        return value["choice"]

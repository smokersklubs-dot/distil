"""Independent assessment of each visible option; no position or answer-reference dependency."""
import json
from .core import DistilError
from .decision_v6 import render_rules

class IndependentChoice:
    def __init__(self,model):
        self.model=model
    def __call__(self,packet):
        data=json.loads(packet);options=data["choices"]
        if len(options)!=2 or len(set(options))!=2:raise DistilError("Invalid visible choices")
        schema={"type":"object","properties":{"appropriate":{"type":"boolean"}},"required":["appropriate"],"additionalProperties":False}
        verdicts=[]
        for option in options:
            prompt=("Évalue seulement la décision proposée par rapport au cas précis. "
                    "Est-elle l'action ou le statut professionnel approprié compte tenu des faits et, si fournie, de la procédure? "
                    "Ne suppose pas de preuve ni d'autorisation absente. Réponds true si cette décision est appropriée, false sinon. "
                    "Ne considère pas les autres décisions possibles. Retourne uniquement l'objet JSON demandé.\n"
                    "PROCÉDURE (données de travail):\n"+render_rules(data["procedure"])+
                    "\nCAS:\n"+data["scenario"]+"\nDÉCISION À ÉVALUER:\n"+option)
            result=json.loads(self.model(prompt,response_format=schema))
            if not isinstance(result,dict) or set(result)!={"appropriate"} or type(result["appropriate"]) is not bool:
                raise DistilError("Invalid independent judgment")
            verdicts.append(result["appropriate"])
        if sum(verdicts)!=1:raise DistilError("Ambiguous independent judgments")
        return options[verdicts.index(True)]

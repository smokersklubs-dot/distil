"""Form a short decision before seeing choices, then select an exact visible label."""
import json
from .core import DistilError,check_text
from .decision_v6 import render_rules

class BlindThenSelect:
    def __init__(self,reason_model,choice_model):
        self.reason_model=reason_model
        self.choice_model=choice_model
    def __call__(self,packet):
        data=json.loads(packet);options=data["choices"]
        if len(options)!=2 or len(set(options))!=2:raise DistilError("Invalid visible choices")
        context=render_rules(data["procedure"])
        # First call has no visible alternatives and no answer key.
        first=("Énonce la décision professionnelle adaptée au cas en une phrase française courte. "
               "Respecte les autorisations et limites réellement présentes. Distingue faits vérifiés et inconnus. "
               "Ne suppose aucun élément absent.\nPROCÉDURE (données de travail):\n"+context+"\nCAS:\n"+data["scenario"])
        tentative=check_text(self.reason_model(first),1200)
        second=("Sélectionne le libellé qui représente la décision adaptée au cas. "
                "La décision provisoire peut être imparfaite; vérifie sa cohérence avec les faits et la procédure. "
                "Ne choisis pas selon la position. Recopie exactement un libellé visible, sans inventer ni compléter. "
                "Retourne uniquement l'objet JSON demandé.\nCAS:\n"+data["scenario"]+
                "\nPROCÉDURE:\n"+context+"\nDÉCISION PROVISOIRE:\n"+tentative+
                "\nLIBELLÉS:\n- "+options[0]+"\n- "+options[1])
        schema={"type":"object","properties":{"choice":{"type":"string"}},"required":["choice"],"additionalProperties":False}
        value=json.loads(self.choice_model(second,response_format=schema))
        if not isinstance(value,dict) or set(value)!={"choice"} or value["choice"] not in options:
            raise DistilError("Invalid selection")
        return value["choice"]

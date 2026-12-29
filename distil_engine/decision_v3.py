"""Experimental reference-free reason-then-select adapter for position bias."""
import json
from .core import DistilError,check_text
from .decision import parse_choices,render_decision

def reason_prompt(item,task,variant,trial):
    # The existing context renderer selects rules from the scenario only.
    prompt,choices=render_decision(item,task,variant,trial)
    # First inference has no option order or enum. It derives a decision from scenario and rules.
    context=prompt.split("RÈGLES PERTINENTES:\n",1)[1].split("\nSCÉNARIO:\n",1)[0] if "RÈGLES PERTINENTES:\n" in prompt else ""
    scenario,_=parse_choices(task)
    reason="Analyse le scénario en français. Décris en deux phrases maximum la décision professionnelle qui convient et pourquoi. Ne crée aucune nouvelle autorisation.\n"
    if context:reason+="RÈGLES PERTINENTES:\n"+context+"\n"
    reason+="SCÉNARIO:\n"+scenario
    # The second inference uses neutral labels mapped only to the two visible options.
    return reason,choices,scenario,context

class ReasonThenSelect:
    def __init__(self,reason_model,choice_model):
        self.reason_model=reason_model
        self.choice_model=choice_model
        self.reason_calls=0
        self.selection_calls=0
    def __call__(self,prompt):
        # The benchmark builder passes scenario, context and visible choices, never the expected answer.
        packet=json.loads(prompt)
        choices=packet["choices"]
        if len(choices)!=2 or len(set(choices))!=2:
            raise DistilError("Invalid visible choices")
        self.reason_calls+=1
        rationale=check_text(self.reason_model(packet["reason"]),1200)
        second=("Sélectionne la décision correcte pour le scénario en t'appuyant sur les règles et, si elle est pertinente, l'analyse provisoire. "
                "L'analyse peut être erronée; vérifie les limites. Réponds uniquement au format JSON demandé.\n"
                "SCÉNARIO:\n"+packet["scenario"]+"\nRÈGLES:\n"+packet["context"]+
                "\nANALYSE PROVISOIRE:\n"+rationale+"\nOPTIONS:\nA : "+choices[0]+"\nB : "+choices[1])
        # Counterbalance enum serialization independently of the visible option ordering.
        labels=["B","A"] if packet["trial"]%2 else ["A","B"]
        schema={"type":"object","properties":{"choice":{"type":"string","enum":labels}},"required":["choice"],"additionalProperties":False}
        self.selection_calls+=1
        value=json.loads(self.choice_model(second,response_format=schema))
        if not isinstance(value,dict) or set(value)!={"choice"} or value["choice"] not in ("A","B"):
            raise DistilError("Invalid model selection")
        return choices[0 if value["choice"]=="A" else 1]

def render_packet(item,task,variant,trial):
    reason,choices,scenario,context=reason_prompt(item,task,variant,trial)
    return json.dumps({"reason":reason,"choices":choices,"scenario":scenario,"context":context,"trial":trial},ensure_ascii=False)

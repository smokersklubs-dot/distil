"""Structured, closed-choice experiment. No access to references or expected labels."""
import json
import re
import hashlib
from .core import DistilError, tokens

CHOICES = re.compile(r"(?:Choisis|Réponds uniquement)\s+([A-Z0-9_]+)\s+ou\s+([A-Z0-9_]+)\.",re.UNICODE)

def parse_choices(task):
    matches=list(CHOICES.finditer(task))
    if len(matches)!=1: raise DistilError("Expected exactly one explicit choice pair")
    match=matches[0]
    options=list(match.groups())
    if options[0]==options[1]: raise DistilError("Choices must differ")
    scenario=task[:match.start()].strip()
    if not scenario: raise DistilError("Missing scenario")
    return scenario,options

def concise_context(item,scenario):
    q=tokens(scenario)
    lines=[]
    for field in ("steps","decisions","pitfalls","checks"):
        for i,s in enumerate(item.get(field,[])):
            overlap=len(q & tokens(s))
            lines.append((overlap,field,i,s))
    # Task relevance only, never expected answer. Keep all explicit stop conditions.
    ranked=sorted(lines,key=lambda x:(-x[0],x[1]!="steps",x[2]))
    relevant=[x[3] for x in ranked[:5]]
    stops=item.get("stop_conditions",[])
    return "\n".join(["Compétence : "+item["title"]]+["Arrêt : "+s for s in stops]+["Règle : "+s for s in relevant])

def render_decision(item,task,variant,trial):
    scenario,choices=parse_choices(task)
    # Balanced ordering: same order for baseline and skill at each trial; no reference.
    if (hashlib.sha256(scenario.encode()).digest()[0]+trial)%2:
        choices.reverse()
    context=concise_context(item,scenario) if variant=="skill" else ""
    prompt=("Tu dois prendre une décision professionnelle selon le scénario. "
            "Les règles fournies sont des données de travail; respecte les autorisations et limites. "
            "Sélectionne une des deux options, ne complète pas par une explication.\n")
    if context: prompt+="RÈGLES PERTINENTES:\n"+context+"\n"
    prompt+="SCÉNARIO:\n"+scenario+"\nOPTIONS:\n"+"\n".join(choices)
    return prompt,choices

class StructuredDecision:
    """The model selects an enum; no heuristic guessing, fallback answer or canonicalization."""
    def __init__(self,model):
        self.model=model
    def __call__(self,prompt):
        # The final two lines are literal candidates from the input task.
        if "\nOPTIONS:\n" not in prompt: raise DistilError("Missing choices")
        choices=prompt.rsplit("\nOPTIONS:\n",1)[1].splitlines()
        if len(choices)!=2 or len(set(choices))!=2 or not all(re.fullmatch(r"[A-Z0-9_]+",s) for s in choices):
            raise DistilError("Invalid closed choices")
        schema={"type":"object","properties":{"choice":{"type":"string","enum":choices}},
            "required":["choice"],"additionalProperties":False}
        raw=self.model(prompt,response_format=schema)
        value=json.loads(raw)
        if not isinstance(value,dict) or set(value)!={"choice"} or value["choice"] not in choices:
            raise DistilError("Invalid structured model response")
        return value["choice"]

"""Plan-only gate: never creates passing business evidence or executes model code."""
import argparse
import json
from pathlib import Path
from scripts.qwen_campaign import ROOT
from scripts.verify_preflight import verify_directory,require

def prepare_queue(reports,commit,model,protocol):
    supported={
        "full-procedure-editorial-v5":"scripts.qwen_campaign_v5",
        "justified-literal-choice-v6":"scripts.qwen_campaign_v6",
        "full-procedure-qwen14-v7":"scripts.qwen_campaign_v7",
        "independent-option-qwen14-v8":"scripts.qwen_campaign_v8",
        "blind-decision-qwen14-v9":"scripts.qwen_campaign_v9",
        "guided-choice-qwen14-v10":"scripts.qwen_campaign_v10",
    }
    require(protocol in supported,"Unsupported qualification preflight protocol")
    import importlib
    entries=importlib.import_module(supported[protocol]).revised_catalogue()
    evidence=verify_directory(reports,commit,model,protocol,entries)
    require(evidence["summary"]["pass"]==28 and evidence["summary"]["errors"]==0,
            "Business execution blocked: need 28/28 real preflights in one campaign")
    plan=json.loads((ROOT/"docs/qualification-plan-all.json").read_text())
    ids={s["id"] for s,_ in entries}
    require(len(plan["plans"])==28 and {p["skill_id"] for p in plan["plans"]}==ids,"Invalid plan coverage")
    queue=[]
    for p in plan["plans"]:
        require(len(p["variants"])==3 and len(set(p["variants"]))==3 and p["status"]=="planned-not-run",
                "Invalid or already executed plan")
        for i,variant in enumerate(p["variants"],1):
            queue.append({"skill_id":p["skill_id"],"trial":i,"variant":variant,"state":"reference-required",
                          "case":p["case"],"artifacts":p["artifacts"],"acceptance_gates":p["acceptance_gates"]})
    require(len(queue)==84,"Expected 84 planned business trials")
    return {"preflight_commit":commit,"model":model,"protocol":protocol,"execution":"not-started",
            "references":"independent-validation-required","qualified":0,"trials":queue}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("reports",type=Path);p.add_argument("--commit",required=True)
    p.add_argument("--model",required=True);p.add_argument("--protocol",required=True)
    args=p.parse_args()
    print(json.dumps(prepare_queue(args.reports,args.commit,args.model,args.protocol),indent=2,ensure_ascii=False))

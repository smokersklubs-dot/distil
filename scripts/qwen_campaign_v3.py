"""Small independent pilot to evaluate whether neutral labels and reasoning reduce bias."""
import argparse
import json
import os
import pathlib
from distil_engine.benchmark import LocalModel,run_benchmark
from distil_engine.core import Registry
from distil_engine.decision_v3 import ReasonThenSelect,render_packet
from scripts.qwen_campaign import catalogue,installed_model

# Three V2 passes and three failures, selected as a diagnostic pilot, NOT a 28-skill verdict.
PILOT={"fiche-02-sauvegarde-sans-payer","fiche-05-hard-test","infrastructure-securite",
       "produit-qa-livraison","agents-ia-llmops","fiche-07-nettoyage-langues-wordpress"}

def run(shard,count,model_name,out):
    out.mkdir(parents=True,exist_ok=True)
    identity=installed_model(model_name)
    reason=LocalModel(model_name,generation_options={"num_predict":120,"temperature":0.2,"num_ctx":4096},think=False)
    choice=LocalModel(model_name,generation_options={"num_predict":32,"temperature":0.2,"num_ctx":4096},think=False)
    if not reason("Réponds uniquement OK.").strip():raise RuntimeError("Inference probe failed")
    model=ReasonThenSelect(reason,choice)
    entries=[(d,p) for d,p in catalogue() if d["id"] in PILOT]
    assert len(entries)==6
    reg=Registry(str(out/"campaign.sqlite3"))
    try:
        for i,(data,path) in enumerate(entries):
            if i%count!=shard:continue
            item=reg.add(data)
            cases=json.loads(path.read_text())
            before=(model.reason_calls,model.selection_calls)
            report=run_benchmark(item,cases,model,model_name,trials=3,mode="local-model",prompt_builder=render_packet)
            report.update({"model_identity":identity,"git_sha":os.getenv("GITHUB_SHA","local"),"protocol":"reason-then-neutral-choice-v3",
                           "scope":"six-skill-diagnostic-pilot","reason_calls":model.reason_calls-before[0],
                           "selection_calls":model.selection_calls-before[1]})
            rid=reg.record_benchmark(item["id"],item["version"],report)
            failed=sorted({r["case"] for r in report["results"] if r["variant"]=="skill" and not r["match"]})
            summary={"skill":item["id"],"baseline":report["baseline_rate"],"with_skill":report["skill_rate"],"passed":report["passed"],
                       "errors":sum("error" in r for r in report["results"]),"failed_cases":failed}
            print(json.dumps(summary),flush=True)
            result={"skill_id":item["id"],"status":"preflight-pass" if report["passed"] else "preflight-fail","qualification":"preflight-only",
                    "model":identity,"protocol":"reason-then-neutral-choice-v3","attempts":[{"iteration":0,"version":item["version"],"benchmark_id":rid,"report":report}]}
            (out/(item["id"]+".json")).write_text(json.dumps(result,ensure_ascii=False,indent=2))
    finally:reg.close()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--model",default="qwen3:1.7b");p.add_argument("--shard",type=int,required=True)
    p.add_argument("--shards",type=int,default=3);p.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if not 0<=a.shard<a.shards:raise SystemExit("Invalid shard")
    run(a.shard,a.shards,a.model,a.out)

"""Re-evaluate separately versioned procedure revisions on all unchanged preflight cases."""
import argparse
import json
import os
import pathlib
from distil_engine.benchmark import LocalModel,run_benchmark
from distil_engine.core import Registry,validate_skill,DistilError
from distil_engine.decision_v4 import render_full
from distil_engine.decision_v4 import FullProcedureChoice
from scripts.qwen_campaign import installed_model,ROOT

from scripts.qwen_campaign_v6 import revised_catalogue as previous_catalogue
PROTOCOL="guided-choice-qwen14-v10"
GENERATION={"num_predict":64,"temperature":0.2,"num_ctx":4096}
def revised_catalogue():
    old=previous_catalogue()
    rev_dir=ROOT/"revisions/v10"
    revised={p.stem:validate_skill(json.loads(p.read_text())) for p in rev_dir.glob("*.json")}
    ids={s["id"] for s,_ in old}
    if set(revised)!={"agents-ia-llmops","ui-ux-design-system"} or not set(revised)<=ids:
        raise DistilError("Unexpected revision coverage")
    result=[]
    for base,p in old:
        data=revised.get(base["id"],base)
        if any(data.get(k)!=base.get(k) for k in ("id","source","scope","qualification","checks")):
            raise DistilError("Revision changed identity or acceptance")
        result.append((data,p))
    return result

def run(shard,count,model_name,out):
    out.mkdir(parents=True,exist_ok=True)
    identity=installed_model(model_name)
    if model_name != "qwen3:14b" or identity["digest"] != "bdbd181c33f2ed1b31c972991882db3cf4d192569092138a7d29e973cd9debe8":
        raise DistilError("Unexpected model fingerprint")
    raw=LocalModel(model_name,generation_options=GENERATION,think=False)
    if not raw("Réponds uniquement OK.").strip():raise RuntimeError("Inference probe failed")
    model=FullProcedureChoice(raw)
    registry=Registry(str(out/"campaign.sqlite3"))
    try:
        for i,(data,path) in enumerate(revised_catalogue()):
            if i%count!=shard:continue
            item=registry.add(data)
            cases=json.loads(path.read_text())
            report=run_benchmark(item,cases,model,model_name,trials=3,mode="local-model",prompt_builder=render_full)
            report.update({"model_identity":identity,"git_sha":os.getenv("GITHUB_SHA","local"),"generation_policy":{**GENERATION,"think":False},"protocol":PROTOCOL})
            bid=registry.record_benchmark(item["id"],item["version"],report)
            failed=sorted({r["case"] for r in report["results"] if r["variant"]=="skill" and not r["match"]})
            print(json.dumps({"skill":item["id"],"passed":report["passed"],"baseline":report["baseline_rate"],"with_skill":report["skill_rate"],"errors":sum("error" in r for r in report["results"]),"failed_cases":failed}),flush=True)
            data={"skill_id":item["id"],"status":"preflight-pass" if report["passed"] else "preflight-fail","qualification":"preflight-only","model":identity,"protocol":PROTOCOL,"attempts":[{"iteration":0,"version":item["version"],"benchmark_id":bid,"report":report}]}
            (out/(item["id"]+".json")).write_text(json.dumps(data,ensure_ascii=False,indent=2))
    finally:registry.close()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--model",required=True);p.add_argument("--shard",type=int,required=True)
    p.add_argument("--shards",type=int,default=7);p.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if not 0<=a.shard<a.shards:raise SystemExit("Invalid shard")
    run(a.shard,a.shards,a.model,a.out)

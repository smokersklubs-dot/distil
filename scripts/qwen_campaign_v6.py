"""Re-evaluate separately versioned procedure revisions on all unchanged preflight cases."""
import argparse
import json
import os
import pathlib
from distil_engine.benchmark import LocalModel,run_benchmark
from distil_engine.core import Registry,validate_skill,DistilError
from distil_engine.decision_v4 import render_full
from distil_engine.decision_v6 import JustifiedChoice
from scripts.qwen_campaign import catalogue,installed_model,ROOT

REVISION_DIR=ROOT/"revisions/v6"
PROTOCOL="justified-literal-choice-v6"
GENERATION={"num_predict":192,"temperature":0.2,"num_ctx":4096}
def revised_catalogue(directory=REVISION_DIR):
    base=catalogue()
    revisions={p.stem:validate_skill(json.loads(p.read_text())) for p in directory.glob("*.json")}
    ids={d["id"] for d,_ in base}
    if not revisions or not set(revisions)<=ids:
        raise DistilError("Missing or unexpected revised skills")
    out=[]
    for original,case_path in base:
        revised=revisions.get(original["id"],original)
        # Revisions are candidates only; never change scope, provenance or acceptance checks.
        if any(original.get(k)!=revised.get(k) for k in ("id","source","scope","qualification","checks")):
            raise DistilError("Revision changed identity, source, scope, qualification or checks")
        out.append((revised,case_path))
    return out

def run(shard,count,model_name,out):
    out.mkdir(parents=True,exist_ok=True)
    identity=installed_model(model_name)
    raw=LocalModel(model_name,generation_options=GENERATION,think=False)
    if not raw("Réponds uniquement OK.").strip():raise RuntimeError("Inference probe failed")
    model=JustifiedChoice(raw)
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

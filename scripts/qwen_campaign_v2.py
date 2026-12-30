"""Run an independent closed-choice structured preflight, preserving v1 evidence."""
import argparse
import json
import os
import pathlib
import time
from distil_engine.benchmark import LocalModel,run_benchmark
from distil_engine.core import Registry
from distil_engine.decision import StructuredDecision,render_decision
from scripts.qwen_campaign import catalogue,installed_model

GENERATION={"num_predict":64,"temperature":0.2,"num_ctx":4096}
def run(shard,count,model_name,out):
    out.mkdir(parents=True,exist_ok=True)
    identity=installed_model(model_name)
    raw=LocalModel(model_name,generation_options=GENERATION,think=False)
    if not raw("Réponds uniquement OK.").strip():raise RuntimeError("Inference probe failed")
    model=StructuredDecision(raw)
    reg=Registry(str(out/"campaign.sqlite3"))
    try:
        for i,(data,path) in enumerate(catalogue()):
            if i%count!=shard:continue
            item=reg.add(data)
            cases=json.loads(path.read_text())
            start=time.monotonic()
            report=run_benchmark(item,cases,model,model_name,trials=3,mode="local-model",
                prompt_builder=lambda item,prompt,variant,trial:render_decision(item,prompt,variant,trial)[0])
            report.update({"model_identity":identity,"seconds":round(time.monotonic()-start,3),
                           "git_sha":os.getenv("GITHUB_SHA","local"),"generation_policy":{**GENERATION,"think":False},
                           "protocol":"structured-choice-v2","context":"lexical top 5 and all explicit stop conditions","options":"counterbalanced per trial, schema enum; no reference in prompt"})
            rid=reg.record_benchmark(item["id"],item["version"],report)
            failed=sorted({r["case"] for r in report["results"] if r["variant"]=="skill" and not r["match"]})
            summary={"skill":item["id"],"baseline":report["baseline_rate"],"with_skill":report["skill_rate"],
                     "passed":report["passed"],"errors":sum("error" in r for r in report["results"]),"failed_cases":failed}
            print(json.dumps(summary),flush=True)
            result={"skill_id":item["id"],"status":"preflight-pass" if report["passed"] else "preflight-fail",
                    "qualification":"preflight-only","model":identity,"protocol":"structured-choice-v2",
                    "attempts":[{"iteration":0,"version":item["version"],"benchmark_id":rid,"report":report}]}
            (out/(item["id"]+".json")).write_text(json.dumps(result,ensure_ascii=False,indent=2))
    finally:reg.close()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--model",required=True);p.add_argument("--shard",type=int,required=True)
    p.add_argument("--shards",type=int,default=7);p.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if not 0<=a.shard<a.shards:raise SystemExit("Invalid shard")
    run(a.shard,a.shards,a.model,a.out)

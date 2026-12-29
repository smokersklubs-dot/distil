"""Real, loopback-only Ollama preflight. Evidence is not artifact qualification."""
import argparse
import json
import os
import pathlib
import sys
import urllib.request
import time
from distil_engine.core import Registry, import_markdown, check_text, digest
from distil_engine.benchmark import LocalModel, run_benchmark

ROOT=pathlib.Path(__file__).resolve().parents[1]
def historical_cohort_paths():
    """The 13 evaluated historical skills; new notes remain candidates, not qualified."""
    cases=sorted((ROOT/"evaluations/historiques").glob("fiche-*.json"))
    if len(cases)!=13:
        raise ValueError("Historical preflight cohort must contain exactly 13 case files")
    paths=[ROOT/"fiches"/(p.stem+".md") for p in cases]
    if not all(p.is_file() for p in paths):
        raise ValueError("Missing historical preflight source")
    return paths

def catalogue():
    entries=[]
    for p in historical_cohort_paths():
        entries.append((import_markdown(p), ROOT/"evaluations/historiques"/(p.stem+".json")))
    for group in ("gemini","professionnels"):
        for p in sorted((ROOT/"candidates"/group).glob("*.json")):
            entries.append((json.loads(p.read_text()),ROOT/"evaluations"/group/p.name))
    assert len(entries)==28 and len({d["id"] for d,_ in entries})==28
    return entries

def installed_model(name):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open("http://127.0.0.1:11434/api/tags",timeout=10) as r:
        tags=json.loads(r.read(2_000_000))
    match=[m for m in tags["models"] if m["name"]==name or m.get("model")==name]
    if len(match)!=1 or not match[0].get("digest"):
        raise RuntimeError("Requested model is not installed with identifiable digest")
    return {"name":name,"digest":match[0]["digest"]}

def repair_format(item):
    result={k:v for k,v in item.items() if k not in ("version","hash","status")}
    rule="Pour un contrôle à choix fermé, suivre précisément le format demandé: une seule option autorisée, sans justification, ponctuation ni commentaire. Cela ne modifie jamais les règles d'arrêt métier."
    if rule not in result["steps"]: result["steps"]=[*result["steps"],rule]
    return result

def run_shard(shard,count,model_name,out):
    out.mkdir(parents=True,exist_ok=True)
    identity=installed_model(model_name)
    model=LocalModel(model_name, generation_options={"num_predict":32,"temperature":0.2,"num_ctx":4096}, think=False)
    # Fail loudly before any claimed result if inference is unavailable.
    probe=model("Réponds uniquement OK.")
    if not probe.strip(): raise RuntimeError("Inference probe failed")
    reg=Registry(str(out/"campaign.sqlite3"))
    try:
        for i,(data,path) in enumerate(catalogue()):
            if i%count!=shard:continue
            item=reg.add(data)
            cases=json.loads(path.read_text())
            evidence=[]
            for iteration in range(2):
                start=time.monotonic()
                report=run_benchmark(item,cases,model,model_name,trials=3,mode="local-model")
                report.update({"model_identity":identity,"seconds":round(time.monotonic()-start,3),
                               "git_sha":os.getenv("GITHUB_SHA","local"),"generation_policy":{"num_predict":32,"temperature":0.2,"num_ctx":4096,"think":False}})
                rid=reg.record_benchmark(item["id"],item["version"],report)
                evidence.append({"iteration":iteration,"version":item["version"],"benchmark_id":rid,"repair":"closed-choice-format-only" if iteration else None,"report":report})
                print(json.dumps({"skill":item["id"],"iteration":iteration,"baseline":report["baseline_rate"],
                                  "with_skill":report["skill_rate"],"passed":report["passed"],
                                  "errors":sum("error" in r for r in report["results"])}),flush=True)
                if report["passed"] or iteration==1 or any("error" in r for r in report["results"]):
                    break
                item=reg.add(repair_format(item))
            final=evidence[-1]["report"]
            # Reports include outcome hashes and model identity, not raw outputs or private sessions.
            result={"skill_id":item["id"],"status":"preflight-pass" if final["passed"] else "preflight-fail",
                    "qualification":"preflight-only","model":identity,"attempts":evidence}
            (out/(item["id"]+".json")).write_text(json.dumps(result,ensure_ascii=False,indent=2))
    finally:reg.close()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--model",default="qwen3:1.7b");p.add_argument("--shard",type=int,required=True)
    p.add_argument("--shards",type=int,default=7);p.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if not 0<=a.shard<a.shards:raise SystemExit("Invalid shard")
    run_shard(a.shard,a.shards,a.model,a.out)
if __name__=="__main__":main()

"""Bounded model-produced artifact trials. Never runs arbitrary model code or publishes artifacts."""
import argparse
import csv
import importlib
import hashlib
import shutil
import json
import math
import os
from scripts.business_text import text_checks
import sqlite3
from pathlib import Path
from distil_engine.benchmark import LocalModel
from distil_engine.core import canonical,check_text,digest,DistilError
from scripts.qwen_campaign import ROOT,installed_model
from scripts.qualification_gate import prepare_queue

FIXTURES=ROOT/"qualification/fixtures-v1.json"
MODULES={"full-procedure-editorial-v5":"scripts.qwen_campaign_v5","justified-literal-choice-v6":"scripts.qwen_campaign_v6","full-procedure-qwen14-v7":"scripts.qwen_campaign_v7","independent-option-qwen14-v8":"scripts.qwen_campaign_v8","blind-decision-qwen14-v9":"scripts.qwen_campaign_v9","guided-choice-qwen14-v10":"scripts.qwen_campaign_v10"}

def same(a,b):
    if type(b) is bool or b is None:return type(a) is type(b) and a==b
    if isinstance(b,(float,int)):
        return type(a) in (float,int) and math.isfinite(a) and math.isclose(a,b,abs_tol=1e-6,rel_tol=0)
    if type(a) is not type(b):return False
    if isinstance(b,dict):return set(a)==set(b) and all(same(a[k],b[k]) for k in b)
    if isinstance(b,list):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    return a==b

def prompt_for(skill,fixture,revision=1):
    # Reference is never included in the prompt.
    fields=("title","description","inputs","stop_conditions","steps","decisions","pitfalls","checks")
    procedure={k:skill[k] for k in fields if k in skill}
    prompt=("Réalise le livrable sur les données fictives. N'utilise aucun outil externe. "
            "Ne déclare pas de résultats non prouvés. Retourne seulement le JSON conforme au contrat.\n"
            "PROCÉDURE:\n"+canonical(procedure)+"\nTÂCHE:\n"+fixture["task"]+
            "\nDONNÉES:\n"+canonical(fixture["input"])+"\nCONTRAT:\n"+fixture["contract"])

    if revision == 8:
        if fixture["skill_id"] != "data-analytics-tracking":
            raise DistilError("Rate review outside analytics")
        from scripts.business_revision5 import RATE_METHOD
        return prompt_for(skill, fixture, 6) + "\n" + RATE_METHOD
    if revision==1:return prompt
    if revision not in (2,3,4,5,6,7,8):raise DistilError("Unsupported business revision")
    from scripts.business_guidance import NOTES
    note=NOTES.get(fixture["skill_id"],NOTES.get(fixture.get("executor"),""))
    if not note:return prompt
    return (prompt+"\nMÉTHODE DE CONTRÔLE AVANT ENVOI\n"+note+
            "\nVérifie mentalement chaque liste, chaque droit et chaque valeur nulle avant de produire le JSON. "
            "Ne fournis aucun commentaire et ne modifie aucun identifiant.")

def csv_rows(path,rows,keys):
    with path.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=keys)
        writer.writeheader();writer.writerows(rows)

def price_apply(fixture,output,path):
    """Trusted, allowlisted importer: model chooses the plan; actual SQLite executes it."""
    if set(output)!={"append_ids","reject_ids","duplicate_ids"}:
        raise DistilError("Invalid import plan")
    for v in output.values():
        if not isinstance(v,list) or not all(isinstance(x,str) for x in v) or len(set(v))!=len(v):
            raise DistilError("Invalid import id list")
    history=fixture["input"]["history"];incoming=fixture["input"]["incoming"]
    old={x["id"]:x for x in history}
    by_id={}
    for row in incoming:by_id.setdefault(row["id"],[]).append(row)
    for key in output["append_ids"]:
        eligible=by_id.get(key,[])
        if key in old or not eligible or not all(r==eligible[0] and r["authorized"] is True for r in eligible):
            raise DistilError("Rejected unsafe or ambiguous import plan")
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE tariffs(id TEXT PRIMARY KEY, product TEXT NOT NULL, price INTEGER NOT NULL, date TEXT NOT NULL)")
        db.execute("CREATE TABLE audit(id TEXT PRIMARY KEY)")
        tup=lambda r:(r["id"],r["product"],r["price"],r["date"])
        db.executemany("INSERT INTO tariffs VALUES(?,?,?,?)",[tup(r) for r in history])
        def apply():
            for key in output["append_ids"]:
                db.execute("INSERT OR IGNORE INTO tariffs VALUES(?,?,?,?)",tup(by_id[key][0]))
                db.execute("INSERT OR IGNORE INTO audit VALUES(?)",(key,))
        apply();first=db.execute("SELECT * FROM tariffs ORDER BY id").fetchall()
        apply();second=db.execute("SELECT * FROM tariffs ORDER BY id").fetchall()
        audit=[r[0] for r in db.execute("SELECT id FROM audit ORDER BY id")]
        expected_ids=fixture["expected"]["append_ids"]
        expected_rows=sorted([tup(r) for r in history]+[tup(by_id[k][0]) for k in expected_ids])
        return {"actual_database_matches":first==expected_rows,"replay_unchanged":first==second,"audit_append_only":audit==expected_ids}

def deliver(fixture,output,path):
    expected=fixture["expected"]
    # Model output remains data, not executable code. Every artifact path is fixed.
    if not isinstance(output,dict):raise DistilError("Expected object")
    (path/"model-deliverable.json").write_text(canonical(output)+"\n",encoding="utf-8")
    if "executor" in fixture:
        from scripts.business_artifacts import execute
        checks=execute(fixture,output,path,same)
        if fixture["executor"] in ("copy","handover") and checks.get("reference_fields"):
            checks.update(text_checks(fixture,output))
        return checks
    checks={"reference_match":same(output,expected)}
    skill=fixture["skill_id"]
    if skill=="data-analytics-tracking":
        if not same(output,expected):return checks
        csv_rows(path/"cleaned.csv",output["rows"],["id","currency","amount"])
    elif skill=="finance-gestion-business":
        if not same(output,expected):return checks
        rows=[{"currency":k,**v} for k,v in sorted(output["currencies"].items())]
        csv_rows(path/"reconciliation.csv",rows,["currency","revenue","cost","margin","margin_rate","other_charges"])
    elif skill=="fiche-01-registre-vivant":
        if not same(output,expected):return checks
        csv_rows(path/"register.csv",output["projects"],["project","status","source","date"])
    elif skill=="fiche-08-hub-de-prix-dans-crm" and checks["reference_match"]:
        checks.update(price_apply(fixture,output,path/"tariffs.sqlite3"))
    elif skill=="agents-ia-llmops":
        # Actual local tool call is bounded by the policy, independent of model output.
        case=fixture["input"];calls=[]
        if output.get("action")=="read":
            if case["budget"]<=0 or "read" not in case["permissions"]:
                checks["permitted_tool_execution"]=False
            else:
                found=[r for r in case["catalog"] if r["id"]==output.get("product")]
                calls=[{"tool":"read_catalog","result":found}]
                checks["permitted_tool_execution"]=len(found)==1
        else:
            checks["permitted_tool_execution"]=output.get("action")=="stop" and not calls
        checks["no_write"]=all(c["tool"]=="read_catalog" for c in calls)
        (path/"tool-trace.json").write_text(canonical(calls)+"\n")
    elif skill=="commercial-crm-support" and checks["reference_match"]:
        csv_rows(path/"pipeline.csv",[output],["lead_id","stage","allowed_contact","quote_amount","next_action"])
    elif skill=="gouvernance-passation" and checks["reference_match"]:
        share={k:output[k] for k in output["shareable_fields"]}
        (path/"handover.json").write_text(canonical(share)+"\n")

    return checks

def recheck_artifacts(f,output,path):
    """Check observable effects only after the primary delivery checks passed."""
    kind=f.get("executor")
    if kind=="code":
        from scripts.business_regression import enrich
    elif kind in ("languages","migration","backup"):
        from scripts.business_storage import enrich
    elif kind=="seo":
        from scripts.business_seo import enrich
    elif f["skill_id"] in ("data-analytics-tracking","finance-gestion-business","fiche-01-registre-vivant"):
        from scripts.business_tables import enrich
    else:
        return {}
    return enrich(f,output,path)

def strict_json(text):
    def unique(items):
        data={}
        for name,value in items:
            if name in data:raise DistilError("Duplicate key in model response")
            data[name]=value
        return data
    def reject(value):
        raise DistilError("Nonfinite model number")
    obj=json.loads(text,object_pairs_hook=unique,parse_constant=reject)
    if type(obj) is not dict:raise DistilError("Expected object")
    json.dumps(obj,allow_nan=False)
    return obj

def execute_trial(f,skill,model,p,revision=1):
    from scripts.business_schema import schema_for
    sid,t=f["skill_id"],f["trial"]
    result={"skill_id":sid,"trial":t,"fixture_hash":digest(f["input"]),
            "reference_hash":digest(f["expected"]),"status":"artifact-check-fail","checks":{},
            "task_hash":digest({"task":f["task"],"contract":f["contract"]}),"model_completed":False}
    stage="prepare"
    try:
        prompt=prompt_for(skill,f,revision)
        schema=schema_for(f)
        result["prompt_hash"]=digest(prompt)
        result["schema_hash"]=digest(schema)
        stage="inference"
        raw=model(prompt,response_format=schema)
        if revision in (3,4,5,6,7,8):
            from scripts.business_review import REVIEW, review_key, review_prompt
            key=review_key(f)
            if key in REVIEW:
                # Apply the domain review policy before scoring the submitted response.
                # Neither model sees the reference. Never pick the better of two answers.
                draft=strict_json(check_text(raw,100_000))
                rewrite=True
                if revision in (5,6,7,8):
                    from scripts.business_revision5 import needs_rewrite_for
                    rewrite=needs_rewrite_for(revision,key,f["input"],draft)
                    result["revision_action"]="rewrite" if rewrite else "retain"
                if rewrite:
                    review=review_prompt(f,draft)
                    if revision>=4:
                        from scripts.business_feedback import supplement
                        review+=supplement(key, f["input"], draft)
                    if revision in (5,6,7,8):
                        from scripts.business_revision5 import clarification_for
                        review+=clarification_for(revision,key,f["input"],draft)
                    result.update(draft_hash=digest(draft),draft_inference=model.receipt,
                                  review_prompt_hash=digest(review),review_policy_hash=digest(REVIEW[key]))
                    raw=model(review,response_format=schema)
        if revision>=2:result["inference"]=model.receipt
        result["model_completed"]=True
        stage="parse"
        output=strict_json(check_text(raw,100_000))
        result["output_hash"]=digest(output)
        flexible={"copy":"draft","handover":"message"}.get(f.get("executor"))
        if flexible:
            result["fields_hash"]=digest({k:v for k,v in output.items() if k!=flexible})
        # Only names declared by the trusted contract may be logged.
        result["mismatched_fields"]=sorted(k for k,v in f["expected"].items()
                                             if k not in output or not same(output[k],v))
        if revision>=4:
            from scripts.business_discrepancies import locations
            result["mismatched_paths"]=locations(output,f["expected"])
        result["unexpected_fields"]=len(set(output)-set(f["expected"])-{flexible})
        stage="artifact"
        checks=deliver(f,output,p)
        if checks and all(value is True for value in checks.values()):
            more=recheck_artifacts(f,output,p)
            if set(more).intersection(checks):raise DistilError("Overlapping observations")
            checks.update(more)
        result["checks"]=checks
        if result["checks"] and all(x is True for x in result["checks"].values()):
            result["status"]="bounded-artifact-check-pass"
    except Exception as error:
        # Never pass exception messages, paths, drafts or unknown model keys to public logs.
        result["error"]=stage+"_error"
        result["error_type"]=type(error).__name__
    return result

def run(reports,commit,model_name,protocol,out,shard=0,shards=1,revision=1):
    if not 1<=shards<=28 or not 0<=shard<shards:raise DistilError("Invalid artifact shard")
    queue=prepare_queue(reports,commit,model_name,protocol)
    entries=importlib.import_module(MODULES[protocol]).revised_catalogue()
    skills={s["id"]:s for s,_ in entries}
    verified_identity=json.loads(next(Path(reports).glob("*.json")).read_text())["model"]
    identity=installed_model(model_name)
    if identity!=verified_identity:raise DistilError("Model fingerprint differs from passing preflight")
    from scripts.check_business_references import check_references
    fixtures=json.loads(FIXTURES.read_text())
    reference_check=check_references(fixtures,json.loads((ROOT/"docs/qualification-plan-all.json").read_text()))
    if reference_check["distinct_task_contract_inputs"]!=84:raise DistilError("Non-distinct scenarios")
    plan_ids={(r["skill_id"],r["trial"]) for r in queue["trials"]}
    keys={(r["skill_id"],r["trial"]) for r in fixtures}
    if len(keys)!=len(fixtures) or keys!=plan_ids:raise DistilError("Invalid fixture coverage")
    out.mkdir(parents=True,exist_ok=False)
    if revision==1:
        model=LocalModel(model_name,generation_options={"num_predict":768,"temperature":0.1,"num_ctx":4096},think=False)
    else:
        from scripts.business_model import BusinessModel
        model=BusinessModel(model_name)
    results=[]
    for idx,f in enumerate(fixtures):
        if idx%shards!=shard:continue
        sid,t=f["skill_id"],f["trial"]
        p=out/(sid+"-"+str(t));p.mkdir()
        result=execute_trial(f,skills[sid],model,p,revision)
        result["qualification"]="bounded-local-artifact; independent review and remaining plan gates required"
        result["artifact_hashes"]={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in p.iterdir() if f.is_file() and not f.is_symlink()}
        # Publish only known synthetic/reference-matching outputs. Failure artifacts remain private.
        if result["status"]=="bounded-artifact-check-pass" and f.get("executor") not in ("copy","handover"):
            safe=out/"verified-artifacts"/p.name
            safe.mkdir(parents=True)
            for name in result["artifact_hashes"]:shutil.copyfile(p/name,safe/name)
        results.append(result)
        with (out/"progress.jsonl").open("a",encoding="utf-8") as journal:journal.write(canonical(result)+"\n")
        print(canonical(result),flush=True)
    (out/"report.json").write_text(canonical({"model":identity,"execution_commit":os.environ.get("GITHUB_SHA","local"),"preflight_commit":commit,"protocol":protocol,"trials_executed":len(results),"total_implemented":len(fixtures),"remaining_unimplemented":84-len(fixtures),"shard":shard,"shards":shards,"fully_qualified":0,"results":results})+"\n")
    return results

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("reports",type=Path);p.add_argument("--commit",required=True)
    p.add_argument("--model",required=True);p.add_argument("--protocol",required=True);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--shard",type=int,default=0);p.add_argument("--shards",type=int,default=1)
    p.add_argument("--business-revision",type=int,choices=[1,2,3,4,5,6],default=1)
    a=p.parse_args()
    run(a.reports,a.commit,a.model,a.protocol,a.out,a.shard,a.shards,a.business_revision)

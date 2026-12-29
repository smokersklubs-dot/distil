"""Independently verify downloaded closed-choice results; never certify artifacts."""
import argparse
import json
import re
from pathlib import Path
from distil_engine.core import digest, validate_skill
from scripts.qwen_campaign import catalogue

HEX = re.compile(r"[0-9a-f]{64}")
def require(ok, message):
    if not ok:
        raise ValueError(message)

def verify_report(result, skill, cases, commit, model, protocol):
    sid=skill["id"]
    require(result.get("skill_id")==sid and result.get("qualification")=="preflight-only", f"{sid}: identity")
    identity=result.get("model",{})
    require(identity.get("name")==model and HEX.fullmatch(identity.get("digest","")), f"{sid}: model")
    require(result.get("protocol")==protocol, f"{sid}: protocol")
    attempts=result.get("attempts",[])
    require(len(attempts)==1, f"{sid}: attempts")
    attempt=attempts[0]
    report=attempt["report"]
    require(attempt.get("version")==1 and attempt.get("iteration")==0, f"{sid}: version")
    require(report.get("git_sha")==commit and report.get("mode")=="local-model" and report.get("model")==model, f"{sid}: source")
    require(report.get("protocol")==protocol and report.get("model_identity")==identity, f"{sid}: protocol/model identity")
    require(report.get("case_hash")==digest(cases) and report.get("skill_hash")==digest(validate_skill(skill)), f"{sid}: case/skill hash")
    require(report.get("trials")==3 and report.get("qualification")=="preflight", f"{sid}: trial/type")
    require(attempt.get("benchmark_id")==digest({"key":sid,"version":1,"report":report}), f"{sid}: report hash")
    rows=report["results"]
    expected={(i,t,v) for i in range(len(cases)) for t in range(3) for v in ("baseline","skill")}
    require(len(rows)==len(expected) and {(r["case"],r["trial"],r["variant"]) for r in rows}==expected, f"{sid}: missing/duplicate/unexpected rows")
    for row in rows:
        scores=row["checks"]
        require(type(row["match"]) is bool, f"{sid}: match type")
        if "error" in row:
            require(row["error"]=="model_or_output_error" and scores==[] and not row["match"] and "output_hash" not in row, f"{sid}: inconsistent error")
        else:
            require(len(scores)==len(cases[row["case"]]["checks"]) and all(type(x) is bool for x in scores) and row["match"]==all(scores) and HEX.fullmatch(row.get("output_hash","")), f"{sid}: inconsistent checks")
    base=sum(r["variant"]=="baseline" and r["match"] for r in rows)
    aided=sum(r["variant"]=="skill" and r["match"] for r in rows)
    n=len(expected)//2
    errors=sum("error" in r for r in rows)
    require(report["baseline_rate"]==base/n and report["skill_rate"]==aided/n and report["passed"]==(aided==n), f"{sid}: score inconsistency")
    require(result["status"]==("preflight-pass" if report["passed"] else "preflight-fail"), f"{sid}: status inconsistency")
    return {"id":sid,"model_digest":identity["digest"],"baseline_correct":base,"skill_correct":aided,"per_variant":n,"errors":errors,"pass":aided==n and errors==0,"failed_cases":sorted({r["case"] for r in rows if r["variant"]=="skill" and not r["match"]})}

def verify_directory(directory, commit, model, protocol, entries=None):
    skills={s["id"]:(s,json.loads(p.read_text())) for s,p in (catalogue() if entries is None else entries)}
    files=list(Path(directory).glob("*.json"))
    require({p.stem for p in files}==set(skills) and len(files)==28,"Missing/unexpected report files")
    reports=[verify_report(json.loads(p.read_text()),*skills[p.stem],commit,model,protocol) for p in sorted(files)]
    require(len({r["model_digest"] for r in reports})==1,"Mixed model digests")
    return {"commit":commit,"model":model,"protocol":protocol,"qualification":"preflight-only","artifact_qualified":0,"summary":{k:sum(r[k] for r in reports) for k in ("baseline_correct","skill_correct","per_variant","errors","pass")},"reports":reports}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("directory",type=Path);p.add_argument("--commit",required=True)
    p.add_argument("--model",required=True);p.add_argument("--protocol",required=True)
    a=p.parse_args()
    entries=None
    if a.protocol=="full-procedure-editorial-v5":
        from scripts.qwen_campaign_v5 import revised_catalogue
        entries=revised_catalogue()
    if a.protocol=="justified-literal-choice-v6":
        from scripts.qwen_campaign_v6 import revised_catalogue
        entries=revised_catalogue()
    if a.protocol=="full-procedure-qwen14-v7":
        from scripts.qwen_campaign_v7 import revised_catalogue
        entries=revised_catalogue()
    if a.protocol=="independent-option-qwen14-v8":
        from scripts.qwen_campaign_v8 import revised_catalogue
        entries=revised_catalogue()
    if a.protocol=="blind-decision-qwen14-v9":
        from scripts.qwen_campaign_v9 import revised_catalogue
        entries=revised_catalogue()
    verdict=verify_directory(a.directory,a.commit,a.model,a.protocol,entries)
    print(json.dumps(verdict,ensure_ascii=False,indent=2))
    raise SystemExit(0 if verdict["summary"]["pass"]==28 else 1)

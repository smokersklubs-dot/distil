"""Independently verify downloaded closed-choice results; never certify artifacts."""
import argparse
import json
import re
from pathlib import Path
from distil_engine.benchmark import evaluate
from distil_engine.core import digest, validate_skill
from distil_engine.decision import parse_choices
from scripts.qwen_campaign import catalogue

HEX = re.compile(r"[0-9a-f]{64}")
# Fingerprints observed on the original benchmark runners. A tag change needs
# separate review and an explicitly versioned protocol for the new weights.
MODEL_DIGESTS = {
    "qwen3:8b": "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41",
    "qwen3:14b": "bdbd181c33f2ed1b31c972991882db3cf4d192569092138a7d29e973cd9debe8",
}
PROTOCOL_MODELS = {
    "full-procedure-editorial-v5": "qwen3:8b",
    "justified-literal-choice-v6": "qwen3:8b",
    "full-procedure-qwen14-v7": "qwen3:14b",
    "independent-option-qwen14-v8": "qwen3:14b",
    "blind-decision-qwen14-v9": "qwen3:14b",
    "guided-choice-qwen14-v10": "qwen3:14b",
}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def choice_scores(case):
    """Recompute all possible check vectors from the independent case file."""
    _, choices = parse_choices(case["prompt"])
    vectors = {label: evaluate(label, case["checks"]) for label in choices}
    require([label for label, scores in vectors.items() if all(scores)] == [case["reference"]],
            "Case must have exactly one valid, visible reference")
    return {digest(label): scores for label, scores in vectors.items()}

def verify_report(result, skill, cases, commit, model, protocol):
    sid=skill["id"]
    require(result.get("skill_id")==sid and result.get("qualification")=="preflight-only", f"{sid}: identity")
    identity=result.get("model",{})
    require(isinstance(identity,dict) and identity.get("name")==model and
            isinstance(identity.get("digest"),str) and HEX.fullmatch(identity["digest"]), f"{sid}: model")
    if protocol in PROTOCOL_MODELS:
        require(model==PROTOCOL_MODELS[protocol] and identity["digest"]==MODEL_DIGESTS[model],
                f"{sid}: unexpected model or fingerprint for protocol")
    require(result.get("protocol")==protocol, f"{sid}: protocol")
    attempts=result.get("attempts",[])
    require(len(attempts)==1, f"{sid}: attempts")
    attempt=attempts[0]
    report=attempt["report"]
    require(type(attempt.get("version")) is int and attempt["version"]==1 and
            type(attempt.get("iteration")) is int and attempt["iteration"]==0, f"{sid}: version")
    require(report.get("git_sha")==commit and report.get("mode")=="local-model" and report.get("model")==model, f"{sid}: source")
    require(report.get("protocol")==protocol and report.get("model_identity")==identity, f"{sid}: protocol/model identity")
    require(report.get("case_hash")==digest(cases) and report.get("skill_hash")==digest(validate_skill(skill)), f"{sid}: case/skill hash")
    require(type(report.get("trials")) is int and report["trials"]==3 and
            report.get("qualification")=="preflight", f"{sid}: trial/type")
    require(attempt.get("benchmark_id")==digest({"key":sid,"version":1,"report":report}), f"{sid}: report hash")
    rows=report["results"]
    require(isinstance(cases,list) and 1<=len(cases)<=30 and isinstance(rows,list), f"{sid}: case/row type")
    require(all(isinstance(r,dict) and type(r.get("case")) is int and type(r.get("trial")) is int
                and r.get("variant") in ("baseline","skill") for r in rows),f"{sid}: invalid row keys")
    expected={(i,t,v) for i in range(len(cases)) for t in range(3) for v in ("baseline","skill")}
    require(len(rows)==len(expected) and {(r["case"],r["trial"],r["variant"]) for r in rows}==expected, f"{sid}: missing/duplicate/unexpected rows")
    score_table=[choice_scores(case) for case in cases]
    invalid_outputs=0
    for row in rows:
        scores=row["checks"]
        require(type(row["match"]) is bool, f"{sid}: match type")
        if "error" in row:
            require(row["error"]=="model_or_output_error" and scores==[] and not row["match"] and "output_hash" not in row, f"{sid}: inconsistent error")
        else:
            require(isinstance(scores,list) and len(scores)==len(cases[row["case"]]["checks"]) and
                    all(type(x) is bool for x in scores) and row["match"]==all(scores) and
                    isinstance(row.get("output_hash"),str) and HEX.fullmatch(row["output_hash"]), f"{sid}: inconsistent checks")
            actual=score_table[row["case"]].get(row["output_hash"])
            if actual is None:
                # Legacy free-text negative tests may contain a non-choice.
                # Never permit one to pass, even if it is in the baseline.
                require(protocol not in PROTOCOL_MODELS and not row["match"], f"{sid}: unknown choice digest")
                invalid_outputs+=1
            else:
                require(actual==scores, f"{sid}: choice digest disagrees with reported checks")
    base=sum(r["variant"]=="baseline" and r["match"] for r in rows)
    aided=sum(r["variant"]=="skill" and r["match"] for r in rows)
    n=len(expected)//2
    errors=sum("error" in r for r in rows)+invalid_outputs
    require(type(report["passed"]) is bool and type(report["baseline_rate"]) in (int,float) and
            type(report["skill_rate"]) in (int,float) and report["baseline_rate"]==base/n and
            report["skill_rate"]==aided/n and report["passed"]==(aided==n), f"{sid}: score inconsistency")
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
    if a.protocol=="guided-choice-qwen14-v10":
        from scripts.qwen_campaign_v10 import revised_catalogue
        entries=revised_catalogue()
    verdict=verify_directory(a.directory,a.commit,a.model,a.protocol,entries)
    print(json.dumps(verdict,ensure_ascii=False,indent=2))
    raise SystemExit(0 if verdict["summary"]["pass"]==28 else 1)

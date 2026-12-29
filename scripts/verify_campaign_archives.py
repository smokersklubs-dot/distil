"""Recompute a completed Qwen 14B campaign from its original GitHub ZIPs.

Input manifest is the GitHub workflow run's list-artifacts response (no tokens).
Never extract ZIP paths or emit model text. Require the exact 14 x 2 partition.
"""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import re
import zipfile

from distil_engine.core import canonical
from scripts.verify_preflight import require, verify_report


def read_artifact(path, expected, fingerprint):
    raw = path.read_bytes()
    require(not path.is_symlink() and hashlib.sha256(raw).hexdigest() == fingerprint,
            "ZIP hash mismatch")
    with zipfile.ZipFile(path) as archive:
        require(sorted(archive.namelist()) == sorted(expected), "Wrong ZIP partition or duplicate files")
        require(all(0 < i.file_size <= 1000000 for i in archive.infolist()), "Invalid report size")
        return {name: json.loads(archive.read(name)) for name in expected}


def verify(directory, metadata, run_id, commit, version):
    require(type(version) is int and version in (9,10), "Unsupported version")
    require(type(run_id) is int and run_id > 0 and re.fullmatch("[0-9a-f]{40}",commit), "Invalid source")
    module = importlib.import_module("scripts.qwen_campaign_v"+str(version))
    entries = module.revised_catalogue()
    model = "qwen3:14b"
    shards = 14
    expected_names = [f"v{version}-qwen14-{i}" for i in range(shards)]
    artifacts = metadata["artifacts"]
    require(len(entries)==28 and len({s["id"] for s,_ in entries})==28, "Invalid cohort")
    require(len(artifacts)==shards and {a["name"] for a in artifacts}==set(expected_names)
            and len({a["id"] for a in artifacts})==shards,"Missing or duplicate GitHub archives")
    require({p.name for p in directory.glob("*.zip")}=={n+".zip" for n in expected_names},"Unexpected ZIP inventory")
    reports = []
    hashes = []
    generation = dict(module.GENERATION,think=False)
    if hasattr(module,"REASON_GENERATION"):
        generation["reason"]=module.REASON_GENERATION
    for i,name in enumerate(expected_names):
        meta = next(a for a in artifacts if a["name"]==name)
        source = meta.get("workflow_run") or {}
        require(source.get("id")==run_id and source.get("head_sha")==commit,"Wrong run or commit")
        require(re.fullmatch(r"sha256:[0-9a-f]{64}",meta["digest"]), "Missing archive digest")
        fingerprint = meta["digest"][7:]
        subset = entries[i::shards]
        expected = [s["id"]+".json" for s,_ in subset]
        data = read_artifact(directory/(name+".zip"),expected,fingerprint)
        hashes.append({"name":name,"id":meta["id"],"sha256":fingerprint})
        for skill,file in subset:
            content=data[skill["id"]+".json"]
            cases=json.loads(file.read_text())
            receipt=verify_report(content,skill,cases,commit,model,module.PROTOCOL)
            attempt=content["attempts"][0]
            report=attempt["report"]
            require(report.get("generation_policy")==generation, "Unexpected inference settings")
            # Whitelist the stored receipt fields, even on a failed decision.
            rows=[{k:r[k] for k in ("case","trial","variant","checks","match","error","output_hash") if k in r}
                  for r in report["results"]]
            reports.append(dict(receipt,benchmark_id=attempt["benchmark_id"],case_hash=report["case_hash"],
                                skill_hash=report["skill_hash"],rows=rows))
    summary={k:sum(r[k] for r in reports) for k in ("pass","baseline_correct","skill_correct","per_variant","errors")}
    require(summary["per_variant"]==285 and len({r["model_digest"] for r in reports})==1, "Invalid coverage")
    return {"run_id":run_id,"commit":commit,"model":model,"protocol":module.PROTOCOL,
            "qualification":"preflight-only","artifact_qualified":0,"status":"complete",
            "expected_reports":28,"reports_verified":len(reports),"generation_policy":generation,
            "summary":summary,"archive_hashes":hashes,"reports":reports}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    p.add_argument("manifest",type=Path)
    p.add_argument("--commit",required=True)
    p.add_argument("--run-id",required=True,type=int)
    p.add_argument("--version",required=True,type=int)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args()
    evidence=verify(args.directory,json.loads(args.manifest.read_text()),args.run_id,args.commit,args.version)
    args.out.write_text(canonical(evidence)+"\n",encoding="utf-8")
    print(canonical(evidence["summary"]))
    raise SystemExit(0 if evidence["summary"]["pass"]==28 else 1)

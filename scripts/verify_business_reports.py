"""Aggregate actual bounded receipts, never certify entire business skills."""
import argparse
import json
from pathlib import Path
from scripts.qualification_runner_v1 import FIXTURES
from scripts.verify_preflight import require,HEX
from distil_engine.core import digest

def verify(directory,reference):
    expected={(f["skill_id"],f["trial"]):f for f in json.loads(FIXTURES.read_text())}
    files=list(Path(directory).rglob("report.json"))
    require(len(files)==7,"Missing artifact shard report")
    seen=set();shards=set();models=set();passes=0;failures=[]
    for p in files:
        r=json.loads(p.read_text())
        require(r["preflight_commit"]==reference["commit"] and r["protocol"]==reference["protocol"],"Wrong preflight")
        require(r["model"]["name"]==reference["model"] and HEX.fullmatch(r["model"]["digest"]),"Wrong model")
        models.add(r["model"]["digest"])
        require(r["shards"]==7 and 0<=r["shard"]<7 and r["shard"] not in shards,"Invalid shard")
        shards.add(r["shard"])
        require(r["total_implemented"]==84 and r["fully_qualified"]==0 and r["trials_executed"]==len(r["results"]),"Invalid report count")
        for t in r["results"]:
            key=(t["skill_id"],t["trial"])
            require(key in expected and key not in seen,"Duplicate/unexpected business trial")
            seen.add(key);f=expected[key]
            require(t["fixture_hash"]==digest(f["input"]) and t["reference_hash"]==digest(f["expected"]),"Fixture/reference changed")
            ok=bool(t["checks"]) and all(type(x) is bool and x for x in t["checks"].values()) and "error" not in t
            require(t["status"]==("bounded-artifact-check-pass" if ok else "artifact-check-fail"),"Inconsistent verdict")
            if ok:passes+=1
            else:failures.append({"skill_id":key[0],"trial":key[1]})
    require(seen==set(expected) and len(models)==1,"Missing trials or differing model hashes")
    return {"executed":len(seen),"bounded_checks_pass":passes,"failed":failures,"fully_qualified":0}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("directory",type=Path);p.add_argument("reference",type=Path)
    a=p.parse_args();r=verify(a.directory,json.loads(a.reference.read_text()));print(json.dumps(r,indent=2));raise SystemExit(0 if r["bounded_checks_pass"]==84 else 1)

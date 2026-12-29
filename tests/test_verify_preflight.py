import copy
import json
import unittest
from distil_engine.core import Registry, digest
from distil_engine.benchmark import run_benchmark
from scripts.qwen_campaign import catalogue
from scripts.verify_preflight import verify_report
class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.skill,path=catalogue()[0]
        self.cases=json.loads(path.read_text())
        self.model="qwen3:8b"; self.protocol="test-protocol"; self.commit="a"*40
        identity={"name":self.model,"digest":"b"*64}
        registry=Registry(":memory:")
        item=registry.add(self.skill)
        report=run_benchmark(item,self.cases,lambda _: "NOT_A_VALID_CHOICE",self.model,mode="local-model")
        report.update({"git_sha":self.commit,"model_identity":identity,"protocol":self.protocol})
        bid=registry.record_benchmark(item["id"],1,report)
        registry.close()
        self.result={"skill_id":item["id"],"qualification":"preflight-only","protocol":self.protocol,"model":identity,"status":"preflight-fail","attempts":[{"version":1,"iteration":0,"benchmark_id":bid,"report":report}]}
    def verify(self,result):
        return verify_report(result,self.skill,self.cases,self.commit,self.model,self.protocol)
    def rehash(self,result):
        a=result["attempts"][0]
        a["benchmark_id"]=digest({"key":self.skill["id"],"version":1,"report":a["report"]})
    def test_real_fail_not_promoted(self):
        self.assertFalse(self.verify(self.result)["pass"])
    def test_reject_duplicate_even_with_new_digest(self):
        r=copy.deepcopy(self.result)
        rows=r["attempts"][0]["report"]["results"]
        rows[-1]=rows[0];self.rehash(r)
        with self.assertRaises(ValueError):self.verify(r)
    def test_reject_false_match_even_with_new_digest(self):
        r=copy.deepcopy(self.result)
        r["attempts"][0]["report"]["results"][0]["match"]=True;self.rehash(r)
        with self.assertRaises(ValueError):self.verify(r)

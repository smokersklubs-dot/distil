import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
import urllib.error
from pathlib import Path
from distil_engine.core import Registry, DistilError, scan, validate_skill, import_markdown
from distil_engine.benchmark import run_benchmark, evaluate, LocalModel, propose, improve
from distil_engine.interfaces import view, mcp_message
from integrations.ollobu_client import approved_skills
from scripts.qwen_campaign import historical_cohort_paths

def skill(scope="public"):
    return {"id":"test-skill","title":"Write a report","description":"Prepare a report","steps":["Write a clear report"],"checks":["Check output"],"source":"synthetic fixture","scope":scope}

CASES=[{"prompt":"Return OK","reference":"OK","checks":[{"kind":"equals","value":"OK"}]}]

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"test.sqlite3"
        self.reg=Registry(self.path)
    def tearDown(self):
        self.reg.close();self.temp.cleanup()
    def approve_fixture(self, data=None):
        item=self.reg.add(data or skill())
        # Synthetic report exercises gate persistence only; never claimed as a model run.
        report=run_benchmark(item,CASES,lambda _:"OK","test-double",mode="local-model")
        bid=self.reg.record_benchmark(item["id"],item["version"],report)
        return self.reg.review(item["id"],item["version"],"approve","test-reviewer","synthetic fixture",bid)
    def test_import_originals(self):
        cohort=historical_cohort_paths()
        self.assertEqual(len(cohort),13)
        paths=sorted(Path("fiches").resolve().glob("fiche-*.md"))
        self.assertTrue(set(cohort)<=set(paths))
        items=[self.reg.add(import_markdown(p)) for p in paths]
        self.assertEqual(len(items),len(paths))
        self.assertEqual(len({i["id"] for i in items}),len(paths))
        self.assertTrue(all(i["status"]=="candidate" and i["scope"]=="private" for i in items))
        self.assertEqual(view(self.reg,"list",{}),[])
    def test_idempotent(self):
        self.assertEqual(self.reg.add(skill()),self.reg.add(skill()))
    def test_versions(self):
        a=self.reg.add(skill()); b=self.reg.add({**skill(),"title":"Different title"})
        self.assertEqual(b["version"],2)
        self.assertEqual(self.reg.get(a["id"],1),a)
    def test_private_data(self):
        self.assertIn("email",scan("contact: test"+"@example.com"))
        with self.assertRaises(DistilError): self.reg.add({**skill(),"description":"contact: test"+"@example.com"})
    def test_key_detection(self):
        self.assertIn("private_key",scan("-----BEGIN "+"PRIVATE KEY-----"))
    def test_bad_shape(self):
        with self.assertRaises(DistilError): validate_skill({**skill(),"steps":[]})
    def test_invalid_id(self):
        with self.assertRaises(DistilError): validate_skill({**skill(),"id":"../x"})
    def test_search_candidates_hidden(self):
        self.reg.add(skill())
        self.assertEqual(self.reg.search("report"),[])
        self.assertEqual(len(self.reg.search("report",False)),1)
    def test_similarity(self):
        self.reg.add(skill())
        self.reg.add({**skill(),"id":"other-skill"})
        self.assertEqual(self.reg.similar("test-skill")[0]["id"],"other-skill")
    def test_review_needs_proof(self):
        i=self.reg.add(skill())
        with self.assertRaises(DistilError): self.reg.review(i["id"],1,"approve","operator","review")
    def test_simulation_cannot_approve(self):
        i=self.reg.add(skill())
        r=run_benchmark(i,CASES,lambda _:"OK","double")
        b=self.reg.record_benchmark(i["id"],1,r)
        with self.assertRaises(DistilError): self.reg.review(i["id"],1,"approve","operator","review",b)
    def test_reference_must_pass(self):
        i=self.reg.add(skill())
        with self.assertRaises(DistilError): run_benchmark(i,[{**CASES[0],"reference":"NO"}],lambda _:"OK","double")
    def test_benchmark_controls(self):
        i=self.reg.add(skill())
        r=run_benchmark(i,CASES,lambda p:"OK" if "TASK:" in p else "NO","double")
        self.assertEqual(r["baseline_rate"],0)
        self.assertEqual(r["skill_rate"],1)
        self.assertEqual(len(r["results"]),6)
        self.assertNotIn('"output":',json.dumps(r))
    def test_failure_not_green(self):
        i=self.reg.add(skill())
        r=run_benchmark(i,CASES,lambda _:"NO","double")
        self.assertFalse(r["passed"])
    def test_unknown_check(self):
        with self.assertRaises(DistilError): evaluate("OK",[{"kind":"shell","value":"OK"}])
    def test_endpoint_restriction(self):
        with self.assertRaises(DistilError): LocalModel("test","https://example.com/api/generate")
    def test_propose_candidate(self):
        data=propose("Sanitized sample",lambda _:json.dumps(skill()))
        self.assertEqual(self.reg.add(data)["status"],"candidate")
    def test_improve_requires_failure(self):
        i=self.reg.add(skill()); r=run_benchmark(i,CASES,lambda _:"NO","double")
        result=improve(i,r,lambda _:json.dumps({**skill(),"title":"Improved"}))
        self.assertEqual(result["id"],i["id"])
        self.assertEqual(self.reg.add(result)["version"],2)
    def test_review_gate_and_revoke(self):
        i=self.approve_fixture()
        self.assertEqual(view(self.reg,"get",{"id":i["id"]})["status"],"approved")
        self.reg.review(i["id"],1,"revoke","test-reviewer","revoked")
        self.assertEqual(view(self.reg,"list",{}),[])
    def test_private_approved_hidden(self):
        self.approve_fixture(skill("private"))
        self.assertEqual(view(self.reg,"list",{}),[])
        self.assertEqual(len(view(self.reg,"list",{},include_private=True)),1)
    def test_mcp_hidden(self):
        self.reg.add(skill())
        response=mcp_message(self.reg,{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"distil_get","arguments":{"id":"test-skill"}}})
        self.assertIn("error",response)
    def test_mcp_discovery(self):
        r=mcp_message(self.reg,{"jsonrpc":"2.0","id":1,"method":"tools/list"})
        self.assertEqual(len(r["result"]["tools"]),2)
    def test_mcp_read_approved(self):
        self.approve_fixture()
        r=mcp_message(self.reg,{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"distil_search","arguments":{"query":"report"}}})
        self.assertEqual(json.loads(r["result"]["content"][0]["text"])[0]["id"],"test-skill")
    def test_persistence(self):
        self.reg.add(skill())
        other=Registry(self.path)
        try:self.assertEqual(other.get("test-skill")["version"],1)
        finally:other.close()
    def test_local_http_and_adapter(self):
        self.approve_fixture()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        token="x"*40
        proc=subprocess.Popen([sys.executable,"-m","distil_engine","--db",str(self.path),"serve","--port",str(port)],env={**os.environ,"DISTIL_TOKEN":token},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            url=f"http://127.0.0.1:{port}/"
            for _ in range(50):
                try:
                    with urllib.request.urlopen(url,timeout=.2) as r:self.assertIn(b"DISTIL",r.read())
                    break
                except (OSError,urllib.error.URLError):time.sleep(.05)
            else:self.fail("Server failed to start")
            with self.assertRaises(urllib.error.HTTPError) as err:urllib.request.urlopen(url+"v1/skills",timeout=1)
            self.assertEqual(err.exception.code,401)
            self.assertEqual(approved_skills("report",token,port)[0]["id"],"test-skill")
        finally:proc.terminate();proc.wait(timeout=5)

if __name__=="__main__":unittest.main()

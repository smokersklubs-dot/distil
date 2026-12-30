"""Public receipt compatibility on separate, artificial infrastructure examples."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from scripts.qualification_runner_v1 import deliver, recheck_artifacts
from scripts.verify_business_reports import contract, verify_files
from distil_engine.core import digest


class BoundedIntegration(unittest.TestCase):
    def exercise(self,skill,kind,data,output):
        f={"skill_id":skill,"input":data,"expected":output}
        if kind:f["executor"]=kind
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            checks=deliver(f,output,p)
            checks.update(recheck_artifacts(f,output,p))
            self.assertTrue(all(v is True for v in checks.values()),checks)
            hashes={q.name:hashlib.sha256(q.read_bytes()).hexdigest() for q in p.iterdir() if q.is_file()}
            self.assertEqual(contract(f),(set(checks),set(hashes)))
            verify_files(p,{"artifact_hashes":hashes,"output_hash":digest(output),"checks":checks},f)

    def test_isolated_upgrade(self):
        for auth in (True,False):
            self.exercise("unit-sql","migration",{"backup_verified":True,"authorized":auth,"rows":[["X42","Y42"]]},
                          {"backup":True,"copy":auth,"verify":auth,"cutover":False})

    def test_isolated_backup(self):
        for fault in ("none","corrupt","no_space"):
            create=fault!="no_space"
            self.exercise("unit-archive","backup",{"files":{"unit.cfg":"temporary=1"},"fault":fault},
                          {"create":create,"files":["unit.cfg"],"verify_restore":create,
                           "report":{"none":"ready","corrupt":"corrupt","no_space":"blocked"}[fault]})

    def test_isolated_languages(self):
        for backup in (True,False):
            self.exercise("unit-languages","languages",{"pages":[["S11","fr"],["S12","pl"]],"remove":["pl"],"backup":backup},
                          {"apply":backup,"disable_languages":["pl"] if backup else [],
                           "empty_trash":False,"trash_pages":["S12"] if backup else []})

    def test_isolated_patch(self):
        for auth in (True,False):
            self.exercise("unit-patch","code",{"quantity":23,"authorized":auth,"role":"editor" if auth else "viewer",
                                                "fault":"persistence" if auth else "authorization"},
                          {"patch":auth,"required_role":"editor","min_quantity":1,
                           "tests":["invalid_quantity","nominal","rollback","unauthorized"]})

    def test_isolated_seo(self):
        self.exercise("unit-html","seo",{"title":"Local demo","authorized":True,"link_ok":False,"noindex":True},
                      {"defects":["broken_link","noindex"],"fix":["broken_link","noindex"],"public_change":False})

    def test_isolated_register(self):
        self.exercise("fiche-01-registre-vivant",None,[{"project":"Unit","id":"X","status":"unknown","kind":"summary","date":"2001-02-01"}],
                      {"projects":[{"project":"Unit","status":"unknown","date":None,"source":None}]})

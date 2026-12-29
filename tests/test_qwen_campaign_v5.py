import json
import pathlib
import tempfile
import unittest
from distil_engine.core import DistilError
from scripts.qwen_campaign import catalogue
from scripts.qwen_campaign_v5 import revised_catalogue
class RevisionTests(unittest.TestCase):
    def test_preserve_all_case_files_and_checks(self):
        old=catalogue(); new=revised_catalogue()
        self.assertEqual(len(new),28)
        self.assertGreater(sum(a!=b for (a,_),(b,_) in zip(old,new)),0)
        for (a,p),(b,q) in zip(old,new):
            self.assertEqual(p,q)
            for k in ("id","source","scope","qualification","checks"):
                self.assertEqual(a.get(k),b.get(k))
    def test_reject_modified_acceptance_checks(self):
        d,_=catalogue()[0]
        d["checks"]=["Critères insuffisants."]
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)
            (p/(d["id"]+".json")).write_text(json.dumps(d))
            with self.assertRaises(DistilError):revised_catalogue(p)

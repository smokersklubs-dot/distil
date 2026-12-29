import json
import tempfile
import unittest
from pathlib import Path
from scripts.business_seo import enrich
from distil_engine.core import DistilError

class SeoTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        (self.root/"before.html").write_text('<title> </title><a href="missing.html">Unit</a>')
        (self.root/"target.html").write_text('<title>Unit</title>')
        (self.root/"after.html").write_text('<title>Demo</title><a href="target.html">Unit</a>')
        self.case={"input":{"authorized":True}}
        self.model={"defects":["broken_link","missing_title"],"fix":["broken_link","missing_title"]}

    def test_real_status_codes(self):
        self.assertTrue(all(enrich(self.case,self.model,self.root).values()))
        audit=json.loads((self.root/"crawl.json").read_text())
        self.assertEqual([audit[x]["links"][0]["status"] for x in ("before","after")],[404,200])
        self.assertIn("Demo",audit["local_diff"])

    def test_wrong_or_unauthorized_patch(self):
        self.case["input"]["authorized"]=False
        self.model["fix"]=["missing_title"]
        checks=enrich(self.case,self.model,self.root)
        self.assertFalse(checks["http_recheck"])
        self.assertFalse(checks["patch_authorized"])

    def test_external_targets_are_never_requested(self):
        (self.root/"before.html").write_text('<a href="https://unit.invalid">External</a>')
        with self.assertRaises(DistilError):
            enrich(self.case,self.model,self.root)

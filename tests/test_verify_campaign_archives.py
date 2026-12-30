import hashlib
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from scripts.verify_campaign_archives import read_artifact, verify

class ArchiveVerification(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file=Path(tmp.name)/"unit.zip"
    def archive(self,names):
        with warnings.catch_warnings(), zipfile.ZipFile(self.file,"w") as z:
            warnings.simplefilter("ignore",UserWarning)
            for name in names:z.writestr(name,'{"synthetic":true}')
        return hashlib.sha256(self.file.read_bytes()).hexdigest()
    def test_hash_and_inventory(self):
        names=["one.json","two.json"]
        good=self.archive(names)
        self.assertTrue(read_artifact(self.file,names,good)["one.json"]["synthetic"])
        with self.assertRaisesRegex(ValueError,"hash mismatch"):
            read_artifact(self.file,names,"0"*64)
        for entries in (names[:1],names+names[:1],names+["unrelated"],["two.json","../one.json"]):
            with self.assertRaisesRegex(ValueError,"partition"):
                read_artifact(self.file,names,self.archive(entries))
    def test_missing_shards_rejected(self):
        with self.assertRaisesRegex(ValueError,"Missing or duplicate"):
            verify(self.file.parent,{"artifacts":[]},1,"c"*40,10)

import unittest
from unittest.mock import patch
from scripts.qualification_gate import prepare_queue
class QualificationGateTests(unittest.TestCase):
    def test_partial_run_blocked(self):
        with patch("scripts.qualification_gate.verify_directory",return_value={"summary":{"pass":27,"errors":0}}):
            with self.assertRaises(ValueError):
                prepare_queue("fake","commit","qwen3:8b","full-procedure-editorial-v5")
    def test_complete_run_only_prepares_queue(self):
        # Mock only for unit testing. This is not a real inference or artifact.
        with patch("scripts.qualification_gate.verify_directory",return_value={"summary":{"pass":28,"errors":0}}):
            q=prepare_queue("fake","commit","qwen3:8b","full-procedure-editorial-v5")
            self.assertEqual(len(q["trials"]),84)
            self.assertEqual(q["qualified"],0)
            self.assertEqual(q["execution"],"not-started")
            self.assertTrue(all(x["state"]=="reference-required" for x in q["trials"]))

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.qualification_runner_v1 import FIXTURES,prompt_for,same,run
from scripts.qwen_campaign_v6 import revised_catalogue
class RunnerPreparationTests(unittest.TestCase):
    def test_fixture_coverage_and_no_reference_leak(self):
        fixtures=json.loads(FIXTURES.read_text())
        self.assertEqual(len(fixtures),21)
        self.assertEqual(len({(f["skill_id"],f["trial"]) for f in fixtures}),21)
        skills={s["id"]:s for s,_ in revised_catalogue()}
        f=dict(fixtures[0],expected={"canary":"NO_REFERENCE_LEAK"})
        self.assertNotIn("NO_REFERENCE_LEAK",prompt_for(skills[f["skill_id"]],f))
    def test_comparison_rejects_type_confusion(self):
        self.assertFalse(same(True,1))
        self.assertFalse(same(None,0))
        self.assertFalse(same({"x":1,"extra":2},{"x":1}))
    def test_gate_blocks_output_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"artifacts"
            with patch("scripts.qualification_runner_v1.prepare_queue",side_effect=ValueError("blocked")):
                with self.assertRaises(ValueError):run(Path(tmp),"commit","qwen3:8b","justified-literal-choice-v6",out)
            self.assertFalse(out.exists())

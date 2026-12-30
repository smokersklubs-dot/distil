"""Non-generative, offline checks for the method-specific resumption plan."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from distil_engine.core import digest
from integrations import compare_live
from integrations.recheck.report import LEGACY_CODE, SKILL as ANALYTICS
from integrations.targeted import policy, host
from scripts.vps_campaign import prepare, prompt_for, slot

AGENTS = "agents-ia-llmops"


class TargetPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fs, cls.skills, base = prepare()
        cls.first = {"policy": dict(base, code=LEGACY_CODE, tools_image="sha256:" + digest("tool"),
                                   engine_image="sha256:" + digest("engine"))}

    def test_only_procedure_changes(self):
        cases, skills, settings = policy.prepare_target(self.first, AGENTS)
        self.assertEqual([f["trial"] for f in cases], [2, 1, 3])
        self.assertEqual({sid for sid in skills if self.skills[sid] != skills[sid]}, {AGENTS})
        self.assertEqual(settings["target"], 9)
        self.assertEqual(settings["skills"], digest(skills))
        self.assertEqual(settings["business_revision"], 5)
        self.assertEqual(settings["primary_run"], digest(self.first))
        self.assertEqual({slot(f):f for f in cases},
                         {slot(f):f for f in self.fs if f["skill_id"] == AGENTS})
        for f in cases:
            prompt = prompt_for(skills[AGENTS], f, 5)
            self.assertEqual(prompt, prompt_for(skills[AGENTS], dict(f, expected={}), 5))
            self.assertLess(len(prompt), len(prompt_for(self.skills[AGENTS], f, 5)))

    def test_no_analytics_or_unlisted_method(self):
        for sid in (ANALYTICS, "not-a-skill", "../data"):
            with self.assertRaises(ValueError):
                policy.prepare_target(self.first, sid)

    def test_wait_for_analytics_and_live_primary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for n in (1, 2, 3):
                folder = root / "retry" / "qwen" / f"{ANALYTICS}-{n}"
                folder.mkdir(parents=True)
                self.assertFalse(host.ready(root, root/"retry", "qwen"))
                (folder/"receipt.json").touch()
            self.assertFalse(host.ready(root, root/"retry", "qwen"))
            (root/"qwen"/".work-active").mkdir(parents=True)
            self.assertTrue(host.ready(root, root/"retry", "qwen"))
            self.assertFalse(host.ready(root, root/"retry", "venus"))

    def test_comparison_includes_target_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            folders = [Path(tmp)/name for name in ("base", "browser", "new", "targets", "summary")]
            for folder in folders:
                folder.mkdir(mode=0o700)
            one = folders[3] / AGENTS / "qwen" / (AGENTS + "-2")
            one.mkdir(parents=True)
            (one / "receipt.json").touch()
            self.assertEqual(len(compare_live.signature(folders[:-1])), 1)
            with patch("integrations.targeted.report.combine", side_effect=ValueError()) as combine:
                self.assertEqual(compare_live.follow(folders[:-1], folders[-1], 0), 2)
                combine.assert_called_once_with(*folders[:-1])

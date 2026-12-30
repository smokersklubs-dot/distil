"""Offline unit tests. No model or real campaign results."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from distil_engine.core import canonical, digest
from integrations import compare_live
from integrations.targeted import policy, report, video
from integrations.recheck import report as analytics
from scripts import vps_campaign as c


class Synthetic:
    def __init__(self, value):
        self.value, self.calls = value, []

    def __call__(self, prompt, response_format):
        raw = canonical(self.value)
        self.receipt = dict(prompt_eval_count=50, eval_count=25, total_duration=200)
        self.calls.append(dict(receipt=self.receipt, prompt_hash=digest(prompt),
                               schema_hash=digest(response_format), raw_hash=digest(raw)))
        return raw


class VideoQueue(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paths = [Path(tmp.name)/str(n) for n in range(6)]
        for p in self.paths:
            p.mkdir(mode=0o700)
        self.fs, self.skills, base = c.prepare()
        models = {k:dict(bytes=44, files=1, binary_sha256=digest("engine"), sha256=digest(k))
                  for k in c.ROLES}
        self.run = c.manifest(self.paths[0], dict(base, code=analytics.LEGACY_CODE,
            engine_image="sha256:"+digest("engine"), tools_image="sha256:"+digest("tools")), models)
        c.manifest(self.paths[2], dict(analytics.recheck_policy(self.run), code=report.V6_CODE), models)
        self.sid = policy.VIDEO
        self.batch, self.updated, self.cfg = policy.prepare_target(self.run, self.sid)

    def test_same_cases_contract_and_no_prompt_leak(self):
        self.assertEqual(self.cfg["wave"], 3)
        self.assertEqual(self.cfg["target"], 9)
        self.assertEqual({f["trial"] for f in self.batch}, {1,2,3})
        self.assertEqual([k for k in self.updated if self.updated[k]!=self.skills[k]], [self.sid])
        for f in self.batch:
            self.assertIn(f, self.fs)
            skill = self.updated[self.sid]
            self.assertEqual(c.prompt_for(skill, f, 5), c.prompt_for(skill, dict(f, expected=None), 5))

    def test_whole_method_and_no_duplicate(self):
        old = next(f for f in self.batch if f["trial"] == 3)
        for role in c.ROLES:
            c.record(self.paths[0], self.run, role, old, self.skills, Synthetic(old["expected"]))
        for part in report.combine(*self.paths)["models"].values():
            self.assertEqual((part["passed"],part["missing"]), (0,84))
        root = self.paths[-1] / self.sid
        root.mkdir()
        run = c.manifest(root, self.cfg, self.run["models"])
        for f in self.batch:
            c.record(root, run, "qwen", f, self.updated, Synthetic(dict(f["expected"],render=False)))
        self.assertEqual(video.pending(self.paths[-1],"qwen",self.batch), [])
        self.assertEqual(len(video.pending(self.paths[-1],"venus",self.batch)), 3)
        self.assertEqual(len(compare_live.signature(self.paths)), 6)
        model = report.combine(*self.paths)["models"]["qwen"]
        self.assertEqual((model["passed"],len(model["failed"]),model["missing"]), (1,2,81))
        (root / "qwen"/".work-unfinished").mkdir()
        with self.assertRaises(ValueError):
            video.pending(self.paths[-1],"qwen",self.batch)

    def test_previous_policy_is_pinned(self):
        sid = policy.WAVE[0]
        _, _, cfg = policy.prepare_target(self.run, sid)
        folder = self.paths[4]/sid
        folder.mkdir()
        c.manifest(folder, dict(cfg, method_code=report.V2_METHOD), self.run["models"])
        self.assertFalse(report.combine(*self.paths)["all_automated_checks_passed"])
        (self.paths[5]/sid).mkdir()
        with self.assertRaises(ValueError):
            report.combine(*self.paths)

    def test_reject_different_engine(self):
        with patch.object(video,"request",return_value=b'{"data":[{"id":"other"}]}'):
            with self.assertRaises(ValueError):
                video.wait_ready("test","qwen")

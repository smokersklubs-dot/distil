"""Offline negative and positive checks. Synthetic receipts confer no model credit."""
import tempfile
import unittest
from pathlib import Path
from distil_engine.core import canonical, digest
from integrations.targeted import policy, report, host
from integrations.recheck import report as analytics
from integrations import compare_live
from scripts import vps_campaign as c
from scripts.business_revision5 import needs_rewrite_for


class Client:
    def __init__(self, *answers):
        self.answers = iter(answers)
        self.calls = []

    def __call__(self, prompt, response_format):
        raw = canonical(next(self.answers))
        self.receipt = dict(prompt_eval_count=50, eval_count=25, total_duration=200)
        self.calls.append(dict(receipt=self.receipt, prompt_hash=digest(prompt),
                               schema_hash=digest(response_format), raw_hash=digest(raw)))
        return raw


class Wave(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paths = [Path(tmp.name)/str(n) for n in range(5)]
        for p in self.paths:
            p.mkdir(mode=0o700)
        self.primary, _, self.retry, self.first, self.wave = self.paths
        self.fs, self.skills, base = c.prepare()
        models = {k:dict(bytes=44, files=1, binary_sha256=digest("engine"), sha256=digest(k))
                  for k in c.ROLES}
        self.run = c.manifest(self.primary, dict(base, code=analytics.LEGACY_CODE,
            engine_image="sha256:"+digest("engine"), tools_image="sha256:"+digest("tools")), models)
        new = dict(analytics.recheck_policy(self.run), code=report.V6_CODE)
        c.manifest(self.retry, new, models)
        self.agent = policy.SKILLS[0]
        self.batch, self.updated, cfg = policy.prepare_target(self.run, self.agent)
        self.root = self.first / self.agent
        self.root.mkdir()
        self.agent_run = c.manifest(self.root, dict(cfg, code=report.V6_CODE,
                                    method_code=report.V1_METHOD), models)

    def test_exact_draft_kept_and_invalid_plan_rewritten(self):
        for f in self.fs:
            if f.get("executor") != "backup":
                continue
            inp, good = f["input"], f["expected"]
            self.assertTrue(needs_rewrite_for(5, "backup", inp, good))
            self.assertFalse(needs_rewrite_for(7, "backup", inp, good))
            for bad in (dict(good, create=not good["create"]), dict(good, files=[]),
                        dict(good, verify_restore=1), dict(good, report="invalid")):
                self.assertTrue(needs_rewrite_for(7, "backup", inp, bad))

    def test_fixed_assignment_and_second_reply(self):
        for f in self.batch:
            c.record(self.root, self.agent_run, "qwen", f, self.updated, Client(f["expected"]))
        self.assertTrue(host.previous_complete(self.first, "qwen"))
        self.assertFalse(host.previous_complete(self.first, "venus"))
        for sid in policy.WAVE:
            batch, revised, cfg = policy.prepare_target(self.run, sid)
            self.assertEqual(len(batch), 3)
            self.assertEqual([s for s in revised if revised[s]!=self.skills[s]], [sid])
            root = self.wave / sid
            root.mkdir()
            run = c.manifest(root, cfg, self.run["models"])
            for f in batch:
                if f["executor"] != "backup":
                    continue
                good = f["expected"]
                bad = dict(good, create=not good["create"])
                answers = (bad, good) if f["trial"]==2 else (good, bad)
                entry = c.record(root, run, "qwen", f, revised, Client(*answers))
                self.assertEqual(len(entry["calls"]), 2 if f["trial"]==2 else 1)
        result = report.combine(*self.paths)
        self.assertFalse(result["all_automated_checks_passed"])
        qwen = result["models"]["qwen"]
        self.assertEqual((qwen["verified_records"],qwen["passed"],qwen["missing"]), (9,9,75))
        self.assertEqual(len(compare_live.signature(self.paths)), 9)
        self.assertEqual(result["models"]["venus"]["missing"],84)

    def test_no_old_credit_or_extra_slots(self):
        for f in self.fs:
            if f.get("executor")=="backup":
                c.record(self.primary,self.run,"qwen",f,self.skills,Client(f["expected"],f["expected"]))
        self.assertEqual(report.combine(*self.paths)["models"]["qwen"]["verified_records"],0)
        (self.wave/self.agent).mkdir()
        with self.assertRaises(ValueError):
            report.combine(*self.paths)

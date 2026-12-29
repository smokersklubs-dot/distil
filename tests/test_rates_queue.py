"""Synthetic trials only. No credit toward the real comparison."""
from pathlib import Path
import tempfile
import unittest

from distil_engine.core import canonical, digest
from integrations import compare_live
from integrations.recheck import report as analytics
from integrations.targeted import policy, report, video
from scripts import vps_campaign as c
from scripts.business_revision5 import clarification_for, needs_rewrite_for, RATE_METHOD


class Local:
    def __init__(self, *values):
        self.values = iter(values)
        self.calls = []

    def __call__(self, prompt, response_format):
        raw = canonical(next(self.values))
        self.receipt = dict(prompt_eval_count=50, eval_count=25, total_duration=200)
        self.calls.append(dict(receipt=self.receipt, prompt_hash=digest(prompt),
                               schema_hash=digest(response_format), raw_hash=digest(raw)))
        return raw


class Rates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paths = [Path(tmp.name)/str(n) for n in range(7)]
        for p in self.paths:
            p.mkdir(mode=0o700)
        _, self.skills, base = c.prepare()
        models = {k:dict(bytes=44, files=1, binary_sha256=digest("engine"), sha256=digest(k))
                  for k in c.ROLES}
        self.run = c.manifest(self.paths[0], dict(base, code=analytics.LEGACY_CODE,
            engine_image="sha256:"+digest("engine"), tools_image="sha256:"+digest("tools")), models)
        self.v6 = c.manifest(self.paths[2], dict(analytics.recheck_policy(self.run),
                            code=report.V6_CODE), models)
        self.batch, self.updated, cfg = policy.prepare_rates(self.run)
        self.root = self.paths[-1] / analytics.SKILL
        self.root.mkdir()
        self.v8 = c.manifest(self.root, cfg, models)

    def test_numeric_instruction_without_examples_or_answer(self):
        for f in self.batch:
            prompt = c.prompt_for(self.skills[analytics.SKILL], f, 8)
            self.assertEqual(prompt,c.prompt_for(self.skills[analytics.SKILL], dict(f,expected={}),8))
            self.assertEqual(self.skills, self.updated)
            self.assertIn(RATE_METHOD, prompt)
            draft = dict(f["expected"], conversion_rate=None)
            for rev in (6,8):
                self.assertEqual(needs_rewrite_for(rev,analytics.SKILL,f["input"],draft),
                                 f["input"]["visits"] > 0)
            hint = clarification_for(8,analytics.SKILL,f["input"],draft)
            if f["input"]["visits"]:
                self.assertIn(RATE_METHOD,hint)
                self.assertFalse(any(c.isdigit() for c in hint))
            else:
                self.assertEqual(hint, "")
        with self.assertRaises(ValueError):
            c.review_revision(self.v8,dict(skill_id=policy.VIDEO))

    def test_old_pass_excluded_new_error_counted_no_selection(self):
        for f in self.batch:
            c.record(self.paths[2],self.v6,"qwen",f,self.skills,Local(f["expected"]))
        q = report.combine(*self.paths)["models"]["qwen"]
        self.assertEqual((q["verified_records"],q["missing"],q["recheck"]["passed"]),(0,84,0))
        for f in self.batch:
            empty = dict(f["expected"], conversion_rate=None)
            final = empty if f["trial"]==2 else f["expected"]
            record = c.record(self.root,self.v8,"qwen",f,self.skills,Local(empty,final))
            self.assertEqual(len(record["calls"]),2 if f["input"]["visits"] else 1)
        result = report.combine(*self.paths)
        self.assertFalse(result["all_automated_checks_passed"])
        q = result["models"]["qwen"]
        self.assertEqual((q["verified_records"],q["missing"],q["recheck"]["passed"]),(3,81,2))
        self.assertEqual(q["failed"][0]["fields"],["conversion_rate"])
        self.assertEqual(len(compare_live.signature(self.paths)),6)
        self.assertEqual(video.pending(self.paths[-1],"qwen",self.batch),[])
        self.assertEqual(len(video.pending(self.paths[-1],"venus",self.batch)),3)
        prior = self.paths[2]/"qwen"/c.slot(self.batch[0])/"answers.json"
        prior.write_text("[]")
        with self.assertRaises(ValueError):
            report.combine(*self.paths)

    def test_old_methods_match_pinned_sources(self):
        for skill in policy.WAVE + (policy.VIDEO,):
            _, _, cfg = policy.prepare_target(self.run,skill)
            root = self.paths[5 if skill==policy.VIDEO else 4]/skill
            root.mkdir()
            c.manifest(root, dict(cfg,code=report.V23_CODE,
                method_code=report.V3_METHOD if skill==policy.VIDEO else report.V2_METHOD),self.run["models"])
        self.assertEqual(report.combine(*self.paths)["models"]["qwen"]["missing"],84)
        (self.paths[-1]/policy.VIDEO).mkdir()
        with self.assertRaises(ValueError):
            report.combine(*self.paths)

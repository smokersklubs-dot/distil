"""Offline regression checks for whole-block replacement, with no qualification credit."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from distil_engine.core import canonical, digest
from integrations import compare_live
from integrations.recheck import report as analytics
from integrations.targeted import policy, report, video, host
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


class Fields(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paths = [Path(tmp.name)/str(n) for n in range(8)]
        for p in self.paths:
            p.mkdir(mode=0o700)
        self.fixtures, self.skills, base = c.prepare()
        models = {k:dict(bytes=44, files=1, binary_sha256=digest("engine"), sha256=digest(k))
                  for k in c.ROLES}
        self.run = c.manifest(self.paths[0], dict(base, code=analytics.LEGACY_CODE,
            engine_image="sha256:"+digest("engine"), tools_image="sha256:"+digest("tools")), models)
        c.manifest(self.paths[2], dict(analytics.recheck_policy(self.run), code=report.V6_CODE), models)
        directory = self.paths[6]/analytics.SKILL
        directory.mkdir()
        c.manifest(directory, dict(policy.prepare_rates(self.run)[2], code=report.V8_CODE,
                                   method_code=report.V8_METHOD), models)

    def test_exact_cases_and_no_examples(self):
        for sid in policy.FIELDS:
            batch, skills, conf = policy.prepare_target(self.run, sid, fields=True)
            self.assertEqual((conf["wave"],conf["business_revision"],conf["target"]), (5,5,9))
            self.assertEqual([s for s in skills if skills[s]!=self.skills[s]], [sid])
            self.assertEqual({c.slot(f):f for f in batch},
                             {c.slot(f):f for f in self.fixtures if f["skill_id"]==sid})
            for f in batch:
                self.assertEqual(c.prompt_for(skills[sid],f,5),
                                 c.prompt_for(skills[sid],dict(f,expected={}),5))
                data = f["input"]
                for token in ([data["next"]] if "next" in data else [r[0] for r in data["platforms"]]):
                    self.assertNotIn(token, canonical(policy.method(sid,fields=True)))
        with self.assertRaises(ValueError):
            policy.prepare_target(self.run,policy.VIDEO,fields=True)

    def test_pending_supersedes_all_roles_and_history_is_verified(self):
        sid = policy.FIELDS[0]
        batch, old, conf = policy.prepare_target(self.run,sid)
        first = self.paths[4]/sid
        first.mkdir()
        old_run = c.manifest(first,dict(conf,code=report.V23_CODE,method_code=report.V2_METHOD),
                             self.run["models"])
        for role in c.ROLES:
            for f in batch:
                c.record(first,old_run,role,f,old,Synthetic(f["expected"]))
        for model in report.combine(*self.paths)["models"].values():
            self.assertEqual((model["passed"],model["missing"]), (0,84))
        root = self.paths[7]/sid
        root.mkdir()
        batch, skills, conf = policy.prepare_target(self.run,sid,fields=True)
        run = c.manifest(root,conf,self.run["models"])
        for f in batch:
            output = f["expected"]
            if f["trial"]==3:
                output = dict(output,new_ids=output["rejected_ids"],rejected_ids=[])
            c.record(root,run,"venus",f,skills,Synthetic(output))
        status = report.combine(*self.paths)["models"]["venus"]
        self.assertEqual((status["passed"],len(status["failed"]),status["missing"]), (2,1,81))
        self.assertEqual(len(compare_live.signature(self.paths)),12)
        self.assertEqual(video.pending(self.paths[7],"venus",batch),[])
        self.assertEqual(len(video.pending(self.paths[7],"muse",batch)),3)
        (first/"qwen"/c.slot(batch[0])/"answers.json").write_text("[]")
        with self.assertRaises(ValueError):
            report.combine(*self.paths)

    def test_changed_action_fails_even_with_correct_message(self):
        sid = policy.FIELDS[1]
        batch, skills, conf = policy.prepare_target(self.run,sid,fields=True)
        root = self.paths[7]/sid
        root.mkdir()
        run = c.manifest(root,conf,self.run["models"])
        f = next(f for f in batch if f["trial"]==2)
        value = dict(f["expected"],next_action="different",
                     message="Le projet est bloqué. Il faut corriger le problème.")
        c.record(root,run,"muse",f,skills,Synthetic(value))
        model = report.combine(*self.paths)["models"]["muse"]
        self.assertEqual(model["failed"][0]["fields"],["next_action"])
        self.assertEqual(model["missing"],83)

    def test_worker_switch_and_queue_boundaries(self):
        sid = policy.FIELDS[0]
        for revised in (False,True):
            cfg = policy.prepare_target(self.run,sid,fields=revised)[2]
            with patch.object(host.subprocess,"Popen") as popen:
                proc = popen.return_value.__enter__.return_value
                proc.stdout.readline.return_value = b""
                host.sandbox(self.paths[0], self.paths[7], cfg, "qwen", "unused", sid)
                cmd = popen.call_args.args[0]
                self.assertIn("--network=none",cmd)
                self.assertEqual("--fields" in cmd,revised)
        (self.paths[7]/policy.VIDEO).mkdir()
        with self.assertRaises(ValueError):
            report.combine(*self.paths)

    def handover_scope(self):
        target = self.paths[0].parent/"handover"
        target.mkdir(mode=0o700)
        self.paths.append(target)
        batch, catalogue, cfg = policy.prepare_target(self.run, policy.HANDOVER)
        root = target/policy.HANDOVER
        root.mkdir()
        return batch, catalogue, root, c.manifest(root, cfg, self.run["models"])

    def test_handover_keeps_tasks_and_permissions_independent(self):
        batch, catalogue, root, run = self.handover_scope()
        self.assertEqual((run["policy"]["wave"],run["policy"]["target"]), (6,9))
        self.assertEqual([s for s in catalogue if catalogue[s]!=self.skills[s]], [policy.HANDOVER])
        self.assertEqual([f["trial"] for f in batch],[2,1,3])
        for f in batch:
            self.assertIn(f,self.fixtures)
            method = catalogue[policy.HANDOVER]
            self.assertEqual(c.prompt_for(method,f,5),c.prompt_for(method,dict(f,expected=None),5))
        with patch.object(host.subprocess,"Popen") as popen:
            proc = popen.return_value.__enter__.return_value
            proc.stdout.readline.return_value = b""
            host.sandbox(self.paths[0],root.parent,run["policy"],"venus","unused",policy.HANDOVER)
            cmd = popen.call_args.args[0]
            self.assertIn("--network=none",cmd)
            self.assertEqual(cmd[-1],policy.HANDOVER)

    def test_handover_excludes_old_success_and_preserves_new_failure(self):
        batch, catalogue, root, run = self.handover_scope()
        for role in c.ROLES:
            for f in batch:
                c.record(self.paths[0],self.run,role,f,self.skills,Synthetic(f["expected"]))
        for model in report.combine(*self.paths)["models"].values():
            self.assertEqual((model["verified_records"],model["missing"]), (0,84))
        for f in batch:
            output = f["expected"]
            if f["trial"] == 2:
                output = dict(output,shareable_fields=sorted(output["shareable_fields"]+["records"]))
            c.record(root,run,"venus",f,catalogue,Synthetic(output))
        status = report.combine(*self.paths)["models"]["venus"]
        self.assertEqual((status["passed"],len(status["failed"]),status["missing"]), (2,1,81))
        self.assertEqual(len(compare_live.signature(self.paths)),12)
        self.assertEqual(video.pending(root.parent,"venus",batch),[])
        name = c.slot(batch[0])
        self.assertFalse((root/"venus"/name/"artifacts"/name/"handover.json").exists())
        (self.paths[0]/"qwen"/name/"answers.json").write_text("[]")
        with self.assertRaises(ValueError):
            report.combine(*self.paths)

    def test_handover_rejects_unapproved_artifact_even_with_valid_decision(self):
        batch, catalogue, root, run = self.handover_scope()
        f = batch[0]
        c.record(root,run,"qwen",f,catalogue,Synthetic(f["expected"]))
        report._check_handovers(root,batch)
        name = c.slot(f)
        path = root/"qwen"/name/"artifacts"/name/"handover.json"
        data = report.read_json(path)
        self.assertEqual(sorted(data),sorted(f["input"]["allowed"]))
        path.write_text(canonical(dict(data,extra=None))+"\n")
        with self.assertRaises(ValueError):
            report._check_handovers(root,batch)

    def test_handover_pins_preceding_fields_and_rejects_foreign_directories(self):
        self.handover_scope()
        for sid in policy.FIELDS:
            root = self.paths[7]/sid
            root.mkdir()
            cfg = policy.prepare_target(self.run,sid,fields=True)[2]
            c.manifest(root,dict(cfg,code=report.V8_CODE,method_code=report.FIELDS_METHOD),
                       self.run["models"])
        self.assertEqual(report.combine(*self.paths)["models"]["muse"]["missing"],84)
        (self.paths[8]/policy.VIDEO).mkdir()
        with self.assertRaises(ValueError):
            report.combine(*self.paths)

    def migration_scope(self):
        # This synthetic setup must represent a separate historical run.
        self.paths.append(self.paths[0].parent/"prior-handover")
        prior = self.paths[8]/policy.HANDOVER
        prior.mkdir(mode=0o700,parents=True)
        old = policy.prepare_target(self.run,policy.HANDOVER)[2]
        c.manifest(prior,dict(old,code=report.V8_CODE,method_code=report.HANDOVER_METHOD),
                   self.run["models"])
        target = self.paths[0].parent/"migration"
        target.mkdir(mode=0o700)
        self.paths.append(target)
        batch, catalogue, cfg = policy.prepare_target(self.run,policy.MIGRATION)
        root = target/policy.MIGRATION
        root.mkdir()
        return batch, catalogue, root, c.manifest(root,cfg,self.run["models"])

    def test_isolated_migration_scope(self):
        batch, catalogue, root, run = self.migration_scope()
        self.assertEqual((run["policy"]["wave"],run["policy"]["business_revision"],
                          run["policy"]["target"]),(7,5,9))
        self.assertEqual({c.slot(f):f for f in batch},
                         {c.slot(f):f for f in self.fixtures if f["skill_id"]==policy.MIGRATION})
        self.assertEqual([s for s in catalogue if catalogue[s]!=self.skills[s]],[policy.MIGRATION])
        for f in batch:
            method = catalogue[policy.MIGRATION]
            self.assertEqual(c.prompt_for(method,f,5),c.prompt_for(method,dict(f,expected=None),5))
        with patch.object(host.subprocess,"Popen") as popen:
            proc = popen.return_value.__enter__.return_value
            proc.stdout.readline.return_value = b""
            host.sandbox(self.paths[0],root.parent,run["policy"],"venus","unused",policy.MIGRATION)
            cmd = popen.call_args.args[0]
            self.assertIn("--network=none",cmd)
            self.assertEqual(cmd[-1],policy.MIGRATION)

    def test_migration_supersedes_whole_block_and_preserves_refusal(self):
        batch, catalogue, root, run = self.migration_scope()
        for role in c.ROLES:
            for f in batch:
                c.record(self.paths[0],self.run,role,f,self.skills,Synthetic(f["expected"]))
        for model in report.combine(*self.paths)["models"].values():
            self.assertEqual((model["verified_records"],model["missing"]), (0,84))
        for f in batch:
            c.record(root,run,"venus",f,catalogue,
                     Synthetic(dict(f["expected"],copy=False,verify=False)))
            c.record(root,run,"qwen",f,catalogue,Synthetic(f["expected"]))
        models = report.combine(*self.paths)["models"]
        self.assertEqual((models["qwen"]["passed"],models["qwen"]["skills_3_of_3"]),(3,1))
        self.assertEqual((models["venus"]["passed"],len(models["venus"]["failed"])),(2,1))
        self.assertEqual(models["muse"]["missing"],84)
        self.assertEqual(len(compare_live.signature(self.paths)),15)
        self.assertEqual(video.pending(root.parent,"venus",batch),[])
        (self.paths[0]/"qwen"/c.slot(batch[0])/"answers.json").write_text("[]")
        with self.assertRaises(ValueError):
            report.combine(*self.paths)

    def test_migration_detects_changed_relation_with_same_count(self):
        import sqlite3
        from contextlib import closing
        batch, catalogue, root, run = self.migration_scope()
        f = next(f for f in batch if f["input"]["authorized"] and f["input"]["backup_verified"])
        c.record(root,run,"qwen",f,catalogue,Synthetic(f["expected"]))
        report._check_migrations(root,batch)
        name = c.slot(f)
        path = root/"qwen"/name/"artifacts"/name/"migration-recovery.sqlite3"
        with closing(sqlite3.connect(path)) as db:
            db.execute("UPDATE crm SET product=?", ("different",))
            db.commit()
        with self.assertRaises(ValueError):
            report._check_migrations(root,batch)

    def test_migration_rejects_destination_without_permission_and_foreign_lot(self):
        batch, catalogue, root, run = self.migration_scope()
        f = next(f for f in batch if not f["input"]["authorized"])
        c.record(root,run,"muse",f,catalogue,Synthetic(f["expected"]))
        report._check_migrations(root,batch)
        name = c.slot(f)
        (root/"muse"/name/"artifacts"/name/"destination.sqlite3").touch()
        with self.assertRaises(ValueError):
            report._check_migrations(root,batch)
        (root.parent/policy.HANDOVER).mkdir()
        with self.assertRaisesRegex(ValueError,"Invalid migration queue"):
            report.combine(*self.paths)

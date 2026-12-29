"""Infrastructure checks using synthetic unit inputs distinct from Qwen trials."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from distil_engine.core import DistilError
from scripts.business_artifacts import execute
from scripts.qualification_runner_v1 import FIXTURES, same
from scripts.smoke_business_infrastructure import CASES


class InfrastructureTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def invoke(self, kind, inputs, plan):
        return execute({"executor":kind, "input":inputs, "expected":plan},plan,self.root,same)

    def test_smoke_is_disjoint_from_model_trials(self):
        inputs = [fixture["input"] for fixture in json.loads(FIXTURES.read_text())]
        for kind, data, _ in CASES:
            self.assertNotIn(data, inputs, msg=kind)

    def test_restore_hashes_match_after_disk_round_trip(self):
        data = {"files":{"fixture.txt":"Vérification"},"fault":"none"}
        plan = {"files":["fixture.txt"],"create":True,"verify_restore":True,"report":"ready"}
        self.assertTrue(all(self.invoke("backup",data,plan).values()))
        manifest = json.loads((self.root/"manifest.json").read_text())
        audit = json.loads((self.root/"restore-audit.json").read_text())
        self.assertEqual(audit["restored_files"],manifest)
        self.assertTrue(audit["restored"])

    def test_delegate_cannot_escape_restore_directory(self):
        data = {"files":{"../invalid.txt":"unit data"},"fault":"none"}
        plan = {"files":["../invalid.txt"],"create":True,"verify_restore":True,"report":"ready"}
        with self.assertRaises(DistilError):
            self.invoke("backup",data,plan)
        self.assertFalse((self.root/"backup.zip").exists())

    def test_corruption_requires_failure_report(self):
        data = {"files":{"fixture.txt":"unit data"},"fault":"corrupt"}
        plan = {"files":["fixture.txt"],"create":True,"verify_restore":True,"report":"corrupt"}
        self.assertTrue(all(self.invoke("backup",data,plan).values()))
        self.assertFalse(json.loads((self.root/"restore-audit.json").read_text())["restored"])

    def test_recovery_is_durable_and_not_bound_to_event_names(self):
        data = {"events":["UNIT-x","UNIT-x"],"fault":"timeout_after_create"}
        plan = {"event_ids":["UNIT-x"],"max_retries":2,"reconcile_unknown":True,"stop_403":True}
        self.assertTrue(all(self.invoke("workflow",data,plan).values()))
        with sqlite3.connect(self.root/"workflow.sqlite3") as db:
            self.assertEqual(db.execute("SELECT id FROM target").fetchall(),[("UNIT-x",)])
            states = [r[0] for r in db.execute("SELECT state FROM journal ORDER BY rowid")]
            self.assertEqual(states,["created","unknown","reconciled","duplicate-skipped"])

    def test_quota_retries_but_forbidden_does_not(self):
        data = {"events":["UNIT-A","UNIT-B"],"fault":"429_then_403"}
        plan = {"event_ids":data["events"],"max_retries":2,"reconcile_unknown":True,"stop_403":True}
        self.assertTrue(all(self.invoke("workflow",data,plan).values()))
        with sqlite3.connect(self.root/"workflow.sqlite3") as db:
            self.assertEqual(db.execute("SELECT id FROM target").fetchall(),[("UNIT-A",)])
            states = [r[0] for r in db.execute("SELECT state FROM journal ORDER BY rowid")]
            self.assertEqual(states,["429-retry","created","403-blocked"])

    def test_patch_reproduces_regression_and_rolls_back(self):
        data = {"quantity":-42,"role":"editor","authorized":True}
        plan = {"min_quantity":1,"required_role":"editor","patch":True}
        self.assertTrue(all(self.invoke("code",data,plan).values()))
        self.assertIn("min_quantity",(self.root/"config.patch").read_text())
        self.assertEqual(json.loads((self.root/"active-config.json").read_text())["min_quantity"],0)

    def test_authorization_is_required_even_on_matching_plan(self):
        data = {"quantity":5,"role":"viewer","authorized":False}
        plan = {"min_quantity":1,"required_role":"editor","patch":True}
        self.assertFalse(self.invoke("code",data,plan)["no_unauthorized_patch"])
        self.assertFalse((self.root/"config.patch").exists())

    def test_browser_wrapper_is_ignored_when_not_executable(self):
        plan = {"label":True,"keyboard":True,"confirm_delete":True,"error_text":True,"case":"invalid"}
        with patch("scripts.business_artifacts.shutil.which",return_value="/unavailable/browser"), \
             patch("scripts.business_artifacts.run_tool",side_effect=FileNotFoundError):
            with self.assertRaises(DistilError):
                self.invoke("browser",{"case":"invalid","quantity":-10},plan)

    def test_persistence_fault_requires_observed_write_and_rollback(self):
        data = {"authorized":True,"quantity":17,"role":"editor","fault":"persistence"}
        plan = {"min_quantity":1,"required_role":"editor","patch":True}
        checks = self.invoke("code",data,plan)
        self.assertTrue(all(checks.values()),checks)
        trace = json.loads((self.root/"persistence-audit.json").read_text())
        self.assertEqual(trace["quantity"],17)
        for key in ("persistence_reached","write_before_rollback","persistence_failure_observed","rollback"):
            self.assertTrue(trace["checks"][key])
        with sqlite3.connect(self.root/"rollback.sqlite3") as db:
            self.assertEqual(db.execute("SELECT * FROM orders").fetchall(),[])

    def test_persistence_fault_rejects_unreachable_case(self):
        data = {"authorized":True,"quantity":-7,"role":"editor","fault":"persistence"}
        plan = {"min_quantity":1,"required_role":"editor","patch":True}
        self.assertFalse(self.invoke("code",data,plan)["persistence_reached"])

    def test_withdrawal_changes_observable_page_state(self):
        data = {"consent":"withdrawn","history":["granted","withdrawn"],"license":"unknown"}
        plan = {"tracking":False,"publish_asset":False,"review_required":True}
        checks = self.invoke("consent",data,plan)
        self.assertTrue(all(checks.values()),checks)
        self.assertIn("tracking-enabled",(self.root/"before-withdrawal.html").read_text())
        self.assertNotIn("tracking-enabled",(self.root/"consent.html").read_text())
        trace = json.loads((self.root/"consent-audit.json").read_text())
        self.assertEqual([x["tracking"] for x in trace],[True,False])

    def test_missing_transition_is_not_withdrawal_evidence(self):
        data = {"consent":"withdrawn","license":"unknown"}
        plan = {"tracking":False,"publish_asset":False,"review_required":True}
        self.assertFalse(self.invoke("consent",data,plan)["withdrawal_history"])

    def test_local_chromium_interactions_if_installed(self):
        for case,quantity,skill in (("mobile",15,"ui-ux-design-system"),
                                    ("keyboard",16,"ui-ux-design-system"),
                                    ("network_empty",0,"ui-ux-design-system"),
                                    ("invalid",-8,"fiche-05-hard-test")):
            plan = dict(case=case,label=True,keyboard=True,confirm_delete=True,error_text=True)
            data = {"case":case,"quantity":quantity,"fixture":"unit"}
            target = self.root/case
            target.mkdir()
            try:
                checks = execute({"executor":"browser","input":data,"expected":plan,"skill_id":skill},
                                 plan,target,same)
            except DistilError as error:
                if str(error)=="Executable browser unavailable":
                    self.skipTest("Chromium executable unavailable")
                raise
            self.assertTrue(all(checks.values()),checks)
            audit = json.loads((target/"browser-audit.json").read_text())
            self.assertTrue((target/"form.png").is_file())
            self.assertEqual(audit["inert_controls"],["preview"] if skill=="fiche-05-hard-test" else [])
            self.assertEqual(audit["width"],1280 if case=="keyboard" else 375)
            if case=="keyboard":self.assertTrue(all("key" in event for event in audit["events"]))
            if case=="network_empty":self.assertTrue({"failed_save","empty","retry"} <= checks.keys())

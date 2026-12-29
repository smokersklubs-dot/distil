import unittest
from scripts.business_feedback import feedback, supplement, POLICIES
from scripts.business_review import REVIEW


class FeedbackTests(unittest.TestCase):
    def test_policies_only_on_reviewed_domains(self):
        self.assertTrue(set(POLICIES)<=set(REVIEW))

    def test_backup_causality(self):
        draft={"create":False,"verify_restore":True,"report":"corrupt"}
        self.assertTrue(feedback("backup",{"fault":"corrupt"},draft))
        self.assertFalse(draft["create"])
        self.assertEqual(feedback("backup",{"fault":"no_space"},{"create":False,"report":"blocked"}),[])

    def test_uncovered_repair_without_answer_injection(self):
        draft={"defects":["UNIT_ISSUE"],"fix":[]}
        hints=feedback("seo",{"authorized":True},draft)
        self.assertTrue(hints)
        self.assertNotIn("UNIT_ISSUE",str(hints))
        self.assertEqual(feedback("seo",{"authorized":False},draft),[])
        self.assertEqual(draft["fix"],[])

    def test_unknown_domain_does_not_change_prompt(self):
        self.assertEqual(supplement("no-domain",{},{}),"")

    def test_domain_diagnostics_are_independent(self):
        for key,data,draft in [
            ("consent",{"license":"unknown","consent":"granted"},{"tracking":False,"publish_asset":False}),
            ("copy",{"language":"fr+en"},{"draft":"Visuel de test"}),
            ("seo",{"authorized":False,"link_ok":False,"title":"Test","noindex":False},{"defects":[],"fix":[]}),
            ("fiche-01-registre-vivant",[{"project":"Unit","kind":"summary"}],
             {"projects":[{"project":"Unit","status":"verified","date":None,"source":None}]})]:
            with self.subTest(key=key):
                self.assertTrue(feedback(key,data,draft))
                self.assertNotIn("Unit",str(feedback(key,data,draft)))

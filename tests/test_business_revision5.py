import unittest
from scripts.business_revision5 import clarify

class DomainReview(unittest.TestCase):
    def test_isolate_currency_without_returning_correct_rate(self):
        inputs=[{"currency":"CAD"},{"currency":"GBP"}]
        draft={"currencies":{"GBP":{"margin":20,"revenue":80,"margin_rate":0.18},
                             "CAD":{"margin":18,"revenue":90,"margin_rate":0.20}}}
        note=clarify("finance-gestion-business",inputs,draft)
        self.assertIn("GBP",note)
        self.assertNotIn("CAD",note)
        self.assertNotIn("0.25",note)
        self.assertEqual(draft["currencies"]["GBP"]["margin_rate"],0.18)

    def test_separate_permissions_without_assigning_flags(self):
        note=clarify("consent",{"consent":"withdrawn","license":"known"},{})
        self.assertIn("withdrawn",note)
        self.assertIn("known",note)
        self.assertNotIn("true",note)
        self.assertNotIn("false",note)

    def test_no_draft_or_private_text_appended(self):
        self.assertNotIn("PRIVATE",clarify("copy",{"language":"fr+en"},{"draft":"PRIVATE"}))

    def test_action_depends_on_actual_draft_and_scope(self):
        from scripts.business_revision5 import needs_rewrite
        source={"authorized":True,"link_ok":True,"title":"Workshop","noindex":False}
        self.assertFalse(needs_rewrite("seo",source,{"defects":[],"fix":[]}))
        self.assertTrue(needs_rewrite("seo",dict(source,title=""),{"defects":[],"fix":[]}))
        self.assertTrue(needs_rewrite("copy",{"language":"fr+en"},{"draft":"Unit"}))
        self.assertTrue(needs_rewrite("backup",{},{}))

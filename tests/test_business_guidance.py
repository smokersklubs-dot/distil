import json
import unittest
from scripts.qualification_runner_v1 import prompt_for, FIXTURES
from scripts.qwen_campaign_v10 import revised_catalogue
from scripts.business_guidance import NOTES
from distil_engine.core import DistilError

class MethodTests(unittest.TestCase):
    def test_revision_is_domain_level_and_blind(self):
        skills={s["id"]:s for s,p in revised_catalogue()}
        additions={}
        for f in json.loads(FIXTURES.read_text()):
            skill=skills[f['skill_id']]
            base=prompt_for(skill,f)
            revised=prompt_for(skill,f,2)
            altered={**f,"expected":{"private":"HIDDEN"},"trial":77}
            self.assertEqual(revised,prompt_for(skill,altered,2))
            self.assertTrue(revised.startswith(base))
            added=revised[len(base):]
            self.assertEqual(added,additions.setdefault(f['skill_id'],added))
            self.assertEqual(bool(added),f['skill_id'] in NOTES or f.get('executor') in NOTES)
            self.assertNotIn("HIDDEN",revised)
        self.assertEqual(len(additions),28)
        with self.assertRaises(DistilError):
            prompt_for(skill,f,99)

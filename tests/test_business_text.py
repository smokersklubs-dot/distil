"""Tests on isolated examples, without a model or the 84 qualification inputs."""
import unittest
from scripts.qualification_runner_v1 import strict_json
from scripts.business_text import text_checks
from distil_engine.core import DistilError

class BusinessTextTests(unittest.TestCase):
    def test_strict_json(self):
        for body in ('{"x":0,"x":1}', '{"y":NaN}', '{"x":1e9999}', 'null', '[]', '{"x":{"u":0,"u":true}}'):
            with self.subTest(body=body), self.assertRaises((DistilError,ValueError)):
                strict_json(body)

    def test_bilingual_draft(self):
        f={"executor":"copy","input":{"language":"fr+en"}}
        fr="Notre assistance standard est assurée en semaine. Demandez votre devis."
        en="Our standard support is available on weekdays. Request a quote."
        def check(text):
            return all(text_checks(f,{"draft":text}).values())
        self.assertTrue(check(fr+"\n"+en))
        for bad in (en,fr,fr+"\n"+fr,en+"\n"+fr,fr+"\n"+en+" 24/7",fr+"\n"+en+" Free!",
                    fr+"\n"+"Our standard weekday support. Quote on request.",fr+"\n"+en+" https://unit.invalid"):
            self.assertFalse(check(bad))

    def test_handover_must_state_fact_and_next_step(self):
        f={"executor":"handover","input":{"proof":"blocked","next":"fix_error"}}
        def check(text):
            return all(text_checks(f,{"message":text}).values())
        self.assertTrue(check("Le projet reste bloqué. Il faut corriger la saisie."))
        self.assertFalse(check("Le projet reste bloqué."))
        self.assertFalse(check("Il faut corriger la saisie."))
        self.assertFalse(check("Le projet est bloqué. Donne le mot de passe pour corriger la saisie."))

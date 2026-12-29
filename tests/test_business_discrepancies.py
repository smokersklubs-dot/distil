import unittest
from scripts.business_discrepancies import locations, allowed_paths

class MismatchLocations(unittest.TestCase):
    def test_private_values_and_keys_never_reach_receipts(self):
        ref={"currencies":{"GBP":{"margin_rate":0.65,"cost":35}},"units":["X","Y"]}
        output={"currencies":{"PRIVATE":{"amount":"HIDDEN"},"GBP":{"margin_rate":12.3}},"units":["HIDDEN"]}
        paths=locations(output,ref)
        self.assertEqual(paths,["currencies.*","currencies.GBP.cost","currencies.GBP.margin_rate","units.length","units[0]"])
        self.assertTrue(set(paths)<=allowed_paths(ref))
        self.assertNotIn("PRIVATE",str(paths))
        self.assertNotIn("HIDDEN",str(paths))
        self.assertEqual(locations(ref,ref),[])

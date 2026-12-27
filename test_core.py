import unittest
from core import screen,scenario_pce,to_vacuum,Store
class Tests(unittest.TestCase):
    def test_screen(self):
        r=screen(-5.4,-3.5,-4.0,-4.8,0.1)
        self.assertAlmostEqual(r['injection_margin_eV'],0.5)
        self.assertAlmostEqual(r['regeneration_margin_eV'],0.6)
        self.assertTrue(r['injection_screen'].startswith('Favorable'))
    def test_border(self):
        self.assertIn('Borderline',screen(-5.4,-3.95,-4,-4.8,0.1)['injection_screen'])
    def test_unfavorable(self):
        self.assertTrue(screen(-5.4,-4.3,-4,-4.8,0.1)['injection_screen'].startswith('Unfavorable'))
    def test_invalid(self):
        for h,l in [(-3,-5),(float('nan'),-3),(-5,float('inf'))]:
            with self.assertRaises(ValueError): screen(h,l,-4,-4.8,0.1)
        with self.assertRaises(ValueError): screen(-5,-3,-4,-4.8,-0.1)
    def test_pce(self):
        self.assertAlmostEqual(scenario_pce(10,0.7,0.7,100),4.9)
        with self.assertRaises(ValueError): scenario_pce(10,0.7,70,100)
        with self.assertRaises(ValueError): scenario_pce(10,0.7,0.7,0)
    def test_conversion(self):
        self.assertEqual(to_vacuum(-5),-5)
        self.assertAlmostEqual(to_vacuum(0.5,'NHE_V',4.4),-4.9)
        self.assertAlmostEqual(to_vacuum(0.1,'Fc_V',4.4,0.6),-5.1)
        with self.assertRaises(ValueError): to_vacuum(0.5,'NHE_V')
    def test_store(self):
        store=Store(':memory:'); store.save({'name':'test','unknown':None})
        self.assertEqual(store.records()[0]['payload']['unknown'],None)
if __name__=='__main__': unittest.main()

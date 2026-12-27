import unittest
from drawing_model import Drawing
class DrawingTests(unittest.TestCase):
    def test_ring_sizes_and_undo(self):
        for name,n in [('Benzene',6),('Cyclohexane',6),('Cyclopentane',5),('Pyridine',6),('Pyrrole (NH)',5)]:
            d=Drawing(); d.add_ring(0,0,name)
            self.assertEqual(len(d.atoms),n); self.assertEqual(len(d.bonds),n)
            self.assertTrue(d.undo()); self.assertEqual(d.atoms,[])
            self.assertTrue(d.redo()); self.assertEqual(len(d.atoms),n)
    def test_delete_reindexes_bonds(self):
        d=Drawing()
        for i in range(3): d.add_atom(i*50,0)
        d.set_bond(0,1); d.set_bond(1,2); d.delete_atom(0)
        self.assertEqual(d.bonds,[(0,1,1)])
    def test_overlap_refused_without_mutation(self):
        d=Drawing(); d.add_ring(0,0,'Benzene'); before=d.snapshot()
        with self.assertRaises(ValueError): d.add_ring(0,0,'Benzene')
        self.assertEqual(d.snapshot(),before)
    def test_bond_replacement(self):
        d=Drawing(); d.add_atom(0,0); d.add_atom(50,0)
        d.set_bond(0,1); d.set_bond(1,0,2)
        self.assertEqual(len(d.bonds),1); self.assertEqual(d.bonds[0][2],2)
if __name__=='__main__': unittest.main()

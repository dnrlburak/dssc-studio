import unittest,math,tempfile,zipfile,io
from pathlib import Path
from research import fret,analyze_absorbance,load_spectra
from editor_assets import safe_members,locate

class ResearchTests(unittest.TestCase):
    def test_fret_equal_radius(self):
        r=fret(5,5,4)
        self.assertAlmostEqual(r['efficiency_fraction'],.5)
        self.assertAlmostEqual(r['transfer_rate_s_inverse'],250000000)
    def test_fret_distance_dependence(self):
        self.assertAlmostEqual(fret(10,5)['efficiency_fraction'],1/65)
        self.assertGreater(fret(2,5)['efficiency_fraction'],fret(5,5)['efficiency_fraction'])
    def test_fret_invalid(self):
        for args in [(0,5),(-1,5),(5,0),(float('nan'),5),(5,float('inf')),(5,5,0)]:
            with self.subTest(args=args),self.assertRaises(ValueError):fret(*args)
    def test_fret_extremes(self):
        self.assertEqual(fret(1e100,1e-100)['efficiency_fraction'],0)
        self.assertEqual(fret(1e-100,1e100)['efficiency_fraction'],1)
    def rows(self,a,b):
        return [dict(wavelength_nm=w,absorbance_a=a,absorbance_b=b) for w in [400,500,600]]
    def test_absorbance_constant(self):
        r=analyze_absorbance(self.rows(1,1))
        self.assertAlmostEqual(r['mean_a_unweighted'],.9)
        self.assertAlmostEqual(r['mean_absorptance_unweighted'],.99)
    def test_absorbance_zero(self):
        self.assertEqual(analyze_absorbance(self.rows(0,0))['mean_absorptance_unweighted'],0)
    def test_sorted_wavelengths(self):
        self.assertEqual(analyze_absorbance(self.rows(1,1)[::-1])['wavelength_min_nm'],400)
    def test_bad_spectra(self):
        for rows in [[],self.rows(-1,0),self.rows(float('nan'),0),[self.rows(1,1)[0]]*2]:
            with self.subTest(rows=rows),self.assertRaises(ValueError):analyze_absorbance(rows)
    def test_csv_headers(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'s.csv';f.write_text('x,y\n1,2\n')
            with self.assertRaises(ValueError):load_spectra(f)
    def test_example(self):
        r=load_spectra(Path(__file__).parent/'examples'/'synthetic_absorbance.csv')
        self.assertAlmostEqual(r['mean_absorptance_unweighted'],.99)
    def test_zip_traversal(self):
        for name in ['../evil','/absolute','C:/evil','folder/../../evil']:
            b=io.BytesIO()
            with zipfile.ZipFile(b,'w') as z:z.writestr(name,'x')
            with zipfile.ZipFile(io.BytesIO(b.getvalue())) as z:
                with self.assertRaises(ValueError):safe_members(z)
    def test_zip_safe(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:z.writestr('jsme/jsme.nocache.js','x')
        with zipfile.ZipFile(io.BytesIO(b.getvalue())) as z:self.assertEqual(len(safe_members(z)),1)
    def test_missing_editor(self):
        with tempfile.TemporaryDirectory() as d:self.assertIsNone(locate(Path(d)))

if __name__=='__main__':unittest.main()

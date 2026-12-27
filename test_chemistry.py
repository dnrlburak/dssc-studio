import unittest, tempfile, threading, sys
from pathlib import Path
from chemistry import parse_xtb, build_command, run_process

SAMPLE = """SYNTHETIC FIXTURE — NOT A REAL CALCULATION
 4   2.0000    -0.4463919    -12.1469 (HOMO)
 5              0.0826818      2.2499 (LUMO)
 normal termination of xtb
"""
class ChemistryTests(unittest.TestCase):
    def test_parser(self):
        r=parse_xtb(SAMPLE); self.assertAlmostEqual(r['homo'],-12.1469); self.assertAlmostEqual(r['lumo'],2.2499)
    def test_last_orbital_table(self):
        r=parse_xtb(SAMPLE+SAMPLE.replace('-12.1469','-10.1000'))
        self.assertAlmostEqual(r['homo'],-10.1)
    def test_gap(self): self.assertAlmostEqual(parse_xtb(SAMPLE)['gap'],14.3968)
    def test_missing_normal_termination(self):
        with self.assertRaises(ValueError):parse_xtb(SAMPLE.replace('normal termination of xtb',''))
    def test_failure(self):
        with self.assertRaises(ValueError):parse_xtb(SAMPLE+'SCC not converged')
    def test_abnormal(self):
        with self.assertRaises(ValueError):parse_xtb(SAMPLE+'abnormal termination')
    def test_opt_not_converged(self):
        with self.assertRaises(ValueError):parse_xtb(SAMPLE,optimized=True)
    def test_opt_converged(self): self.assertIn('homo',parse_xtb('GEOMETRY OPTIMIZATION CONVERGED\n'+SAMPLE,True))
    def test_no_tags(self):
        with self.assertRaises(ValueError):parse_xtb('normal termination of xtb')
    def test_invalid_order(self):
        with self.assertRaises(ValueError):parse_xtb(SAMPLE.replace('-12.1469','12.1469'))
    def test_command_gas(self):
        cmd=build_command('C:/space here/xtb.exe',0,0,False,'gas')
        self.assertEqual(cmd[0],'C:/space here/xtb.exe');self.assertIn('--sp',cmd);self.assertNotIn('--alpb',cmd)
    def test_command_solvent(self):
        cmd=build_command('xtb',1,1,True,'acetonitrile');self.assertIn('--opt',cmd);self.assertEqual(cmd[-2:],['--alpb','acetonitrile'])
    def test_bad_solvent(self):
        with self.assertRaises(ValueError):build_command('xtb',0,0,True,'arbitrary flags')
    def test_process_fixture(self):
        # Python prints a synthetic fixture: this verifies IO, NOT quantum chemistry.
        with tempfile.TemporaryDirectory() as d:
            text=run_process([sys.executable,'-c','print('+repr(SAMPLE)+')'],d,threading.Event())
            self.assertAlmostEqual(parse_xtb(text)['lumo'],2.2499)
    def test_process_failure(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):run_process([sys.executable,'-c','raise SystemExit(2)'],d,threading.Event())
    def test_process_cancel(self):
        flag=threading.Event();flag.set()
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):run_process([sys.executable,'-c','import time; time.sleep(10)'],d,flag)
    def test_process_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):run_process([sys.executable,'-c','import time; time.sleep(10)'],d,threading.Event(),timeout=.1)
if __name__=='__main__':unittest.main()

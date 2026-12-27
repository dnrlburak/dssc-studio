"""Run locally after installing requirements: python smoke_check.py"""
import sys, os, tempfile
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QCoreApplication
# Test-only storage isolates this check from the user's actual experiments.
from PySide6.QtCore import QStandardPaths
QStandardPaths.setTestModeEnabled(True)
from app import Window, STYLE
from chemistry import prepare_geometry
app=QApplication(sys.argv);app.setApplicationName('DSSCWorkbenchSmoke04');app.setStyle('Fusion');app.setStyleSheet(STYLE)
w=Window();w.show();app.processEvents()
w.smiles_input.setText('O=C(O)c1ccccc1');w.validate_smiles()
assert w.canonical_smiles and w.molecule is not None
with tempfile.TemporaryDirectory() as d:
    r=prepare_geometry(w.canonical_smiles,d,0)
    assert r['formula']=='C7H6O2'
    assert os.path.isfile(os.path.join(d,'input.xyz'))
w.fields['homo_a'].setText('-5.5');w.fields['lumo_a'].setText('-3.5')
w.fields['cb'].setText('-4.0');w.fields['redox'].setText('-4.8')
w.evaluate();app.processEvents();assert '0.500' in w.output.toPlainText()
w.close();print('PASS: Qt instantiation, RDKit parse/depiction, 3D preparation, and synthetic screening. Not a Windows interaction or xTB test.')

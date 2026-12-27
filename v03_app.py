import sys
from pathlib import Path
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QFileDialog, QMessageBox, QTextEdit, QSplitter)
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from v02_app import Window as V02Window

class Window(V02Window):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('DSSC Workbench — research prototype 0.3')
        # Move the existing output widget, retaining callbacks used by the previous version.
        input_page = self.tabs.widget(0)
        input_page.layout().removeWidget(self.output)
        result_page = QWidget()
        result_layout = QVBoxLayout(result_page)
        intro = QLabel('Energy screening and operation messages. Results reflect the last evaluation, not edits made afterward.')
        intro.setWordWrap(True)
        result_layout.addWidget(intro)
        result_layout.addWidget(self.output)
        self.result_page = result_page
        self.tabs.insertTab(1, result_page, 'Results')
        # v0.2 used a numeric PCE tab index; now corrected in override below.
        self.molecule = None
        self.canonical_smiles = None
        page=QWidget(); layout=QVBoxLayout(page)
        info=QLabel('Draw in Structure Studio or open a MOL/SDF file. No chemical text notation is required. RDKit checks the structure and produces a 2D depiction. This is not evidence of synthesis, stability, binding, energy levels or device performance.')
        info.setWordWrap(True); layout.addWidget(info)
        row=QHBoxLayout(); self.smiles_input=QLineEdit(); self.smiles_input.setPlaceholderText('Paste a SMILES structure')
        self.smiles_input.setParent(page); self.smiles_input.hide(); layout.addLayout(row)
        row=QHBoxLayout()
        for name, fn in [('Open MOL / SDF',self.open_molecule),('Send to dye A',lambda: self.send_molecule('a')),('Send to dye B',lambda: self.send_molecule('b'))]:
            b=QPushButton(name); b.clicked.connect(fn); row.addWidget(b)
        layout.addLayout(row)
        self.picture=QLabel('The validated structure will be displayed here.'); self.picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.picture.setMinimumHeight(300); self.picture.setStyleSheet('background: white; color: #222;')
        layout.addWidget(self.picture,1)
        self.molecule_info=QTextEdit(); self.molecule_info.setReadOnly(True); self.molecule_info.setMaximumHeight(160); layout.addWidget(self.molecule_info)
        self.smiles_input.textChanged.connect(self.invalidate_molecule)
        self.tabs.addTab(page,'Molecule input')
    def evaluate(self):
        self.output.clear()
        super().evaluate()
        if self.output.toPlainText(): self.tabs.setCurrentWidget(self.result_page)
    def load_selected_pce(self):
        super().load_selected_pce()
        # Only redirect after successfully loading all expected inputs.
        rec=self.selected_record()
        row=rec['payload'].get('experimental_csv',{}) if rec else {}
        if all(str(row.get(k,'')).strip() for k in ('jsc_mA_cm2','voc_V','ff_fraction','pin_mW_cm2')):
            for i in range(self.tabs.count()):
                if self.tabs.tabText(i)=='PCE scenario': self.tabs.setCurrentIndex(i); break
    def invalidate_molecule(self):
        self.molecule=None; self.canonical_smiles=None
        self.picture.clear(); self.picture.setText('Validate the current structure to preview it.')
        self.molecule_info.clear()
    def validate_smiles(self):
        try:
            from rdkit import Chem
            s=self.smiles_input.text().strip()
            if not s: raise ValueError('Draw or open a structure first.')
            mol=Chem.MolFromSmiles(s)
            if mol is None or mol.GetNumAtoms()==0: raise ValueError('The structure could not be validated. Review atom valences and charges.')
            self.present_molecule(mol)
        except Exception as e:
            self.invalidate_molecule(); QMessageBox.warning(self,'Molecule validation',str(e))
    def open_molecule(self):
        path,_=QFileDialog.getOpenFileName(self,'Open structure','','Molecule files (*.mol *.sdf)')
        if not path: return
        try:
            from rdkit import Chem
            if Path(path).suffix.lower()=='.sdf':
                suppl=Chem.SDMolSupplier(path,removeHs=False)
                mol=next(iter(suppl),None)
            else: mol=Chem.MolFromMolFile(path,removeHs=False)
            if mol is None or mol.GetNumAtoms()==0: raise ValueError('Unable to parse the first structure in the selected file.')
            # input change clears previous structure; then establish the new one.
            self.smiles_input.setText(Chem.MolToSmiles(mol))
            self.present_molecule(mol)
        except Exception as e:
            self.invalidate_molecule(); QMessageBox.warning(self,'Molecule import',str(e))
    def present_molecule(self,mol):
        from rdkit import Chem
        from rdkit.Chem import Draw, Descriptors, rdMolDescriptors
        from io import BytesIO
        smiles=Chem.MolToSmiles(mol,canonical=True)
        img=Draw.MolToImage(mol,size=(650,350)); stream=BytesIO(); img.save(stream,format='PNG')
        pix=QPixmap();
        if not pix.loadFromData(stream.getvalue(),'PNG'): raise ValueError('Could not display the molecular image.')
        self.molecule=mol; self.canonical_smiles=smiles; self.picture.setPixmap(pix)
        self.molecule_info.setPlainText(f'Formula: {rdMolDescriptors.CalcMolFormula(mol)}\nMolecular weight: {Descriptors.MolWt(mol):.3f} g/mol\nFormal charge: {Chem.GetFormalCharge(mol)}\nAtom count: {mol.GetNumAtoms()}\nValidation is structural only; no quantum calculation has been performed.')
    def send_molecule(self,key):
        if not self.canonical_smiles:
            QMessageBox.information(self,'Validate first','Validate or import a molecule before sending it to a dye field.'); return
        self.fields['smiles_'+key].setText(self.canonical_smiles)
        self.tabs.setCurrentIndex(0)

if __name__=='__main__':
    app=QApplication(sys.argv); app.setApplicationName('DSSCWorkbenchPrototype')
    window=Window(); window.show(); sys.exit(app.exec())

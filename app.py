import sys,json
from PySide6.QtWidgets import QApplication,QLabel,QPushButton,QMessageBox
from base_app import Window as BaseWindow,configure_theme
from research_panel import ResearchPanel
from research import inspect_structure

class Window(BaseWindow):
    def __init__(self):
        super().__init__();self.setWindowTitle('DSSC Studio • v0.6 research preview')
        self.resize(1400,920)
        self.basic_sketcher=self.sketcher
        i=self.tabs.indexOf(self.basic_sketcher);self.tabs.setTabText(i,'Basic drawing (fallback)')
        self.editor_error=None
        try:
            from advanced_editor import AdvancedEditor
            advanced=AdvancedEditor(self.receive_mol,self)
            self.sketcher=advanced
            self.tabs.insertTab(0,advanced,'Structure Studio')
        except Exception as exc:
            self.editor_error=str(exc)
            label=QLabel('Advanced editor unavailable: '+str(exc)+'\nRun Setup.bat with internet to install it. Basic drawing remains available.')
            label.setWordWrap(True);self.basic_sketcher.layout().insertWidget(0,label)
        self.research_panel=ResearchPanel(self);self.tabs.addTab(self.research_panel,'Research tools')
        self.inspector=QPushButton('Inspect current structure: motifs and descriptors')
        self.inspector.clicked.connect(self.inspect_current)
        self.picture.parentWidget().layout().addWidget(self.inspector)
        for i in range(self.tabs.count()):
            if 'Scope & limits' in self.tabs.tabText(i):
                self.tabs.widget(i).append('\n\nv0.6 additions: embedded JSME editor (official assets installed at setup), conditional ideal FRET from supplied R0/distance, additive absorbance analysis, structural motif counts. These do not predict surface aggregation, adsorption, PCE or actual kinetic branching. No Ketcher integration is claimed. JSME/RDKit round-trips and coordination chemistry must be checked using your actual dyes. No DFT engine bundled.')
        self.tabs.setCurrentWidget(self.sketcher)
    def receive_mol(self,block):
        try:
            from rdkit import Chem
            mol=Chem.MolFromMolBlock(block,sanitize=True,removeHs=False,strictParsing=True)
            if mol is None or not mol.GetNumAtoms():raise ValueError('Structure not supported or empty. Review valence, charge and coordination; no automatic correction was applied.')
            if len(Chem.GetMolFrags(mol))!=1:raise ValueError('Use a single connected dye. Mixtures and disconnected counterions require a separate workflow.')
            self.smiles_input.setText(Chem.MolToSmiles(mol,isomericSmiles=True))
            self.present_molecule(mol)
            self.statusBar().showMessage('MOL structure accepted. Review the displayed structure, charge and stereochemistry before calculation.')
            for i in range(self.tabs.count()):
                if 'Molecule lab' in self.tabs.tabText(i):self.tabs.setCurrentIndex(i);break
        except Exception as e:
            self.invalidate_molecule();QMessageBox.warning(self,'Structure validation',str(e))
    def inspect_current(self):
        try:
            data=inspect_structure(self.molecule)
            self.molecule_info.setMaximumHeight(320)
            self.molecule_info.setPlainText(json.dumps(data,indent=2))
        except Exception as e:QMessageBox.warning(self,'Structure inspection',str(e))

if __name__=='__main__':
    app=QApplication(sys.argv);app.setApplicationName('DSSCWorkbenchPrototype');configure_theme(app)
    window=Window();window.show();sys.exit(app.exec())

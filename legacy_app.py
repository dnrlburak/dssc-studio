import sys
import json
import csv
from pathlib import Path
from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QFormLayout,
 QLineEdit,QComboBox,QPushButton,QTextEdit,QTabWidget,QFileDialog,QMessageBox,
 QGraphicsView,QGraphicsScene,QLabel,QDoubleSpinBox)
from PySide6.QtGui import QColor,QPen
from core import Store,screen,scenario_pce

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('DSSC Workbench — research prototype 0.1')
        self.resize(1050,820)
        data=Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)); data.mkdir(parents=True,exist_ok=True)
        self.store=Store(data/'experiments.sqlite3')
        self.fields={}
        self.tabs=QTabWidget(); self.setCentralWidget(self.tabs)
        page=QWidget(); layout=QVBoxLayout(page)
        warning=QLabel('MANUAL INPUT • Vacuum electron energies (eV) • No DFT engine or validated PCE predictor connected')
        warning.setWordWrap(True); layout.addWidget(warning)
        form=QFormLayout(); layout.addLayout(form)
        for key,label in [('name','Experiment / project'),('dye_a','Dye A name'),('smiles_a','Dye A SMILES (stored, not validated)'),('homo_a','Dye A HOMO (eV)'),('lumo_a','Dye A LUMO (eV)'),('dye_b','Dye B name (optional)'),('smiles_b','Dye B SMILES (stored, not validated)'),('homo_b','Dye B HOMO (eV, optional)'),('lumo_b','Dye B LUMO (eV, optional)'),('semiconductor','Semiconductor / surface / phase'),('cb','Conduction band edge (eV)'),('electrolyte','Electrolyte composition'),('redox','Redox electron energy (eV)'),('source','Energy source, reference conversion and conditions'),('notes','Other conditions / concentration / thickness / notes')]:
            w=QLineEdit(); self.fields[key]=w; form.addRow(label,w)
        self.fields['semiconductor'].setText('TiO2 — specify phase and surface')
        self.fields['electrolyte'].setText('I-/I3- — specify full composition')
        self.method=QComboBox(); self.method.addItems(['Sequential A then B','Sequential B then A','Mixed','Undecided']); form.addRow('Sensitization',self.method)
        self.origin=QComboBox(); self.origin.addItems(['Manual / not independently verified','Measured','Computed (specify method in source)','Model prediction']); form.addRow('Energy provenance (record-level)',self.origin)
        self.tol=QDoubleSpinBox(); self.tol.setRange(0,5); self.tol.setDecimals(3); self.tol.setValue(0); form.addRow('Screening tolerance (eV; user-defined)',self.tol)
        for label,callback in [('Evaluate alignment',self.evaluate),('Save current record',self.save),('Export all records (JSON)',self.export),('Import records (JSON)',self.import_records),('Import experimental data (CSV)',self.import_csv)]:
            b=QPushButton(label); b.clicked.connect(callback); layout.addWidget(b)
        self.output=QTextEdit(); self.output.setReadOnly(True); layout.addWidget(self.output)
        self.tabs.addTab(page,'Alignment & records')
        self.scene=QGraphicsScene(); self.view=QGraphicsView(self.scene); self.tabs.addTab(self.view,'Energy diagram')
        p=QWidget(); box=QVBoxLayout(p)
        box.addWidget(QLabel('Scenario arithmetic only — NOT a molecular prediction. FF is a fraction (0–1).'))
        pf=QFormLayout(); box.addLayout(pf); self.pce={}
        for key,label in [('jsc','Jsc (mA/cm²)'),('voc','Voc (V)'),('ff','Fill factor (fraction)'),('pin','Incident power (mW/cm²)')]:
            w=QLineEdit(); self.pce[key]=w; pf.addRow(label,w)
        button=QPushButton('Calculate scenario PCE'); button.clicked.connect(self.calc_pce); box.addWidget(button)
        self.pce_out=QLabel('No result'); box.addWidget(self.pce_out); box.addStretch(); self.tabs.addTab(p,'PCE scenario')
        about=QTextEdit(); about.setReadOnly(True); about.setPlainText(
            'Included: editable vacuum energies, orbital alignment screening, optional dye pair, energy diagram, SQLite records, JSON and CSV import/export, conditional PCE arithmetic.\n\n'
            'Not implemented: quantum chemistry, molecular drawing/validation, surface adsorption, aggregation, transfer kinetics, energy-transfer mechanism, semiconductor ranking, molecule generation, authentication, encryption, licensing service, localization.\n\n'
            'A favorable orbital screen does not establish an injection pathway or working device. An unfavorable dye-level screen does not exclude sensitization through energy transfer to another dye.\n\n'
            'Energy input must already use one consistent vacuum electron-energy reference. Core conversion helpers require explicit user-supplied reference constants. No universal TiO2 edge is preloaded.\n\n'
            'Local SQLite storage is NOT encrypted. This is a single-user research prototype, not a commercial release. Do not enter sensitive credentials. Authentication is a future separate module.')
        self.tabs.addTab(about,'Limits & roadmap')
    def payload(self):
        return {'schema_version':1,'fields':{k:w.text().strip() for k,w in self.fields.items()},'sensitization':self.method.currentText(),'provenance':self.origin.currentText(),'tolerance_eV':self.tol.value(),'pce_inputs':{k:w.text().strip() for k,w in self.pce.items()}}
    def fail(self,e):
        QMessageBox.warning(self,'Check inputs',str(e))
    def evaluate(self):
        try:
            f=self.payload()['fields']; cb=float(f['cb']); redox=float(f['redox'])
            levels=[('CB',cb),('Redox',redox)]; results={}
            for key in ('a','b'):
                h,l=f['homo_'+key],f['lumo_'+key]
                if key=='b' and not h and not l:
                    continue
                results['dye_'+key]=screen(h,l,cb,redox,self.tol.value())
                levels.extend([(key.upper()+' HOMO',float(h)),(key.upper()+' LUMO',float(l))])
            self.output.setPlainText(json.dumps(results,indent=2)); self.draw(levels)
        except (ValueError,TypeError) as e: self.fail(e)
    def draw(self,levels):
        self.scene.clear(); lo=min(v for _,v in levels)-0.5; hi=max(v for _,v in levels)+0.5
        self.scene.addText('Vacuum electron energy (eV): higher on screen = higher energy. No kinetic arrows.')
        for i,(name,value) in enumerate(levels):
            x=25+i*145; y=70+(hi-value)/(hi-lo)*430
            self.scene.addLine(x,y,x+115,y,QPen(QColor('#1769aa'),3))
            t=self.scene.addText(f'{name}: {value:.3f} eV'); t.setPos(x,y-30)
        self.scene.setSceneRect(0,0,max(950,len(levels)*145+40),570)
    def save(self):
        try:
            p=self.payload()
            if not p['fields']['name']: raise ValueError('Enter an experiment / project name. Drafts may have missing energies.')
            i=self.store.save(p); self.output.setPlainText(f'Record {i} saved locally (draft permitted).')
        except ValueError as e: self.fail(e)
    def export(self):
        path,_=QFileDialog.getSaveFileName(self,'Export records','dssc_records.json','JSON (*.json)')
        if path:
            try: Path(path).write_text(json.dumps({'schema_version':1,'records':self.store.records()},indent=2),encoding='utf-8')
            except OSError as e: self.fail(e)
    def import_records(self):
        path,_=QFileDialog.getOpenFileName(self,'Import records','','JSON (*.json)')
        if not path: return
        try:
            data=json.loads(Path(path).read_text(encoding='utf-8'))
            if data.get('schema_version')!=1 or not isinstance(data.get('records'),list): raise ValueError('Unsupported record format.')
            payloads=[]
            for record in data['records']:
                p=record['payload']
                if not isinstance(p,dict) or p.get('schema_version')!=1 or not isinstance(p.get('fields'),dict): raise ValueError('Invalid payload.')
                json.dumps(p,allow_nan=False); payloads.append(p)
            for p in payloads: self.store.save(p)
            self.output.setPlainText(f'Imported {len(payloads)} records. Imports append; no deduplication.')
        except (ValueError,OSError,KeyError,TypeError) as e: self.fail(e)
    def import_csv(self):
        path,_=QFileDialog.getOpenFileName(self,'Import experimental CSV','','CSV (*.csv)')
        if not path: return
        try:
            with open(path,encoding='utf-8-sig',newline='') as f:
                reader=csv.DictReader(f)
                if not reader.fieldnames or 'experiment_name' not in reader.fieldnames: raise ValueError('CSV requires experiment_name column.')
                rows=list(reader)
            for row in rows:
                self.store.save({'schema_version':1,'fields':{'name':row['experiment_name']},'experimental_csv':row,'provenance':'Imported experimental data; unvalidated'})
            self.output.setPlainText(f'Imported {len(rows)} experimental rows, retaining all columns and marking them unvalidated.')
        except (ValueError,OSError) as e: self.fail(e)
    def calc_pce(self):
        try:
            value=scenario_pce(*(self.pce[k].text() for k in ('jsc','voc','ff','pin')))
            self.pce_out.setText(f'Scenario PCE: {value:.3f}% — conditional on supplied inputs; NOT a molecular prediction.')
        except ValueError as e: self.fail(e)

if __name__=='__main__':
    app=QApplication(sys.argv); app.setApplicationName('DSSCWorkbenchPrototype')
    window=Window(); window.show(); sys.exit(app.exec())

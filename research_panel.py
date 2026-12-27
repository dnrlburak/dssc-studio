import json
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QLineEdit,QPushButton,QTextEdit,QFileDialog,QGroupBox,QMessageBox
from research import fret,load_spectra

class ResearchPanel(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent);self.latest={}
        box=QVBoxLayout(self)
        title=QLabel('Co-sensitization  /  Research tools');title.setStyleSheet('font-size:24px;font-weight:700;color:#0f766e');box.addWidget(title)
        info=QLabel('Conditional physics, not molecule-to-device predictions. FRET is excitation-energy transfer, NOT electron transfer. Supply documented parameters for the actual environment. No aggregation score or PCE is invented.')
        info.setWordWrap(True);box.addWidget(info)
        group=QGroupBox('Ideal FRET scenario — supplied parameters');form=QFormLayout(group);self.inputs={}
        for key,label,placeholder in [('r','Donor–acceptor distance (nm)','Required'),('r0','Förster radius R0 (nm)','Required; must be established for this pair and environment'),('tau','Donor lifetime without acceptor (ns)','Optional')]:
            field=QLineEdit();field.setPlaceholderText(placeholder);form.addRow(label,field);self.inputs[key]=field
            field.textChanged.connect(self.stale)
        self.provenance=QLineEdit();self.provenance.setPlaceholderText('Parameter source, solvent/surface and assumptions');form.addRow('Source and conditions',self.provenance)
        self.provenance.textChanged.connect(self.stale)
        b=QPushButton('Calculate ideal FRET scenario');b.clicked.connect(self.calc);form.addRow(b);box.addWidget(group)
        group=QGroupBox('Two-dye optical coverage — imported absorbance');layout=QVBoxLayout(group)
        label=QLabel('CSV headers: wavelength_nm, absorbance_a, absorbance_b. Inputs must share wavelength, sample and optical-path conventions. The additive mixture assumes no interactions; it does not model a coadsorbed surface.')
        label.setWordWrap(True);layout.addWidget(label)
        b=QPushButton('Open absorbance CSV and analyze');b.clicked.connect(self.spectra);layout.addWidget(b);box.addWidget(group)
        self.output=QTextEdit();self.output.setReadOnly(True);self.output.setPlaceholderText('Results and assumptions appear here.');box.addWidget(self.output,1)
        b=QPushButton('Export latest research results as JSON');b.clicked.connect(self.export);box.addWidget(b)
    def stale(self):
        if 'fret' in self.latest:
            self.latest.pop('fret',None)
            self.output.setPlainText('FRET inputs changed. Recalculate before using or exporting a result.')
    def calc(self):
        try:
            v={k:w.text().strip() for k,w in self.inputs.items()}
            r=fret(v['r'],v['r0'],v['tau'] or None);r['source_and_conditions']=self.provenance.text().strip() or 'Not supplied / unvalidated'
            r['inputs']={'distance_nm':float(v['r']),'r0_nm':float(v['r0']),'lifetime_ns':float(v['tau']) if v['tau'] else None}
            self.latest['fret']=r
            text=f"IDEAL FRET SCENARIO\n\nEnergy-transfer efficiency: {r['efficiency_percent']:.3f}%\n"
            if 'transfer_rate_s_inverse' in r:text+=f"Transfer rate: {r['transfer_rate_s_inverse']:.6g} s^-1\n"
            self.output.setPlainText(text+'\n'+r['model']+'\n\nAssumes an isolated ideal donor–acceptor Förster model with no additional competing surface pathways. R0 is not calculated here. No mechanism is established.\nSource: '+r['source_and_conditions'])
        except Exception as e:QMessageBox.warning(self,'FRET input',str(e))
    def spectra(self):
        path,_=QFileDialog.getOpenFileName(self,'Absorbance data','','CSV files (*.csv)')
        if not path:return
        self.latest.pop('optics',None)
        try:
            r=load_spectra(path);r['source_file']=path;self.latest['optics']=r
            self.output.setPlainText(f"ADDITIVE OPTICAL SCENARIO\n\nRange: {r['wavelength_min_nm']:g}–{r['wavelength_max_nm']:g} nm\nUnweighted mean absorptance A: {r['mean_a_unweighted']:.6f}\nUnweighted mean absorptance B: {r['mean_b_unweighted']:.6f}\nCombined: {r['mean_absorptance_unweighted']:.6f}\n\n"+r['assumptions'])
        except Exception as e:QMessageBox.warning(self,'Optical data',str(e))
    def export(self):
        if not self.latest:return QMessageBox.information(self,'No results','Run an analysis first.')
        path,_=QFileDialog.getSaveFileName(self,'Save research results','','JSON files (*.json)')
        if path:
            try:
                from pathlib import Path
                Path(path).write_text(json.dumps(self.latest,indent=2,allow_nan=False),encoding='utf-8')
            except Exception as e:QMessageBox.warning(self,'Export',str(e))

import sys, json, shutil, threading, html
from pathlib import Path
from datetime import datetime, timezone
from PySide6.QtCore import Qt,QThread,Signal,QTimer,QStandardPaths
from PySide6.QtGui import QFont,QPainter,QPalette,QColor
from PySide6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QLabel,
 QPushButton,QLineEdit,QSpinBox,QComboBox,QCheckBox,QTextEdit,QFileDialog,
 QMessageBox,QScrollArea,QFrame,QFormLayout,QProgressBar,QGroupBox)
from v03_app import Window as PreviousWindow
from chemistry import prepare_geometry,build_command,run_process,parse_xtb
from sketcher import Sketcher

STYLE="""
QWidget {background-color:#f5f7fb; font-family: "Segoe UI"; font-size: 13px; color:#24364b;}
QMainWindow,QTabWidget::pane {background:#f1f5fb; border:0;}
QTabBar::tab {background:#e4ebf5; padding:14px 18px; margin:3px; border-radius:7px; color:#425571;}
QTabBar::tab:selected {background:#0f766e; color:white; font-weight:600;}
QLabel {background:transparent; color:#172b4d;}
QLineEdit,QSpinBox,QDoubleSpinBox,QComboBox {background:white; border:1px solid #c7d3e3; border-radius:6px; padding:8px; min-height:21px; selection-background-color:#b8e8e0;}
QLineEdit:focus,QSpinBox:focus,QDoubleSpinBox:focus,QComboBox:focus {border:2px solid #0d9488;}
QComboBox QAbstractItemView {background:white; color:#24364b; selection-background-color:#cceee9;}
QPushButton {background:#0f766e; color:white; border:0; border-radius:7px; padding:10px 16px; font-weight:600; min-height:22px;}
QPushButton:hover {background:#0d9488;}
QPushButton:disabled {background:#a9b8c9; color:#f8fafc;}
QTextEdit,QTableWidget,QGraphicsView {background:white; color:#24364b; border:1px solid #d4deeb; border-radius:8px; padding:6px; selection-background-color:#cceee9;}
QHeaderView::section {background:#e5edf7; color:#334155; padding:9px; border:0;}
QGroupBox {background:white; border:1px solid #d4deeb; border-radius:9px; margin-top:18px; padding:15px; font-weight:600;}
QGroupBox::title {subcontrol-origin:margin; left:14px; padding:0 6px;}
QProgressBar {background:#e2e8f0; border:0; border-radius:5px; min-height:9px; text-align:center;}
QProgressBar::chunk {background:#14b8a6; border-radius:5px;}
QScrollArea {background:#f1f5fb; border:0;}
QScrollBar:vertical {background:#e8eef6; width:12px;}
QScrollBar::handle:vertical {background:#a8b9cf; min-height:30px; border-radius:5px;}
QStatusBar {background:#e4edf8; color:#415672;}
QAbstractScrollArea, QAbstractScrollArea::viewport {background:#ffffff; color:#172b4d;}
QTableWidget {alternate-background-color:#edf3fa; gridline-color:#d4deeb;}
QTableWidget::item:selected {background:#cceee9; color:#123b38;}
QCheckBox,QRadioButton {background:transparent; color:#172b4d; spacing:8px;}
QCheckBox::indicator {width:18px; height:18px; border:1px solid #64748b; background:white; border-radius:3px;}
QCheckBox::indicator:checked {background:#0f766e; border:3px solid #99f6e4;}
QToolTip {background:#172b4d; color:white; border:1px solid #64748b; padding:6px;}
QMenu,QMenuBar,QDialog,QMessageBox {background:#f5f7fb; color:#172b4d;}
QMenu::item:selected {background:#cceee9; color:#123b38;}
QLineEdit:disabled,QSpinBox:disabled,QDoubleSpinBox:disabled,QComboBox:disabled {background:#e8edf3; color:#526176;}
QComboBox QAbstractItemView {selection-color:#123b38;}
QTextEdit {selection-color:#123b38;}

"""


def configure_theme(app):
    app.setStyle('Fusion')
    palette=QPalette()
    roles={
        'Window':'#f5f7fb','WindowText':'#172b4d','Base':'#ffffff',
        'AlternateBase':'#edf3fa','Text':'#172b4d','Button':'#e4ebf5',
        'ButtonText':'#172b4d','BrightText':'#ffffff','Highlight':'#cceee9',
        'HighlightedText':'#123b38','ToolTipBase':'#172b4d',
        'ToolTipText':'#ffffff','PlaceholderText':'#526176','Link':'#075fba'
    }
    for name,color in roles.items():
        role=getattr(QPalette.ColorRole,name)
        for group in (QPalette.ColorGroup.Active,QPalette.ColorGroup.Inactive,QPalette.ColorGroup.Disabled):
            palette.setColor(group,role,QColor(color))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)

class Job(QThread):
    message=Signal(str)
    complete=Signal(object)
    failed=Signal(str)
    def __init__(self,smiles,folder,unpaired,exe,solvent,optimize,threads,geometry_only):
        super().__init__(); self.args=(smiles,folder,unpaired,exe,solvent,optimize,threads,geometry_only)
        self.cancel=threading.Event()
    def run(self):
        s,folder,u,exe,solv,opt,threads,only=self.args
        try:
            self.message.emit('Preparing a single 3D conformer...')
            meta=prepare_geometry(s,folder,u)
            if self.cancel.is_set(): raise RuntimeError('Cancelled. No result accepted.')
            meta['job_folder']=str(folder); meta['created_utc']=datetime.now(timezone.utc).isoformat()
            if not only:
                cmd=build_command(exe,meta['charge'],u,opt,solv)
                meta.update({'engine':'GFN2-xTB','solvent':solv,'optimized':opt,'threads':threads,'command':cmd,
                  'reference':'Raw method-dependent molecular orbital energies in eV; not calibrated to CV or semiconductor edges.'})
                self.message.emit('Running native GFN2-xTB. The log is refreshed below.')
                (Path(folder)/'job.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
                text=run_process(cmd,folder,self.cancel,threads)
                meta.update(parse_xtb(text,optimized=opt))
                if self.cancel.is_set(): raise RuntimeError('Cancelled. No result accepted.')
                meta['validated_for_device_prediction']=False
            (Path(folder)/'result.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
            self.complete.emit(meta)
        except Exception as e: self.failed.emit(str(e))

class Window(PreviousWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('DSSC Studio • v0.5 research preview'); self.resize(1320,900)
        self.job=None; self.last_quantum=None; self.quantum_assignments={}; self.current_job_dir=None
        self.tabs.setTabPosition(self.tabs.TabPosition.West)
        # Wrap the long data-entry form so controls remain usable on smaller laptop screens.
        old=self.tabs.widget(0); self.tabs.removeTab(0)
        self.form_page=old; scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(old)
        self.tabs.insertTab(0,scroll,'01  Cell setup'); self.setup_page=scroll
        for i in range(self.tabs.count()):
            names={'Results':'02  Results','Energy diagram':'03  Energy map','PCE scenario':'04  PCE scenario',
                   'Experimental records':'05  Experiments','Molecule input':'06  Molecule lab','Limits & roadmap':'09  Scope & limits'}
            self.tabs.setTabText(i,names.get(self.tabs.tabText(i),self.tabs.tabText(i)))
        self.tabs.setCurrentIndex(0)
        title=QLabel('DSSC Studio  /  Cell setup'); title.setStyleSheet('font-size:25px;font-weight:700;color:#0f766e;padding:12px 0;')
        old.layout().insertWidget(0,title)
        for key,w in self.fields.items():
            w.setClearButtonEnabled(True)
            if key.startswith(('homo_','lumo_')) or key in ('cb','redox'): w.setPlaceholderText('eV • use one consistent vacuum electron-energy scale')
            w.textChanged.connect(lambda: self.statusBar().showMessage('Inputs edited • displayed results may be from the last evaluation. Recalculate to update.'))
        self.output.setFont(QFont('Segoe UI',12)); self.output.setMinimumHeight(420)
        self.table.setAlternatingRowColors(True)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Automatically fit the energy map AFTER opening its tab, fixing hidden-tab sizing.
        self.tabs.currentChanged.connect(self.tab_changed)
        molecule_page=self.picture.parentWidget()
        self.picture.setMinimumHeight(220)
        self.sketcher=Sketcher(self.receive_drawing)
        self.tabs.addTab(self.sketcher,'07  Draw molecule')
        self.make_compute_page()
        self.timer=QTimer(self); self.timer.timeout.connect(self.poll_log)
        self.statusBar().showMessage('Research preview • local data • no PCE / surface / FRET prediction model')
        # Explicit user action only: never silently run external binaries.
        demo=QPushButton('Load synthetic two-dye test (not literature data)'); demo.clicked.connect(self.load_demo)
        old.layout().insertWidget(2,demo)
        self.job_badge=QLabel('Draw → Validate → Prepare 3D → Run xTB → Review → Apply')
        self.job_badge.setWordWrap(True); self.job_badge.setStyleSheet('background:#dff4ef;color:#0f766e;border-radius:8px;padding:14px;font-weight:600;')
        self.compute_page.layout().insertWidget(0,self.job_badge)
        self.refresh_limits()
        # Keep internal serialization fields for backward-compatible records; never ask users to type them.
        for key in ('smiles_a','smiles_b'):
            field=self.fields[key]
            label=field.parentWidget().layout()
            # The fields belong to a nested form layout; locate its label safely.
            from PySide6.QtWidgets import QFormLayout
            for form in self.form_page.findChildren(QFormLayout):
                caption=form.labelForField(field)
                if caption is not None: caption.hide()
            field.hide()
        self.structure_status=QLabel('Dye structures: none assigned. Draw a molecule or open MOL/SDF in Molecule lab.')
        self.structure_status.setWordWrap(True)
        self.form_page.layout().insertWidget(2,self.structure_status)
        for i in range(self.tabs.count()):
            if 'Molecule lab' in self.tabs.tabText(i):
                page=self.tabs.widget(i)
                button=QPushButton('Draw / edit a structure → Structure Studio')
                button.clicked.connect(lambda: self.tabs.setCurrentWidget(self.sketcher))
                page.layout().insertWidget(1,button)
        self.tabs.setCurrentWidget(self.sketcher)
    def refresh_limits(self):
        for i in range(self.tabs.count()):
            if 'Scope & limits' in self.tabs.tabText(i):
                self.tabs.widget(i).setPlainText('v0.5 — RESEARCH PREVIEW\n\nImplemented: editable orbital screening, energy map, conditional PCE arithmetic, local records, offline drawing with ring templates and undo/redo, MOL/SDF input (no user-entered SMILES), single-conformer 3D preparation, external native GFN2-xTB job adapter, cancellation, job logs and JSON provenance.\n\nxTB is an optional external semiempirical engine, NOT DFT/TD-DFT. Raw orbital energies are method dependent and not validated against CV or TiO2 edges. No excited states, spectra, surface adsorption, aggregation, electron-transfer mechanism, FRET, PCE prediction, semiconductor ranking or molecule generation is implemented. No output numbers are synthesized when the engine is missing.\n\nThe sketcher has ring templates and undo/redo, but no stereochemical editor, automatic fused-ring merging or metal-coordination editing; MOL/SDF import is preferable for complex dyes. Structural validation does not establish synthesis feasibility. Spin and protonation must be reviewed by a qualified chemist. A single generated conformer is not a global minimum; no frequency calculation is performed.\n\nNo authentication, encryption or commercial release readiness. Existing records use the previous database location and append-only save. CSV imports remain unvalidated. Records are not automatically used for training. Third-party licenses must be reviewed before commercial distribution. xTB binaries are not bundled.')
    def tab_changed(self,index):
        if self.tabs.widget(index) is self.view and self.last_levels:
            QTimer.singleShot(80,lambda:self.view.fitInView(self.scene.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio))
    def receive_drawing(self,smiles):
        self.smiles_input.setText(smiles); self.validate_smiles()
        for i in range(self.tabs.count()):
            if 'Molecule lab' in self.tabs.tabText(i): self.tabs.setCurrentIndex(i); break
    def send_molecule(self,key):
        if not self.canonical_smiles: return super().send_molecule(key)
        self.fields['smiles_'+key].setText(self.canonical_smiles)
        self.fields['homo_'+key].clear(); self.fields['lumo_'+key].clear()
        self.quantum_assignments.pop(key,None)
        self.update_structure_status()
        self.tabs.setCurrentWidget(self.setup_page)
        self.statusBar().showMessage('Structure assigned; old orbital energies cleared to avoid mixing molecules.')
    def update_structure_status(self):
        if not hasattr(self,'structure_status'): return
        states=[]
        for key in ('a','b'):
            assigned=bool(self.fields['smiles_'+key].text().strip())
            states.append('Dye '+key.upper()+': '+('structure assigned' if assigned else 'no structure'))
        self.structure_status.setText('  |  '.join(states)+'  • Draw or import to change structures.')
    def load_demo(self):
        if QMessageBox.question(self,'Synthetic demonstration','Replace current cell fields with fictional software-test values?')!=QMessageBox.StandardButton.Yes: return
        vals={'name':'Synthetic two-dye test','dye_a':'Test dye A','homo_a':'-5.50','lumo_a':'-3.50',
         'dye_b':'Test dye B','homo_b':'-5.20','lumo_b':'-4.20','cb':'-4.00','redox':'-4.80',
         'semiconductor':'Synthetic semiconductor','electrolyte':'Synthetic redox level','source':'Fictional software test; no experimental evidence',
         'smiles_a':'','smiles_b':'','notes':''}
        for k,v in vals.items(): self.fields[k].setText(v)
        self.origin.setCurrentIndex(0); self.tol.setValue(.1); self.quantum_assignments={}; self.update_structure_status()
    def evaluate(self):
        super().evaluate()
        if self.output.toPlainText().startswith('ENERGY ALIGNMENT'):
            text=self.output.toPlainText()
            self.output.setHtml('<h1 style="color:#0f766e">Energy alignment review</h1><div style="background:#eff6ff;color:#172b4d;padding:18px;white-space:pre-wrap">'+html.escape(text)+'</div><p>These results are a screening calculation, not a device-performance prediction.</p>')
    def load_selected_pce(self):
        # Avoid brittle inherited numeric tab indices.
        rec=self.selected_record()
        if not rec: return self.fail('Select an experimental row first.')
        row=rec['payload'].get('experimental_csv',{})
        vals={k:str(row.get(c,'')).strip() for k,c in {'jsc':'jsc_mA_cm2','voc':'voc_V','ff':'ff_fraction','pin':'pin_mW_cm2'}.items()}
        if not all(vals.values()): return self.fail('The record does not contain all four PCE inputs. Nothing changed.')
        for k,v in vals.items(): self.pce[k].setText(v)
        self.pce_out.setText('Unvalidated imported inputs • click Calculate scenario PCE.')
        for i in range(self.tabs.count()):
            if 'PCE scenario' in self.tabs.tabText(i): self.tabs.setCurrentIndex(i); break
    def payload(self):
        data=super().payload()
        assignments={}
        for k,r in getattr(self,'quantum_assignments',{}).items():
            f=data['fields']
            if f.get('smiles_'+k)==r['canonical_smiles'] and f.get('homo_'+k)==f"{r['homo']:.6f}" and f.get('lumo_'+k)==f"{r['lumo']:.6f}": assignments[k]=r
        data['quantum_assignments']=assignments
        return data
    def make_compute_page(self):
        page=QWidget(); self.compute_page=page; box=QVBoxLayout(page)
        heading=QLabel('Molecule → electronic structure'); heading.setStyleSheet('font-size:24px;font-weight:700;color:#0f766e;'); box.addWidget(heading)
        info=QLabel('GFN2-xTB preliminary orbital calculation • external engine required • NOT DFT or a calibrated device model. No internet service or API is contacted. The current validated molecule in Molecule lab is the input.')
        info.setWordWrap(True); box.addWidget(info)
        group=QGroupBox('Local engine & calculation settings'); form=QFormLayout(group)
        row=QHBoxLayout(); self.exe=QLineEdit(shutil.which('xtb') or ''); self.exe.setPlaceholderText('Select the official extracted xtb.exe (not bundled)')
        choose=QPushButton('Browse'); choose.clicked.connect(self.choose_exe); row.addWidget(self.exe); row.addWidget(choose); form.addRow('xTB executable',row)
        self.solvent=QComboBox(); self.solvent.addItems(['gas','acetonitrile','ethanol','water','toluene','dmso']); form.addRow('Environment',self.solvent)
        self.unpaired=QSpinBox(); self.unpaired.setRange(0,20); form.addRow('Unpaired electrons (NOT multiplicity)',self.unpaired)
        self.threads=QSpinBox(); self.threads.setRange(1,8); self.threads.setValue(4); form.addRow('CPU threads',self.threads)
        self.optimize=QCheckBox('Optimize geometry using GFN2-xTB before accepting final orbitals'); self.optimize.setChecked(True); form.addRow(self.optimize)
        box.addWidget(group)
        row=QHBoxLayout(); self.prepare=QPushButton('Prepare 3D only'); self.prepare.clicked.connect(lambda:self.start_job(True))
        self.run=QPushButton('Calculate HOMO / LUMO'); self.run.clicked.connect(lambda:self.start_job(False))
        self.cancel_btn=QPushButton('Cancel job'); self.cancel_btn.setEnabled(False); self.cancel_btn.clicked.connect(self.cancel_job)
        row.addWidget(self.prepare); row.addWidget(self.run); row.addWidget(self.cancel_btn); box.addLayout(row)
        self.progress=QProgressBar(); self.progress.setRange(0,1); self.progress.setValue(0); box.addWidget(self.progress)
        self.job_status=QLabel('No job yet. Draw or validate a molecule first.'); self.job_status.setWordWrap(True); box.addWidget(self.job_status)
        self.quantum_summary=QLabel('HOMO  —       LUMO  —       Gap  —'); self.quantum_summary.setStyleSheet('background:#dff4ef;color:#123b38;padding:18px;border-radius:8px;font-size:19px;font-weight:600;'); self.quantum_summary.setWordWrap(True); box.addWidget(self.quantum_summary)
        self.log=QTextEdit(); self.log.setReadOnly(True); self.log.setMinimumHeight(170); self.log.setPlaceholderText('Calculation log and job directory appear here.'); box.addWidget(self.log,1)
        self.accept=QCheckBox('I understand these are uncalibrated semiempirical orbital energies; alignment is only exploratory.'); box.addWidget(self.accept)
        row=QHBoxLayout(); self.apply_a=QPushButton('Apply result to dye A'); self.apply_b=QPushButton('Apply result to dye B')
        self.apply_a.clicked.connect(lambda:self.apply_quantum('a')); self.apply_b.clicked.connect(lambda:self.apply_quantum('b'))
        self.apply_a.setEnabled(False); self.apply_b.setEnabled(False); row.addWidget(self.apply_a); row.addWidget(self.apply_b); box.addLayout(row)
        self.tabs.addTab(page,'08  Compute orbitals')
    def choose_exe(self):
        path,_=QFileDialog.getOpenFileName(self,'Select native xTB executable','','Executable (*.exe);;All files (*)')
        if path:self.exe.setText(path)
    def start_job(self,only):
        if self.job and self.job.isRunning():return
        if not self.canonical_smiles:return self.fail('Validate a drawn, imported, or pasted structure in Molecule lab first.')
        exe=self.exe.text().strip()
        if not only and (not exe or not Path(exe).is_file()):return self.fail('Select an existing native xTB executable. Geometry preparation alone does not require xTB.')
        if not only and QMessageBox.question(self,'Execute local engine','Run the selected executable on this molecule? Only use a trusted official binary. Raw xTB orbitals are not calibrated to experimental energy levels.')!=QMessageBox.StandardButton.Yes:return
        base=Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))/'jobs'
        stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%f'); folder=base/stamp; folder.mkdir(parents=True)
        self.current_job_dir=folder; self.last_quantum=None; self.accept.setChecked(False)
        self.apply_a.setEnabled(False); self.apply_b.setEnabled(False)
        self.quantum_summary.setText('Calculation in progress • no accepted energies')
        self.log.clear(); self.run.setEnabled(False); self.prepare.setEnabled(False); self.cancel_btn.setEnabled(True)
        self.progress.setRange(0,0)
        self.job=Job(self.canonical_smiles,folder,self.unpaired.value(),str(Path(exe).resolve()) if exe else '',self.solvent.currentText(),self.optimize.isChecked(),self.threads.value(),only)
        self.job.message.connect(self.job_status.setText); self.job.complete.connect(self.job_done); self.job.failed.connect(self.job_failed); self.job.finished.connect(self.job_finished)
        self.timer.start(750); self.job.start()
    def poll_log(self):
        if self.current_job_dir:
            path=self.current_job_dir/'xtb.log'
            if path.exists():
                text=path.read_text(encoding='utf-8',errors='replace')[-26000:]
                self.log.setPlainText('Job folder: '+str(self.current_job_dir)+'\n\n'+text)
                self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())
    def cancel_job(self):
        if self.job and self.job.isRunning(): self.job.cancel.set(); self.job_status.setText('Cancellation requested; waiting for geometry preparation / engine to stop safely.')
    def job_done(self,result):
        if 'homo' in result:
            self.last_quantum=result
            self.quantum_summary.setText(f"HOMO  {result['homo']:.4f} eV     LUMO  {result['lumo']:.4f} eV     Gap  {result['gap']:.4f} eV")
            self.job_status.setText('Engine terminated normally. Uncalibrated GFN2-xTB result • single conformer • no surface model.')
            self.apply_a.setEnabled(True); self.apply_b.setEnabled(True)
        else:
            self.quantum_summary.setText('3D geometry prepared • no orbital calculation performed')
            self.log.setPlainText(json.dumps(result,indent=2))
            self.job_status.setText('Geometry saved as input.xyz and input.mol in the job folder. No global-minimum guarantee.')
    def job_failed(self,text):
        self.last_quantum=None; self.quantum_summary.setText('No accepted result'); self.job_status.setText(text)
        self.log.append('\nJob folder: '+str(self.current_job_dir)+'\n'+text)
    def job_finished(self):
        self.timer.stop(); self.poll_log(); self.run.setEnabled(True); self.prepare.setEnabled(True); self.cancel_btn.setEnabled(False)
        self.progress.setRange(0,1); self.progress.setValue(1 if self.last_quantum else 0)
    def apply_quantum(self,key):
        if not self.last_quantum:return
        if not self.accept.isChecked():return self.fail('Read and accept the uncalibrated-energy warning first.')
        r=self.last_quantum
        self.fields['smiles_'+key].setText(r['canonical_smiles']); self.fields['homo_'+key].setText(f"{r['homo']:.6f}"); self.fields['lumo_'+key].setText(f"{r['lumo']:.6f}")
        if not self.fields['dye_'+key].text().strip():self.fields['dye_'+key].setText(r['formula']+' / computed molecule')
        self.quantum_assignments[key]=r
        self.update_structure_status()
        note=f"Dye {key.upper()}: GFN2-xTB; {r['solvent']}; uncalibrated orbitals; job {r['job_folder']}. Review reference compatibility before screening."
        self.fields['source'].setText((self.fields['source'].text()+' | '+note).strip(' |'))
        self.origin.setCurrentIndex(0) # Mixed record: do not relabel manually entered CB/redox as computed.
        self.tabs.setCurrentWidget(self.setup_page); self.statusBar().showMessage('Result applied; set CB and redox explicitly, then evaluate. No automatic device validation.')
    def closeEvent(self,event):
        if self.job and self.job.isRunning():
            self.cancel_job(); QMessageBox.information(self,'Job running','Cancellation requested. Wait for the job to stop, then close the window.'); event.ignore(); return
        super().closeEvent(event)

if __name__=='__main__':
    app=QApplication(sys.argv); app.setApplicationName('DSSCWorkbenchPrototype'); configure_theme(app)
    window=Window(); window.show(); sys.exit(app.exec())

import sys, json, math
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPen, QBrush, QFont
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem, QTextEdit, QMessageBox, QHeaderView)
from legacy_app import Window as PreviousWindow
from core import screen

class Window(PreviousWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('DSSC Workbench — research prototype 0.2')
        self.output.setPlaceholderText('Results appear here after Evaluate alignment. Imported data can be viewed in Experimental records.')
        self.view.setBackgroundBrush(QBrush(QColor('#ffffff')))
        self.view.setRenderHints(self.view.renderHints())
        self.last_levels = None
        self.records_cache = []
        page=QWidget(); box=QVBoxLayout(page)
        intro=QLabel('Locally saved records. CSV imports are unvalidated; select a row to inspect every original column. Importing does not train a model.')
        intro.setWordWrap(True); box.addWidget(intro)
        self.table=QTableWidget(0,4)
        self.table.setHorizontalHeaderLabels(['ID','Saved (UTC)','Experiment','Record type'])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self.show_record)
        box.addWidget(self.table)
        self.details=QTextEdit(); self.details.setReadOnly(True); box.addWidget(self.details)
        bar=QHBoxLayout()
        for name,handler in [('Refresh records',self.refresh_records),('Load selected PCE inputs',self.load_selected_pce)]:
            b=QPushButton(name); b.clicked.connect(handler); bar.addWidget(b)
        box.addLayout(bar)
        self.tabs.addTab(page,'Experimental records')
        self.refresh_records()
    def evaluate(self):
        try:
            f=self.payload()['fields']; cb=float(f['cb']); redox=float(f['redox'])
            levels=[('CB',cb),('Redox',redox)]; blocks=[]
            for key in ('a','b'):
                h,l=f['homo_'+key],f['lumo_'+key]
                if key=='b' and not h and not l: continue
                r=screen(h,l,cb,redox,self.tol.value())
                label=f['dye_'+key] or 'Dye '+key.upper()
                levels.extend([(key.upper()+' HOMO',float(h)),(key.upper()+' LUMO',float(l))])
                def status(s):
                    if s.startswith('Favorable'): return 'Favorable'
                    if s.startswith('Unfavorable'): return 'Unfavorable'
                    return 'Borderline / inconclusive'
                blocks.append(f"{label}\n  Electron injection alignment: {status(r['injection_screen'])}  |  LUMO − CB = {r['injection_margin_eV']:.3f} eV\n  Dye regeneration alignment: {status(r['regeneration_screen'])}  |  Redox − HOMO = {r['regeneration_margin_eV']:.3f} eV")
            self.output.setPlainText('ENERGY ALIGNMENT RESULTS\n\n'+'\n\n'.join(blocks)+f"\n\nScreening tolerance: {self.tol.value():.3f} eV\nThese are orbital-energy differences, not measured rates, reaction free energies or proof of device performance. Energy transfer between dyes is not modeled.")
            self.draw(levels)
        except (ValueError,TypeError) as e: self.fail(e)
    def draw(self,levels):
        self.last_levels=levels; s=self.scene; s.clear()
        font=QFont(); font.setPointSize(10)
        def text(txt,x,y,color='#202b39'):
            item=s.addText(txt,font); item.setDefaultTextColor(QColor(color)); item.setPos(x,y); return item
        values=dict(levels); lo=math.floor((min(values.values())-0.25)*2)/2; hi=math.ceil((max(values.values())+0.25)*2)/2
        top,bottom=90,530
        def yy(v): return top+(hi-v)/(hi-lo)*(bottom-top)
        text('Energy alignment — vacuum electron energy (eV)',75,8)
        text('Higher position = higher electron energy. Lines are levels, not transfer rates or proven pathways.',75,34,'#475569')
        s.addLine(95,top,95,bottom,QPen(QColor('#334155'),2))
        v=lo
        while v<=hi+1e-9:
            y=yy(v); s.addLine(95,y,935,y,QPen(QColor('#e2e8f0'),1))
            text(f'{v:.1f}',35,y-12,'#475569'); v+=0.5
        columns=[('CB','Semiconductor',160,'#1165a5'),('Redox','Electrolyte',360,'#8751a3'),('A','Dye A',560,'#007c65'),('B','Dye B',760,'#c26a16')]
        for group,title,x,color in columns:
            keys=[group] if group in ('CB','Redox') else [group+' HOMO',group+' LUMO']
            if not any(k in values for k in keys): continue
            text(title,x-5,top-32,color)
            for key in keys:
                if key not in values: continue
                y=yy(values[key]); s.addLine(x,y,x+130,y,QPen(QColor(color),4))
                text(f'{key}: {values[key]:.3f} eV',x,y-27,color)
        s.setSceneRect(0,0,960,580)
        self.view.fitInView(s.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio)
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if getattr(self,'last_levels',None): self.view.fitInView(self.scene.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio)
    def refresh_records(self):
        self.records_cache=self.store.records(); self.table.setRowCount(len(self.records_cache))
        for i,r in enumerate(self.records_cache):
            p=r['payload']; row=p.get('experimental_csv',{}); name=row.get('experiment_name') or p.get('fields',{}).get('name','')
            typ='CSV — unvalidated' if 'experimental_csv' in p else 'Manual / JSON record'
            for j,v in enumerate([r['id'],r['created'],name,typ]): self.table.setItem(i,j,QTableWidgetItem(str(v)))
    def selected_record(self):
        i=self.table.currentRow()
        return self.records_cache[i] if 0<=i<len(self.records_cache) else None
    def show_record(self):
        rec=self.selected_record()
        self.details.setPlainText(json.dumps(rec['payload'],indent=2,ensure_ascii=False) if rec else 'Select a record to inspect it.')
    def load_selected_pce(self):
        rec=self.selected_record()
        if not rec: QMessageBox.information(self,'Select a record','Select a record first.'); return
        p=rec['payload']; row=p.get('experimental_csv',{})
        mapping={'jsc':'jsc_mA_cm2','voc':'voc_V','ff':'ff_fraction','pin':'pin_mW_cm2'}
        vals={k:str(row.get(col,'')).strip() for k,col in mapping.items()}
        if not all(vals.values()):
            QMessageBox.information(self,'Incomplete record','The selected CSV row does not contain all four PCE inputs. No fields were changed.'); return
        for k,v in vals.items(): self.pce[k].setText(v)
        self.pce_out.setText('Inputs loaded from an unvalidated record. Click Calculate scenario PCE.')
        self.tabs.setCurrentIndex(2)
    def import_csv(self):
        super().import_csv()
        if hasattr(self,'table'): self.refresh_records()
    def import_records(self):
        super().import_records()
        if hasattr(self,'table'): self.refresh_records()
    def save(self):
        super().save()
        if hasattr(self,'table'): self.refresh_records()

if __name__=='__main__':
    app=QApplication(sys.argv); app.setApplicationName('DSSCWorkbenchPrototype')
    window=Window(); window.show(); sys.exit(app.exec())

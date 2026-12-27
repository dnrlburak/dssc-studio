"""Local visual editor. No user-facing chemical text syntax is required."""
import math
from PySide6.QtCore import Qt
from PySide6.QtGui import QPen,QColor,QFont,QBrush,QKeySequence,QShortcut,QPainter
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QComboBox,QSpinBox,
 QPushButton,QLabel,QGraphicsView,QGraphicsScene,QMessageBox,QFileDialog,QCheckBox)
from drawing_model import Drawing

class SketchScene(QGraphicsScene):
    def __init__(self,owner):
        super().__init__(owner); self.owner=owner; self.model=Drawing(); self.pending=None
        self.setSceneRect(0,0,1400,850); self.setBackgroundBrush(QColor('#ffffff'))
    def redraw(self):
        self.clear(); pen=QPen(QColor('#334155'),2.5)
        for a,b,order in self.model.bonds:
            x,y,*_=self.model.atoms[a]; xx,yy,*_=self.model.atoms[b]
            dx,dy=xx-x,yy-y; n=max(math.hypot(dx,dy),1); ox,oy=-dy/n*7,dx/n*7
            offsets=[0] if order==1 else ([-.5,.5] if order==2 else [-1,0,1])
            for off in offsets: self.addLine(x+ox*off,y+oy*off,xx+ox*off,yy+oy*off,pen)
        for i,(x,y,el,charge) in enumerate(self.model.atoms):
            active=i==self.pending
            if el!='C' or self.owner.show_c.isChecked() or active:
                self.addEllipse(x-13,y-13,26,26,QPen(QColor('#0d9488') if active else QColor('#ffffff'),2),QBrush(QColor('white')))
                label=el+(('+' if charge==1 else '-'+'' if charge==-1 else ('+'+str(charge)) if charge>0 else str(charge)) if charge else '')
                t=self.addText(label,QFont('Segoe UI',12));t.setDefaultTextColor(QColor({'O':'#dc2626','N':'#2563eb','S':'#a16207','F':'#15803d','B':'#9333ea'}.get(el,'#24364b')))
                t.setPos(x-t.boundingRect().width()/2,y-t.boundingRect().height()/2)
            elif not any(i in b[:2] for b in self.model.bonds):
                self.addEllipse(x-4,y-4,8,8,QPen(QColor('#334155')),QBrush(QColor('#334155')))
        self.owner.count.setText(f'{len(self.model.atoms)} atoms  |  {len(self.model.bonds)} bonds  |  Validate before use')
    def mousePressEvent(self,event):
        if event.button()!=Qt.MouseButton.LeftButton: return super().mousePressEvent(event)
        x,y=event.scenePos().x(),event.scenePos().y(); m=self.model
        hit=next((i for i,a in enumerate(m.atoms) if math.hypot(a[0]-x,a[1]-y)<19),None)
        mode=self.owner.mode.currentText()
        try:
            if mode=='Ring': m.add_ring(x,y,self.owner.ring.currentText()); self.pending=None
            elif mode in ('Atom','Chain'):
                if hit is None:
                    hit=m.add_atom(x,y,self.owner.element.currentText(),self.owner.charge.value())
                    if mode=='Chain' and self.pending is not None: m.set_bond(self.pending,hit,int(self.owner.order.currentText()))
                elif mode=='Atom': m.set_atom(hit,self.owner.element.currentText(),self.owner.charge.value())
                elif self.pending is not None and hit!=self.pending: m.set_bond(self.pending,hit,int(self.owner.order.currentText()))
                self.pending=hit if mode=='Chain' else None
            elif mode=='Bond' and hit is not None:
                if self.pending is None: self.pending=hit
                elif self.pending!=hit: m.set_bond(self.pending,hit,int(self.owner.order.currentText())); self.pending=None
            elif mode=='Move':
                if self.pending is None: self.pending=hit
                else: m.move(self.pending,x,y);self.pending=None
            elif mode=='Delete':
                if hit is not None: m.delete_atom(hit)
                else:
                    for j,(a,b,o) in enumerate(m.bonds):
                        ax,ay,*_=m.atoms[a]; bx,by,*_=m.atoms[b]; dx,dy=bx-ax,by-ay
                        t=max(0,min(1,((x-ax)*dx+(y-ay)*dy)/max(dx*dx+dy*dy,1)))
                        if math.hypot(x-ax-t*dx,y-ay-t*dy)<10: m.delete_bond(j);break
                self.pending=None
            self.owner.invalidate();self.redraw()
        except Exception as e: QMessageBox.warning(self.owner,'Drawing',str(e))

class Sketcher(QWidget):
    def __init__(self,on_structure,parent=None):
        super().__init__(parent);self.on_structure=on_structure
        box=QVBoxLayout(self)
        title=QLabel('Structure Studio');title.setStyleSheet('font-size:26px;font-weight:700;color:#0f766e;');box.addWidget(title)
        info=QLabel('Draw a chemical structure — no text notation needed. Ring: click empty canvas. Chain: click successive positions. Bond: click two atoms. Move: click atom, then destination. Hydrogens are implicit.'); info.setWordWrap(True);box.addWidget(info)
        row=QHBoxLayout();self.mode=QComboBox();self.mode.addItems(['Ring','Chain','Atom','Bond','Move','Delete'])
        self.element=QComboBox();self.element.addItems(['C','N','O','B','F','S','P','Cl','Br','I','Si','Zn','Cu','Ru','Ti'])
        self.charge=QSpinBox();self.charge.setRange(-4,4)
        self.order=QComboBox();self.order.addItems(['1','2','3'])
        for title,w in [('Tool',self.mode),('Element',self.element),('Charge',self.charge),('Bond',self.order)]:row.addWidget(QLabel(title));row.addWidget(w)
        box.addLayout(row);row=QHBoxLayout();self.ring=QComboBox();self.ring.addItems(['Benzene','Cyclohexane','Cyclopentane','Pyridine','Pyrrole (NH)']);row.addWidget(QLabel('Ring template'));row.addWidget(self.ring)
        self.show_c=QCheckBox('Show carbon labels');self.show_c.setChecked(True);row.addWidget(self.show_c)
        for text,fn in [('Undo',self.undo),('Redo',self.redo),('Clear',self.clear)]:
            b=QPushButton(text);b.clicked.connect(fn);row.addWidget(b)
        box.addLayout(row);self.count=QLabel('No atoms yet');box.addWidget(self.count)
        self.scene=SketchScene(self);self.view=QGraphicsView(self.scene);self.view.setRenderHint(QPainter.RenderHint.Antialiasing);self.view.setMinimumHeight(340);box.addWidget(self.view,1)
        self.view.setSceneRect(0,0,1400,850)
        row=QHBoxLayout()
        for title,fn in [('Fit',self.fit),('Zoom +',lambda:self.view.scale(1.2,1.2)),('Zoom -',lambda:self.view.scale(1/1.2,1/1.2)),('Open MOL / SDF',self.open_file),('Save MOL',self.save_file),('Clean 2D',self.clean),('Validate → Molecule lab',self.validate)]:
            b=QPushButton(title);b.clicked.connect(fn);row.addWidget(b)
        box.addLayout(row)
        self.message=QLabel('Offline research editor. No stereochemical wedges, automatic fused-ring merging, or metal coordination support. Save complex structures as MOL/SDF in an external editor if needed.');self.message.setWordWrap(True);box.addWidget(self.message)
        self.mode.currentTextChanged.connect(self.reset_pending);self.show_c.toggled.connect(self.scene.redraw)
        self.shortcuts=[]
        for seq,fn in [('Ctrl+Z',self.undo),('Ctrl+Y',self.redo),('Escape',self.reset_pending)]:
            s=QShortcut(QKeySequence(seq),self);s.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut);s.activated.connect(fn);self.shortcuts.append(s)
    def fit(self):
        rect=self.scene.itemsBoundingRect().adjusted(-80,-80,80,80) if self.scene.model.atoms else self.scene.sceneRect()
        self.view.fitInView(rect,Qt.AspectRatioMode.KeepAspectRatio)
    def invalidate(self):self.message.setText('Drawing changed. Validate to update Molecule lab. Previously validated structures remain separate until then.')
    def reset_pending(self,*args):self.scene.pending=None;self.scene.redraw()
    def undo(self):self.scene.model.undo();self.reset_pending();self.invalidate()
    def redo(self):self.scene.model.redo();self.reset_pending();self.invalidate()
    def clear(self):
        if QMessageBox.question(self,'Clear canvas','Clear the drawing? Undo can restore it.')==QMessageBox.StandardButton.Yes:
            self.scene.model.clear();self.reset_pending();self.invalidate()
    def to_mol(self):
        from rdkit import Chem
        from rdkit.Geometry import Point3D
        m=self.scene.model
        if not m.atoms:raise ValueError('Draw or open a molecule first.')
        rw=Chem.RWMol()
        for x,y,el,charge in m.atoms:
            atom=Chem.Atom(el);atom.SetFormalCharge(charge);rw.AddAtom(atom)
        types={1:Chem.BondType.SINGLE,2:Chem.BondType.DOUBLE,3:Chem.BondType.TRIPLE}
        for a,b,o in m.bonds:rw.AddBond(a,b,types[o])
        mol=rw.GetMol();Chem.SanitizeMol(mol)
        if len(Chem.GetMolFrags(mol))!=1:raise ValueError('The drawing contains disconnected fragments. Connect the structure or use one dye at a time.')
        conf=Chem.Conformer(len(m.atoms));conf.Set3D(False)
        for i,(x,y,*_) in enumerate(m.atoms):conf.SetAtomPosition(i,Point3D(x/35,-y/35,0))
        mol.AddConformer(conf);return mol
    def load_mol(self,mol):
        from rdkit import Chem
        from rdkit.Chem import rdDepictor
        if mol is None:raise ValueError('The file does not contain a readable first structure.')
        if any(a.GetChiralTag()!=Chem.ChiralType.CHI_UNSPECIFIED for a in mol.GetAtoms()) or any(b.GetStereo()!=Chem.BondStereo.STEREONONE for b in mol.GetBonds()):
            raise ValueError('This editor cannot preserve stereochemistry. Open this file directly in Molecule lab instead.')
        mol=Chem.Mol(mol);Chem.Kekulize(mol,clearAromaticFlags=True);rdDepictor.Compute2DCoords(mol)
        conf=mol.GetConformer();atoms=[];bonds=[]
        for atom in mol.GetAtoms():
            p=conf.GetAtomPosition(atom.GetIdx());atoms.append([p.x*35+600,-p.y*35+350,atom.GetSymbol(),atom.GetFormalCharge()])
        for b in mol.GetBonds():
            order=b.GetBondTypeAsDouble()
            if order not in (1,2,3):raise ValueError('Unsupported bond type. Use Molecule lab to preserve this structure.')
            bonds.append((b.GetBeginAtomIdx(),b.GetEndAtomIdx(),int(order)))
        if any(a.GetIsotope() or a.GetNumRadicalElectrons() for a in mol.GetAtoms()):raise ValueError('Isotope/radical annotations are not supported by the visual editor. Open in Molecule lab instead.')
        self.scene.model.replace(atoms,bonds);self.reset_pending();self.fit();self.invalidate()
    def open_file(self):
        path,_=QFileDialog.getOpenFileName(self,'Open structure','','Structure (*.mol *.sdf)')
        if not path:return
        try:
            from rdkit import Chem
            mol=next(iter(Chem.SDMolSupplier(path,removeHs=False)),None) if path.lower().endswith('.sdf') else Chem.MolFromMolFile(path,removeHs=False)
            self.load_mol(mol)
        except Exception as e:QMessageBox.warning(self,'Import',str(e))
    def save_file(self):
        try:
            from rdkit import Chem
            mol=self.to_mol();path,_=QFileDialog.getSaveFileName(self,'Save drawn structure','structure.mol','MOL (*.mol)')
            if path:Chem.MolToMolFile(mol,path)
        except Exception as e:QMessageBox.warning(self,'Save structure',str(e))
    def clean(self):
        try:self.load_mol(self.to_mol())
        except Exception as e:QMessageBox.warning(self,'Clean structure',str(e))
    def validate(self):
        try:
            from rdkit import Chem
            mol=self.to_mol();self.on_structure(Chem.MolToSmiles(mol));self.message.setText('Structure validated and transferred. No orbital calculation has been performed.')
        except Exception as e:QMessageBox.warning(self,'Check structure',str(e))

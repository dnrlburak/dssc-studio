"""Offline embedded JSME, Qt buttons transfer MOL; no visible SMILES input."""
import json
from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QLabel,QMessageBox,QFileDialog
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEnginePage,QWebEngineProfile,QWebEngineUrlRequestInterceptor,QWebEngineSettings
from editor_assets import locate

class LocalOnly(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self,info):
        if info.requestUrl().scheme() not in ('file','qrc','data','blob','about'):
            info.block(True)

class LocalPage(QWebEnginePage):
    def acceptNavigationRequest(self,url,navtype,is_main):
        return url.scheme() in ('file','qrc','data','about','blob')

class AdvancedEditor(QWidget):
    def __init__(self,on_mol,parent=None):
        super().__init__(parent); self.on_mol=on_mol
        root=Path(__file__).resolve().parent
        script=locate(root/'vendor'/'jsme')
        if not script: raise RuntimeError('Run Setup.bat with internet once to install the advanced editor.')
        box=QVBoxLayout(self)
        heading=QLabel('Structure Studio  /  Advanced drawing'); heading.setStyleSheet('font-size:24px;font-weight:700;color:#0f766e');box.addWidget(heading)
        note=QLabel('Draw with the editor tools, or open a MOL file. No text notation is required. Review charge, stereochemistry and metal bonding before calculation. Editor resources are local; remote web requests are blocked.')
        note.setWordWrap(True);box.addWidget(note)
        self.profile=QWebEngineProfile(self)
        self.guard=LocalOnly(self.profile);self.profile.setUrlRequestInterceptor(self.guard)
        self.view=QWebEngineView();self.view.setMinimumHeight(460)
        self.page=LocalPage(self.profile,self.view);self.view.setPage(self.page)
        self.page.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls,False)
        self.page.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls,True)
        self.status=QLabel('Loading local editor...')
        row=QHBoxLayout()
        for caption,fn in [('Validate → Molecule lab',self.transfer),('Open MOL',self.open_mol),('Save MOL',self.save_mol),('Clear canvas',self.clear)]:
            b=QPushButton(caption);b.clicked.connect(fn);row.addWidget(b)
        box.addLayout(row);box.addWidget(self.view,1);box.addWidget(self.status)
        html="""<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;height:100%;background:#fff;font-family:Segoe UI}#editor{height:100%;width:100%}</style>
<script>window.editorReady=false;function jsmeOnLoad(){window.editor=new JSApplet.JSME('editor','100%','100%',{options:'newlook,stereo,atommovebutton,hydrogens,nomultipart,noreaction,nosearchinchiKey',guicolor:'#e7f2f5'});window.editorReady=true;}</script>
<script src="SCRIPT"></script></head><body><div id="editor">Loading drawing tools...</div></body></html>"""
        html=html.replace('SCRIPT',script.as_uri())
        host=root/'editor_host.html';host.write_text(html,encoding='utf-8')
        self.view.load(QUrl.fromLocalFile(str(host)))
        self.view.loadFinished.connect(self.loaded)
    def loaded(self,ok):
        self.status.setText('Local page loaded. If tools do not appear, rerun Setup.bat; the basic editor is also available.' if ok else 'Editor load failed; use the basic editor or rerun Setup.bat.')
    def get_mol(self,callback):
        self.page.runJavaScript("(function(){try{return window.editorReady?window.editor.molFile():null;}catch(e){return null;}})()",callback)
    def transfer(self):
        def accept(block):
            if not block:return QMessageBox.warning(self,'Editor not ready','Draw a structure and wait for the editor to load.')
            self.on_mol(block)
        self.get_mol(accept)
    def clear(self):
        if QMessageBox.question(self,'Clear drawing','Discard the current drawing?')==QMessageBox.StandardButton.Yes:
            self.page.runJavaScript('if(window.editorReady)window.editor.reset();')
    def open_mol(self):
        p,_=QFileDialog.getOpenFileName(self,'Open molecule','','MOL files (*.mol)')
        if not p:return
        try:
            text=Path(p).read_text(encoding='utf-8-sig')
            self.page.runJavaScript('window.editorReady ? (window.editor.readMolFile('+json.dumps(text)+'), true) : false',lambda ok:self.status.setText('Structure loaded; validate before use.' if ok else 'Editor not ready; please retry.'))
        except Exception as e:QMessageBox.warning(self,'Import',str(e))
    def save_mol(self):
        def save(block):
            if not block:return
            p,_=QFileDialog.getSaveFileName(self,'Save drawing','','MOL files (*.mol)')
            if p:
                try:Path(p).write_text(block,encoding='utf-8')
                except Exception as e:QMessageBox.warning(self,'Save',str(e))
        self.get_mol(save)

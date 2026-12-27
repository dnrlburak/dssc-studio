"""Install official JSME distribution. No user data is transmitted."""
import hashlib, io, json, shutil, urllib.request, zipfile
from pathlib import Path, PurePosixPath
URL='https://jsme-editor.github.io/downloads/JSME_2024-04-29.zip'
LIMIT=64*1024*1024

def locate(root):
    root=Path(root)
    return next(root.rglob('jsme.nocache.js'),None) if root.exists() else None

def safe_members(z):
    total=0
    for info in z.infolist():
        p=PurePosixPath(info.filename)
        if p.is_absolute() or '..' in p.parts or '\\' in info.filename or ':' in info.filename:
            raise ValueError('Unsafe archive member')
        total+=info.file_size
        if total>LIMIT*4: raise ValueError('Expanded archive too large')
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise ValueError('Archive symbolic links are not accepted')
    return z.infolist()

def install(root):
    root=Path(root); destination=root/'vendor'/'jsme'
    if locate(destination): return
    print('Downloading the official JSME editor (no molecule or experiment data sent)...',flush=True)
    req=urllib.request.Request(URL,headers={'User-Agent':'DSSC-Studio-Setup/0.6'})
    with urllib.request.urlopen(req,timeout=90) as response:
        data=response.read(LIMIT+1)
    if len(data)>LIMIT: raise ValueError('Editor download exceeded size limit')
    stage=root/'vendor'/'jsme_installing'
    if stage.exists(): shutil.rmtree(stage)
    stage.mkdir(parents=True)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            members=safe_members(z); z.extractall(stage,members)
        if not locate(stage): raise ValueError('Official distribution does not contain the expected editor')
        if not list(stage.rglob('*icense*')): raise ValueError('License file missing in distribution')
        (stage/'INSTALL_RECORD.json').write_text(json.dumps({'url':URL,'sha256_downloaded':hashlib.sha256(data).hexdigest(),'note':'Integrity record only; not an independent publisher checksum.'},indent=2))
        if destination.exists(): shutil.rmtree(destination)
        stage.rename(destination)
    finally:
        if stage.exists(): shutil.rmtree(stage)

if __name__=='__main__': install(Path(__file__).resolve().parent)

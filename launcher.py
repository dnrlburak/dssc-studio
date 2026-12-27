"""Local Windows development launcher; no chemistry engine is downloaded."""
import sys
import os
import venv
import subprocess
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / "Scripts" / "python.exe"
MARKER = ENV / "dssc_dependencies.sha256"

def run(args):
    subprocess.run([str(x) for x in args], cwd=str(ROOT), check=True)

def main():
    if os.name != "nt":
        raise RuntimeError("These launchers are for Windows. See README.md for other platforms.")
    if not ((3, 11) <= sys.version_info[:2] < (3, 14)):
        raise RuntimeError("Use 64-bit Python 3.12 (supported launcher range: 3.11-3.13).")
    if sys.maxsize <= 2**32:
        raise RuntimeError("64-bit Python is required. Install Python 3.12 64-bit.")
    os.chdir(ROOT)
    if not PYTHON.exists():
        print("Creating the private application environment...", flush=True)
        venv.EnvBuilder(with_pip=True).create(ENV)
    req = ROOT / "requirements.txt"
    signature = hashlib.sha256(req.read_bytes()).hexdigest()
    mode = sys.argv[1] if len(sys.argv) > 1 else "run"
    ready = MARKER.exists() and MARKER.read_text().strip() == signature
    if not ready or mode == "setup":
        print("Installing application packages. Internet access is required...", flush=True)
        run([PYTHON, "-m", "pip", "install", "-r", req])
        run([PYTHON, "-c", "import PySide6; from PySide6 import QtWebEngineWidgets; from rdkit import Chem"])
        MARKER.write_text(signature, encoding="utf-8")
    try:
        from editor_assets import install
        install(ROOT)
    except Exception as exc:
        print("Advanced editor not installed: " + str(exc), flush=True)
        print("The basic offline editor remains available. Rerun Setup.bat with internet to retry.", flush=True)
    if mode == "setup":
        print("Setup complete. Double-click Start.bat to open DSSC Studio.")
    else:
        print("Opening DSSC Studio...", flush=True)
        run([PYTHON, ROOT / "app.py"])

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("\nDSSC could not finish: " + str(exc), file=sys.stderr)
        print("Keep this window open and share the error text. Do not delete your data.", file=sys.stderr)
        sys.exit(1)

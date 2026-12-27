# DSSC Studio (v0.6)

Desktop scientific Python workbench for **Dye-Sensitized Solar Cell (DSSC)** exploratory research, built with **PySide6 / QtWebEngine**, **RDKit**, and an offline embedded **JSME** molecular editor.

## Key Features

- **Structure Studio (`advanced_editor.py`, `sketcher.py`):** Offline embedded JSME molecular drawing editor inside a sandboxed QtWebEngine tab (blocking remote requests), with a native fallback sketcher and MOL file import/export.
- **Molecule Lab (`chemistry.py`, `research.py`):** MOL → RDKit canonical structure validation, structural motif and ring descriptors, 3D geometry preparation, and optional external `xTB` subprocess adapter (user-supplied binary, never bundled).
- **Research Tools (`research_panel.py`, `research.py`):**
  - Conditional ideal FRET efficiency $E = 1 / (1 + (r / R_0)^6)$ and transfer rate $k = (R_0 / r)^6 / \tau_D$ from user-supplied $r$, $R_0$, and $\tau_D$.
  - Two-dye non-interacting additive absorbance CSV analysis ($A_{\text{total}} = A_A + A_B$, absorptance $= 1 - 10^{-A_{\text{total}}}$).
  - JSON export of analysis outputs with explicit assumptions and input provenance.
- **Automated Unit Tests (41 tests):** Pure standard-library tests covering chemistry log parsing/process timeouts (`test_chemistry.py`), core screening & storage (`test_core.py`), drawing model & undo invariants (`test_drawing.py`), and FRET/optics/archive safety (`test_research.py`).

## Setup & Usage (Windows)

Requires **Python 3.12 (64-bit)**.

```powershell
# Automated setup (creates .venv, installs PySide6 + RDKit, downloads official JSME editor locally)
.\Setup.bat

# Launch the desktop workbench
.\Start.bat
```

Or run manually:

```bash
python -m venv .venv
pip install -r requirements.txt
python editor_assets.py   # downloads official JSME distribution into vendor/jsme/
python app.py
```

## Running Unit Tests

The 41 non-GUI unit tests use only the Python standard library and run cross-platform without Qt or RDKit:

```bash
python -m unittest discover -p "test_*.py" -v
```

## Scientific Scope & Boundaries

- **xTB / Orbitals:** The `xTB` adapter supports user-supplied native `xTB` binaries and is not bundled. GFN2-xTB orbitals are semiempirical and are not calibrated to CV, $\text{TiO}_2$, or electrolyte energy levels. No DFT/TD-DFT, excited-state branching, surface adsorption, or molecular PCE prediction is performed.
- **FRET:** Uses the ideal isolated-pair Förster formula with user-supplied $R_0$; it does not model charge injection, orientation distributions, or surface quenching.
- **Optics:** Two-dye additive absorbance assumes a consistent optical basis without scattering, reflection, or AM1.5G solar weighting. Negative absorbance inputs are rejected rather than clipped.
- **Reference:** S. J. Jang, *Effects of Donor-Acceptor Quantum Coherence and Non-Markovian Bath on the Distance Dependence of Resonance Energy Transfer*, J. Phys. Chem. C 123, 5767–5775 (2019).

## Third-Party Notices

See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md). `editor_assets.py` downloads the official BSD-licensed [JSME](https://jsme-editor.github.io/) distribution locally into `vendor/jsme/` (excluded from Git) and records its SHA-256 hash.

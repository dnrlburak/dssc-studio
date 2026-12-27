import math
import sqlite3
import json
from datetime import datetime, timezone

def number(value):
    x = float(value)
    if not math.isfinite(x):
        raise ValueError('All values must be finite.')
    return x

def to_vacuum(value, scale='vacuum_eV', absolute_nhe=None, fc_vs_nhe=None):
    """Explicit convention: electron energy = -(potential vs NHE + absolute NHE)."""
    value = number(value)
    if scale == 'vacuum_eV':
        return value
    if absolute_nhe is None:
        raise ValueError('An explicit absolute NHE reference is required.')
    offset = number(absolute_nhe)
    if scale == 'NHE_V':
        return -(value + offset)
    if scale == 'Fc_V':
        if fc_vs_nhe is None:
            raise ValueError('Fc/Fc+ potential vs NHE is required for these conditions.')
        return -(value + number(fc_vs_nhe) + offset)
    raise ValueError('Unknown reference scale.')

def classify(margin, tolerance):
    if margin > tolerance:
        return 'Favorable (orbital screening only)'
    if margin < -tolerance:
        return 'Unfavorable (orbital screening only)'
    return 'Borderline / inconclusive'

def screen(homo, lumo, cb, redox, tolerance):
    homo,lumo,cb,redox,tolerance = map(number,(homo,lumo,cb,redox,tolerance))
    if homo >= lumo:
        raise ValueError('HOMO must be below LUMO on the vacuum electron-energy scale.')
    if tolerance < 0:
        raise ValueError('The screening tolerance cannot be negative.')
    injection = lumo-cb
    regeneration = redox-homo
    return {
        'injection_margin_eV': injection,
        'injection_screen': classify(injection,tolerance),
        'regeneration_margin_eV': regeneration,
        'regeneration_screen': classify(regeneration,tolerance),
        'interpretation': 'Heuristic orbital alignment, not a reaction free energy, rate, or device prediction.'
    }

def scenario_pce(jsc_mA_cm2, voc_V, ff, pin_mW_cm2):
    j,v,f,p = map(number,(jsc_mA_cm2,voc_V,ff,pin_mW_cm2))
    if j < 0 or v < 0 or not 0 <= f <= 1 or p <= 0:
        raise ValueError('Require Jsc >= 0, Voc >= 0, 0 <= FF <= 1, Pin > 0.')
    result = 100*j*v*f/p
    if result > 100:
        raise ValueError('PCE above 100%: check units and assumptions.')
    return result

class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY, created TEXT NOT NULL, payload TEXT NOT NULL)')
        self.db.commit()
    def save(self, payload):
        with self.db:
            cur = self.db.execute('INSERT INTO records(created,payload) VALUES(?,?)',
                (datetime.now(timezone.utc).isoformat(),json.dumps(payload,allow_nan=False)))
        return cur.lastrowid
    def records(self):
        return [{'id':i,'created':d,'payload':json.loads(p)} for i,d,p in self.db.execute('SELECT id,created,payload FROM records ORDER BY id')]

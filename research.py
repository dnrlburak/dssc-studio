"""Conditional analytical tools; no trained PCE or aggregation model."""
import math,csv

def finite(x):
    x=float(x)
    if not math.isfinite(x):raise ValueError('Inputs must be finite numbers.')
    return x

def fret(distance_nm,r0_nm,lifetime_ns=None):
    r,r0=map(finite,(distance_nm,r0_nm))
    if r<=0 or r0<=0:raise ValueError('Distance and R0 must be strictly positive.')
    log_ratio=6*(math.log(r)-math.log(r0))
    e=math.exp(-log_ratio)/(1+math.exp(-log_ratio)) if log_ratio>=0 else 1/(1+math.exp(log_ratio))
    out={'efficiency_fraction':e,'efficiency_percent':100*e,'model':'Ideal single donor–acceptor Förster scenario; supplied R0 and distance, not predicted from the structure.'}
    if lifetime_ns is not None:
        t=finite(lifetime_ns)
        if t<=0:raise ValueError('Lifetime must be positive.')
        try:rate=math.exp(-log_ratio)/t*1e9
        except OverflowError:raise ValueError('Rate overflow; review distance and R0.')
        if not math.isfinite(rate):raise ValueError('Rate overflow.')
        out['transfer_rate_s_inverse']=rate
    return out

def trapezoid(x,y):
    return sum((x[i+1]-x[i])*(y[i+1]+y[i])/2 for i in range(len(x)-1))

def analyze_absorbance(rows):
    if len(rows)<2:raise ValueError('At least two wavelengths are required.')
    parsed=[]
    for row in rows:
        w,a,b=map(finite,(row['wavelength_nm'],row['absorbance_a'],row['absorbance_b']))
        if w<=0 or a<0 or b<0:raise ValueError('Wavelengths must be positive and absorbances nonnegative; baseline-correct data first.')
        parsed.append((w,a,b))
    parsed.sort()
    x=[p[0] for p in parsed]
    if any(x[i]>=x[i+1] for i in range(len(x)-1)):raise ValueError('Duplicate wavelengths are not allowed.')
    a=[p[1] for p in parsed];b=[p[2] for p in parsed]
    la=[-math.expm1(-math.log(10)*v) for v in a];lb=[-math.expm1(-math.log(10)*v) for v in b]
    combined=[-math.expm1(-math.log(10)*(aa+bb)) for aa,bb in zip(a,b)]
    mean=trapezoid(x,combined)/(x[-1]-x[0])
    return {'mean_absorptance_unweighted':mean,'mean_a_unweighted':trapezoid(x,la)/(x[-1]-x[0]),'mean_b_unweighted':trapezoid(x,lb)/(x[-1]-x[0]),
        'wavelength_min_nm':x[0],'wavelength_max_nm':x[-1],
        'points':[{'wavelength_nm':w,'absorbance_a':aa,'absorbance_b':bb,'combined_absorptance':c} for (w,aa,bb),c in zip(parsed,combined)],
        'assumptions':'Additive decadic absorbance for noninteracting contributions on the same optical basis. No surface loading, scattering, aggregation, energy transfer, solar weighting, current or PCE prediction.'}

def load_spectra(path):
    with open(path,encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        required={'wavelength_nm','absorbance_a','absorbance_b'}
        if not required.issubset(reader.fieldnames or []):raise ValueError('CSV headers required: '+', '.join(sorted(required)))
        return analyze_absorbance(list(reader))

def inspect_structure(mol):
    from rdkit import Chem
    from rdkit.Chem import Descriptors,rdMolDescriptors
    if mol is None or not mol.GetNumAtoms():raise ValueError('No molecule.')
    patterns={'Carboxylic acid / carboxylate':'[CX3](=O)[OX2H1,OX1-]',
              'Phosphonic acid motif':'P(=O)([OX2H1,OX1-])[OX2H1,OX1-]',
              'Cyano group':'[C]#N'}
    counts={name:len(mol.GetSubstructMatches(Chem.MolFromSmarts(smarts))) for name,smarts in patterns.items()}
    return {'formula':rdMolDescriptors.CalcMolFormula(mol),'formal_charge':Chem.GetFormalCharge(mol),'molecular_weight_g_mol':Descriptors.MolWt(mol),
            'aromatic_atom_count':sum(a.GetIsAromatic() for a in mol.GetAtoms()),'ring_count':rdMolDescriptors.CalcNumRings(mol),
            'motif_counts':counts,'interpretation':'Structural motif counts only. Not an adsorption, aggregation, stability or synthesis prediction. Lack of a listed motif does not imply lack of binding.'}

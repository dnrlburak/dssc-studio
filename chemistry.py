"""Local geometry preparation and native xTB adapter. No fitted PCE model."""
import math, re, json, os, subprocess, time, threading
from pathlib import Path

FLOAT = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][+-]?\d+)?'

def parse_xtb(text, optimized=False):
    if 'normal termination of xtb' not in text.lower():
        raise ValueError('No normal xTB termination marker. Inspect xtb.log; no energies accepted.')
    if re.search(r'(SCC\s+(?:is\s+)?not\s+converged|SCC\s+did\s+not\s+converge|FAILED TO CONVERGE|abnormal termination)',text,re.I):
        raise ValueError('Nonconvergence or abnormal termination detected.')
    if optimized and not re.search(r'GEOMETRY OPTIMIZATION CONVERGED',text,re.I):
        raise ValueError('Geometry optimization convergence was not confirmed.')
    vals={}
    for tag in ('HOMO','LUMO'):
        # The native property table ends each tagged row with energy in eV.
        rows=re.findall(r'^([^\n]*?)\('+tag+r'\)',text,re.M)
        if not rows: raise ValueError('No tagged '+tag+' energy in native xTB output.')
        nums=re.findall(FLOAT,rows[-1])
        if len(nums)<3: raise ValueError('Unrecognized orbital table.')
        vals[tag.lower()]=float(nums[-1].replace('D','E').replace('d','e'))
    if not all(math.isfinite(x) for x in vals.values()) or vals['homo']>=vals['lumo']:
        raise ValueError('Invalid or degenerate frontier energies; inspect electronic state manually.')
    vals['gap']=vals['lumo']-vals['homo']
    return vals

def prepare_geometry(smiles, folder, unpaired=0):
    from rdkit import Chem
    from rdkit.Chem import AllChem, rdMolDescriptors
    mol=Chem.MolFromSmiles(smiles)
    if mol is None or not mol.GetNumAtoms(): raise ValueError('Invalid molecular structure.')
    if len(Chem.GetMolFrags(mol))!=1: raise ValueError('Use one connected molecule, not a mixture or disconnected salt.')
    canonical=Chem.MolToSmiles(mol)
    mol=Chem.AddHs(mol)
    charge=Chem.GetFormalCharge(mol)
    ne=sum(a.GetAtomicNum() for a in mol.GetAtoms())-charge
    if unpaired<0 or unpaired>ne or (ne-unpaired)%2: raise ValueError('Unpaired-electron count is inconsistent with total electron count. Review charge and electronic state.')
    opts=AllChem.ETKDGv3(); opts.randomSeed=42
    if AllChem.EmbedMolecule(mol,opts)!=0: raise ValueError('3D embedding failed. Supply a better structure; no calculation was run.')
    method='ETKDGv3; no force-field relaxation'; converged=None
    if AllChem.MMFFHasAllMoleculeParams(mol):
        rc=AllChem.MMFFOptimizeMolecule(mol,maxIters=500); method='ETKDGv3 + MMFF'; converged=(rc==0)
    elif AllChem.UFFHasAllMoleculeParams(mol):
        rc=AllChem.UFFOptimizeMolecule(mol,maxIters=500); method='ETKDGv3 + UFF'; converged=(rc==0)
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
    Chem.MolToXYZFile(mol,str(folder/'input.xyz'))
    Chem.MolToMolFile(mol,str(folder/'input.mol'))
    result={'canonical_smiles':canonical,'charge':charge,'unpaired_electrons':unpaired,
      'formula':rdMolDescriptors.CalcMolFormula(mol),'geometry_method':method,
      'force_field_converged':converged,'conformer_search':False,
      'warning':'Single generated conformer; not a proven minimum. No surface or dye pair is included.'}
    (folder/'geometry.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result

def build_command(exe, charge, unpaired, optimize, solvent):
    cmd=[str(exe),'input.xyz','--gfn','2','--chrg',str(int(charge)),
         '--uhf',str(int(unpaired)),'--opt' if optimize else '--sp']
    if solvent not in ('gas','acetonitrile','ethanol','water','toluene','dmso'):
        raise ValueError('Unsupported solvent setting.')
    if solvent!='gas': cmd+=['--alpb',solvent]
    return cmd

def run_process(cmd, folder, cancel, threads=4, timeout=7200):
    """Run without shell. Poll for cancellation, write combined output to disk."""
    folder=Path(folder); env=os.environ.copy()
    env['OMP_NUM_THREADS']=str(threads); env['MKL_NUM_THREADS']=str(threads)
    env['OPENBLAS_NUM_THREADS']=str(threads); env['OMP_STACKSIZE']='256M'
    started=time.monotonic()
    flags={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}
    with (folder/'xtb.log').open('w',encoding='utf-8') as log:
        proc=subprocess.Popen(cmd,cwd=folder,stdout=log,stderr=subprocess.STDOUT,env=env,shell=False,**flags)
        try:
            while proc.poll() is None:
                if cancel.is_set(): raise RuntimeError('Calculation cancelled. No energies accepted.')
                if time.monotonic()-started>timeout: raise RuntimeError('Calculation timed out. No energies accepted.')
                time.sleep(.15)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=3)
                except subprocess.TimeoutExpired: proc.kill(); proc.wait()
    if cancel.is_set(): raise RuntimeError('Calculation cancelled. No energies accepted.')
    if proc.returncode: raise RuntimeError('xTB returned exit code '+str(proc.returncode)+'. Inspect xtb.log.')
    return (folder/'xtb.log').read_text(encoding='utf-8',errors='replace')

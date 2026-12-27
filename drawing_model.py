"""Dependency-free graph editing and undo. Not a chemistry validation engine."""
import math
from copy import deepcopy

class Drawing:
    def __init__(self):
        self.atoms=[]; self.bonds=[]; self.undo_stack=[]; self.redo_stack=[]
    def snapshot(self): return deepcopy((self.atoms,self.bonds))
    def checkpoint(self):
        self.undo_stack.append(self.snapshot()); self.undo_stack=self.undo_stack[-100:]; self.redo_stack.clear()
    def undo(self):
        if not self.undo_stack: return False
        self.redo_stack.append(self.snapshot()); self.atoms,self.bonds=self.undo_stack.pop(); return True
    def redo(self):
        if not self.redo_stack: return False
        self.undo_stack.append(self.snapshot()); self.atoms,self.bonds=self.redo_stack.pop(); return True
    def add_atom(self,x,y,element='C',charge=0):
        self.checkpoint(); self.atoms.append([float(x),float(y),element,int(charge)]); return len(self.atoms)-1
    def set_atom(self,i,element,charge):
        self.checkpoint(); self.atoms[i][2:]=[element,int(charge)]
    def set_bond(self,a,b,order=1):
        if a==b: raise ValueError('A bond needs two distinct atoms.')
        if not (0<=a<len(self.atoms) and 0<=b<len(self.atoms)): raise ValueError('Unknown atom.')
        if order not in (1,2,3): raise ValueError('Unsupported bond order.')
        self.checkpoint(); self.bonds=[v for v in self.bonds if set(v[:2])!=set((a,b))]; self.bonds.append((a,b,order))
    def add_ring(self,x,y,kind):
        templates={'Benzene':(6,True,None),'Cyclohexane':(6,False,None),'Cyclopentane':(5,False,None),'Pyridine':(6,True,0),'Pyrrole (NH)':(5,True,0)}
        n,alternating,nitrogen=templates[kind]
        # Refuse overlaps rather than silently merge and change chemical topology.
        radius=52/(2*math.sin(math.pi/n))
        vertices=[(x+radius*math.cos(-math.pi/2+2*math.pi*i/n),y+radius*math.sin(-math.pi/2+2*math.pi*i/n)) for i in range(n)]
        if any(math.hypot(xx-a[0],yy-a[1])<28 for xx,yy in vertices for a in self.atoms):
            raise ValueError('Place the ring in empty space, then connect it with the Bond tool. Fused-ring merging is not supported.')
        self.checkpoint(); start=len(self.atoms)
        for i,(xx,yy) in enumerate(vertices): self.atoms.append([xx,yy,'N' if i==nitrogen else 'C',0])
        for i in range(n):
            order=2 if alternating and ((n==6 and i%2==0) or (n==5 and i in (1,3))) else 1
            self.bonds.append((start+i,start+(i+1)%n,order))
    def delete_atom(self,i):
        self.checkpoint(); self.atoms.pop(i)
        self.bonds=[(a-(a>i),b-(b>i),o) for a,b,o in self.bonds if a!=i and b!=i]
    def delete_bond(self,i): self.checkpoint(); self.bonds.pop(i)
    def move(self,i,x,y): self.checkpoint(); self.atoms[i][:2]=[float(x),float(y)]
    def clear(self): self.checkpoint(); self.atoms=[]; self.bonds=[]
    def replace(self,atoms,bonds): self.checkpoint(); self.atoms=deepcopy(atoms); self.bonds=deepcopy(bonds)

import ifcopenshell, ifcopenshell.geom, ifcopenshell.util.element as ue, numpy as np, pickle, sys, multiprocessing, re
f=ifcopenshell.open(sys.argv[1]); out=sys.argv[2]
s=ifcopenshell.geom.settings(); s.set('use-world-coords',True)
asm={}
for a in f.by_type('IfcElementAssembly'):
    for p in ue.get_decomposition(a): asm[p.id()]=a
res=[]
it=ifcopenshell.geom.iterator(s,f,multiprocessing.cpu_count())
if it.initialize():
    while True:
        sh=it.get(); v=np.array(sh.geometry.verts).reshape(-1,3); fa=np.array(sh.geometry.faces).reshape(-1,3)
        e=f.by_id(sh.id); a=asm.get(sh.id)
        name=(a.Name if a else e.Name) or ''
        tag=(getattr(e,'Tag',None) or e.ObjectType or '')
        m=re.search(r'_([A-ZÅÄÖ]+)-',tag or '')
        res.append((sh.type,name,m.group(1) if m else '',v.astype(np.float32),fa))
        if not it.next(): break
pickle.dump(res,open(out,'wb')); print(len(res))

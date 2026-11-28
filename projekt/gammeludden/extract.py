"""Gammeludden: läs översiktsplaner (A-40-1-0090..0130, 1:200) -> geometri per plan."""
import os, sys, math, pickle, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,os.environ.get('ANBUD_ROOT', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')))
from anbud.pdfplan import Sheet, paired_walls, merge_centerlines, closed_faces, rect_dims
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union
A="/tmp/claude-0/-home-user/5fb1308b-4f92-5326-b547-95bf58f27322/scratchpad/ex/FFU/SH Byggnet/Ritning/Arkitektur/SYSTEMHANDLING/"
SHEETS={'09':'A-40-1-0090','10':'A-40-1-0100','11':'A-40-1-0110','12':'A-40-1-0120','13':'A-40-1-0130'}

def polys(g):
    return [g] if g.geom_type=='Polygon' else [p for p in getattr(g,'geoms',[]) if p.geom_type=='Polygon']

REG={'Hus 1':Polygon([(33,-53.2),(33,-10),(75,-10),(75,-53.2)]),
     'Hus 2':Polygon([(39.3,-53.2),(91.3,-53.2),(91.3,-73),(39.3,-73)]),
     'Hus 3':Polygon([(91.5,-81.5),(100.6,-70.2),(135,-80),(135,-105),(91.5,-105)])}

def outlines(s, close=2.0):
    segs=s.segments(r'A-01S[CF]|A-27F|A-27C',('s','fs','f'))+s.segments(r'A-42D',('s',))
    g=unary_union([x.buffer(close/2) for x in segs])
    filled=unary_union([Polygon(p.exterior) for p in polys(g)]).buffer(-close/2,join_style=2)
    out={}
    for h,R in REG.items():
        q=filled.intersection(R).buffer(-1.6,join_style=2).buffer(1.6,join_style=2).intersection(filled)
        ps=[p for p in polys(q) if p.area>=30]
        if ps: out[h]=unary_union(ps).simplify(0.03)
    return out

def read(plan):
    s=Sheet(A+SHEETS[plan]+'.pdf',scale=200)
    d={'plan':plan}
    d['outlines']=outlines(s)
    d['ext_segs']=[x for x in s.segments(r'A-01SC',('s',)) if x.length>0.3]
    w=paired_walls(s.segments(r'A-27B',('s','fs','f')),0.12,0.32,min_len=0.25)
    d['walls']=[(cl,t) for cl,t in merge_centerlines(w,off_tol=0.05,gap=0.15) if cl.length>=0.5]
    d['cols']=[f for f in closed_faces(s.segments(r'A-27D',('s','fs','f'))) if 0.12<=rect_dims(f)[0]<=0.6 and rect_dims(f)[1]<=0.8]
    d['hiss']=[f for f in closed_faces(s.segments(r'A-71',('s','fs','f'))) if f.area>2.0]
    d['trapp']=unary_union([x.buffer(0.3) for x in s.segments(r'A-01SH',('s',))])
    d['schakt']=[f for f in closed_faces(s.segments(r'A-27HF',('s','fs','f'))) if f.area>0.15]
    d['texts']=[t for t in s.texts()]
    d['lgh']=[g for g in s.fills(r'A-A-BOA',color=None) if g.area>8]
    return d

if __name__=='__main__':
    D={p:read(p) for p in SHEETS}
    for p,d in D.items():
        print(p,'outlines',{h:round(o.area) for h,o in d['outlines'].items()},'walls',len(d['walls']),round(sum(c.length for c,t in d['walls'])),'cols',len(d['cols']),'hiss',len(d['hiss']))
    pickle.dump(D,open('geo.pkl','wb'))

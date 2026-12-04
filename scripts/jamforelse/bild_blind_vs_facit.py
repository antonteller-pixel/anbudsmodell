import sys,pickle,numpy as np,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.collections import PolyCollection
S='/tmp/claude-0/-home-user/75284884-dc86-513c-b804-9efaee98ccbf/scratchpad'
OUT='/mnt/project-files/bergkristallen2-blind/jamforelse/'
DY=59.5
MINE=sys.argv[1] if len(sys.argv)>1 else 'mine'   # pkl-namn i scratch
SUF=sys.argv[2] if len(sys.argv)>2 else ''        # filsuffix, t.ex. _v3
VER=sys.argv[3] if len(sys.argv)>3 else 'Blind'
C={'vagg':'#cbb89a','ytter':'#a8a29a','bjl':'#8fb3d1','balk':'#d62728','pelare':'#2ca02c','balkong':'#9467bd'}
def cat_f(t,name,pos):
    n=name.upper()
    if n in('PLATTBÄRLAG','HDF','PÅGJUTNING'): return 'bjl' if n!='PÅGJUTNING' else None
    if n=='BALKONG': return 'balkong'
    if n in('RB','FB','D'): return 'balk'
    if n in('RP','PELARE'): return 'pelare'
    if n=='V': return 'ytter' if pos=='VI' or pos=='' else 'vagg'
    if n=='KONTREFOR': return 'vagg'
    return None
def cat_m(t,name,pos):
    if t=='IfcOpeningElement': return None
    if t=='IfcPlate': return 'bjl' if 'Plattbärlag' in name and ' ' in name and name[:2]=='PB' else None
    if t=='IfcSlab':
        if 'Balkong' in name or 'Loggia' in name: return 'balkong'
        if 'Pågjutning' in name and any(n[:2]=='PB' for n in PBNAMES): return None
        return 'bjl'
    if t=='IfcBeam': return 'balk'
    if t=='IfcColumn': return 'pelare'
    if t=='IfcWall': return 'ytter' if 'sandwich' in name.lower() or 'Källar' in name else 'vagg'
def load(n,catf,dy):
    r=pickle.load(open(f'{S}/{n}.pkl','rb')); out=[]
    for t,name,pos,v,fa in r:
        c=catf(t,name,pos)
        if c: 
            v=v.copy(); v[:,1]+=dy; out.append((c,v,fa))
    return out
PBNAMES=[n for t,n,*_ in pickle.load(open(f'{S}/{MINE}.pkl','rb')) if t=='IfcPlate']
F=load('facit',cat_f,0); M=load(MINE,cat_m,DY)
# --- 3D
fig=plt.figure(figsize=(20,9))
for k,(data,title) in enumerate([(M,f'{VER} anbudsmodell (endast A-ritningar)'),(F,'Konstruktörens Tekla-modell (facit)')]):
    ax=fig.add_subplot(1,2,k+1,projection='3d')
    for c,v,fa in data:
        al={'bjl':0.25,'ytter':0.85,'vagg':0.95}.get(c,1.0)
        ax.add_collection3d(Poly3DCollection(v[fa],facecolor=C[c],edgecolor='none',alpha=al))
    ax.set_xlim(5,70); ax.set_ylim(2,52); ax.set_zlim(17,47); ax.set_box_aspect((65,50,30)); ax.view_init(28,-125); ax.axis('off')
    ax.set_title(title,fontsize=16)
from matplotlib.patches import Patch
fig.legend(handles=[Patch(color=C[k],label=l) for k,l in [('ytter','Yttervägg (hel/halvsandwich)'),('vagg','Gråvägg'),('bjl','Bjälklag'),('balk','Balk'),('pelare','Pelare'),('balkong','Balkong')]],loc='lower center',ncol=6,fontsize=13)
plt.savefig(OUT+f'3d_blind{SUF}_vs_facit.png',dpi=80,bbox_inches='tight')
# --- plan 10 bärning
def plan(ax,data,title):
    groups={'w10':[], 'w11':[], 'balk':[], 'pelare':[]}
    for c,v,fa in data:
        zmin=v[:,2].min()
        if c in('vagg','ytter') and 21.2<zmin<24.6: groups['w10'].append((v,fa))
        elif c in('vagg','ytter') and 25.6<zmin<26.2: groups['w11'].append((v,fa))
        elif c=='balk' and 20<zmin<25.8: groups['balk'].append((v,fa))
        elif c=='pelare' and 20<zmin<24: groups['pelare'].append((v,fa))
    sty={'w11':('#9ecae1',None),'w10':('#555555',None),'balk':('#d62728',None),'pelare':('#2ca02c',None)}
    for g in ['w11','w10','balk','pelare']:
        polys=[v[f][:, :2] for v,fa in groups[g] for f in fa]
        ax.add_collection(PolyCollection(polys,facecolor=sty[g][0],edgecolor=sty[g][0],linewidth=0.8 if g in('balk','pelare') else 0.2))
    nb=len(groups['balk']); 
    ax.set_xlim(7,68); ax.set_ylim(4,50); ax.set_aspect('equal'); ax.axis('off'); ax.set_title(title,fontsize=15)
fig,ax=plt.subplots(1,2,figsize=(22,9))
plan(ax[0],M,f'{VER}: plan 10 med balkar/pelare under väggarna på plan 11')
plan(ax[1],F,'Facit: plan 10 (RB/FB/D-balkar, RP/stålpelare)')
fig.legend(handles=[Patch(color='#9ecae1',label='Väggar plan 11 (ska bäras)'),Patch(color='#555555',label='Väggar plan 10'),Patch(color='#d62728',label='Balkar'),Patch(color='#2ca02c',label='Pelare')],loc='lower center',ncol=4,fontsize=13)
plt.savefig(OUT+f'plan10_barning_blind{SUF}_vs_facit.png',dpi=80,bbox_inches='tight')
# --- typplan 13
def typ(ax,data,title):
    for c,v,fa in data:
        zmin=v[:,2].min()
        if c in('vagg','ytter','balkong') and 31.5<zmin<32.2 or (c=='bjl' and 31.4<v[:,2].max()<32.0):
            col={'bjl':'#dbe9f6'}.get(c,C[c])
            ax.add_collection(PolyCollection([v[f][:, :2] for f in fa],facecolor=col,edgecolor=('#4a78a8' if c=='bjl' else col),linewidth=0.3 if c=='bjl' else 0.2,zorder=1 if c=='bjl' else 2))
    ax.set_xlim(7,68); ax.set_ylim(4,50); ax.set_aspect('equal'); ax.axis('off'); ax.set_title(title,fontsize=15)
fig,ax=plt.subplots(1,2,figsize=(22,9))
typ(ax[0],M,f'{VER}: plan 13 (väggar, plattbärlag, balkonger)')
typ(ax[1],F,'Facit: plan 13')
plt.savefig(OUT+f'plan13_blind{SUF}_vs_facit.png',dpi=80,bbox_inches='tight')

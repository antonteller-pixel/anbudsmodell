import pickle,sys,numpy as np,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from shapely.geometry import MultiPoint
from matplotlib.patches import Polygon as P
mine=sys.argv[1]; out=sys.argv[2]
def load(fn,dy,ismine):
    R=[]
    for t,n,pos,v,fa in pickle.load(open(fn,'rb')):
        v=v.copy(); v[:,1]+=dy
        if ismine:
            if t=='IfcPlate': c='pb' if 'passbit' not in n else 'pass'
            elif t=='IfcSlab' and n.startswith('HD'): c='hdf'
            elif t=='IfcSlab' and n.startswith('RD'): c='rd'
            elif t=='IfcWall': c='w'
            else: continue
        else:
            u=n.upper()
            if u=='PLATTBÄRLAG': c='pb'
            elif u=='HDF': c='hdf'
            elif u=='V': c='w'
            else: continue
        R.append((c,v))
    return R
M=load(mine,59.5,True); F=load('facit.pkl',0,False)
def draw(ax,R,zs,zw,title):
    n=0
    for c,v in R:
        zmin=v[:,2].min()
        if c=='w' and zw[0]<zmin<zw[1]:
            ax.add_patch(P(np.array(MultiPoint(v[:,:2]).minimum_rotated_rectangle.exterior.coords),fc='#555',ec='none'))
        elif c!='w' and zs[0]<v[:,2].max()<zs[1]:
            h=MultiPoint(v[:,:2]).convex_hull
            if h.area<0.05: continue
            n+=1
            ax.add_patch(P(np.array(h.exterior.coords),fc={'pb':'#cfe1f3','pass':'#f6d7a7','hdf':'#c7e9c0','rd':'#c9a0dc'}[c],ec='#2a5d8f',lw=0.5))
    ax.set_xlim(7,68);ax.set_ylim(4,50);ax.set_aspect('equal');ax.axis('off');ax.set_title(f'{title} ({n} st)',fontsize=14)
for name,zs,zw in [('plan11',(25.2,25.95),(25.6,26.2)),('plan13',(31.4,32.0),(31.5,32.2))]:
    fig,ax=plt.subplots(1,2,figsize=(22,9))
    draw(ax[0],M,zs,zw,f'Modell {name}'); draw(ax[1],F,zs,zw,f'Facit {name}')
    plt.savefig(f'{out}_{name}.png',dpi=70,bbox_inches='tight')

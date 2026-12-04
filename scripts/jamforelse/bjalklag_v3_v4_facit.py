import pickle,numpy as np,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from shapely.geometry import MultiPoint
from matplotlib.patches import Polygon as P, Patch
exec(open('slabcmp.py').read().split("M=load(")[0].split("mine=sys.argv")[0])
src=open('slabcmp.py').read(); exec(src[src.index('def load'):src.index('M=load(')]); exec(src[src.index('def draw'):src.index('for name,zs')])
V3=load('mine_v3.pkl',59.5,True); V4=load('mine_v4.pkl',59.5,True); F=load('facit.pkl',0,False)
OUT='/mnt/project-files/bergkristallen2-blind/jamforelse/'
for name,lab,zs,zw in [('plan11','Plan 11 (podiebjälklag)',(25.2,25.95),(25.6,26.2)),('plan13','Plan 13 (typplan)',(31.4,32.0),(31.5,32.2))]:
    fig,ax=plt.subplots(1,3,figsize=(30,9))
    draw(ax[0],V3,zs,zw,f'v3 {lab}'); draw(ax[1],V4,zs,zw,f'v4 {lab}'); draw(ax[2],F,zs,zw,f'Facit {lab}')
    fig.legend(handles=[Patch(fc='#cfe1f3',ec='#2a5d8f',label='Plattbärlag 2,4 m'),Patch(fc='#f6d7a7',ec='#2a5d8f',label='Plattbärlag passbit (modell)'),Patch(fc='#c7e9c0',ec='#2a5d8f',label='HDF 1,2 m'),Patch(fc='#c9a0dc',ec='#2a5d8f',label='RD trapphus (v4)'),Patch(fc='#555',label='Väggar på planet')],loc='lower center',ncol=4,fontsize=14)
    plt.savefig(f'{OUT}bjalklag_{name}_v3_v4_facit.png',dpi=70,bbox_inches='tight')

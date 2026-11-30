"""Fasadvy (elevation) av ytterväggselement med öppningar längs en fasadlinje, för att granska skarvar.
    python3 scripts/jamforelse/fasadvy.py config_a.json config_b.json x0 y0 x1 y1 ut.png
"""
import sys, os, math, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from shapely.geometry import LineString, Point
from anbud.model_v4 import ModelV4

cfgs = sys.argv[1:3]
x0, y0, x1, y1 = map(float, sys.argv[3:7])
out = sys.argv[7]
ref = LineString([(x0, y0), (x1, y1)])
fig, axs = plt.subplots(len(cfgs), 1, figsize=(18, 6 * len(cfgs)))
for ax, cfg in zip(axs, cfgs):
    m = ModelV4(cfg)
    for s in m.storeys():
        m.build_walls(*s)
    n = 0
    for e in m.elements:
        if e.kategori != 'Yttervägg':
            continue
        segs = [(e.geom, e.openings)] + list(zip(getattr(e, 'extra_segs', []), (getattr(e, 'extra_openings', None) or []) + [[]] * 9))
        on = [(g, o) for g, o in segs if g.distance(ref) < 0.6 and abs(g.length - g.intersection(ref.buffer(0.6)).length) < 0.3]
        if not on:
            continue
        n += 1
        for g, ops in on:
            a = ref.project(Point(g.coords[0])); b = ref.project(Point(g.coords[-1]))
            lo = min(a, b)
            sgn = 1 if b >= a else -1
            ax.add_patch(Rectangle((lo, e.z), abs(b - a), e.hojd, fc='#e8e0d5', ec='black', lw=1.2))
            for off, w, sill, oh in ops:
                ox = a + sgn * off if sgn > 0 else a - off - w
                ax.add_patch(Rectangle((ox, e.z + sill), w, oh, fc='#9ecae1', ec='#1f77b4', lw=0.6))
        c = ref.project(e.geom.interpolate(0.5, normalized=True))
        ax.text(c, e.z + e.hojd - 0.35, f'{e.id}\n{e.langd:.1f} m', ha='center', fontsize=6)
    ax.set_xlim(-0.5, ref.length + 0.5); ax.set_ylim(21, 47); ax.set_aspect('equal')
    ax.set_title(f"{m.cfg.get('modell')}: {n} element längs fasaden (skarvar = svarta lodlinjer)", fontsize=13)
plt.savefig(out, dpi=90, bbox_inches='tight')

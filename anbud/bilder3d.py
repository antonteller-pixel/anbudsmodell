"""PNG-bilder ur modellen: stomplaner, bjälklagsplaner, sektioner (samma som stomritningar) och en 3D-vy."""
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from . import ritningar
from .model import as_polys


class _Png:
    def __init__(self, path):
        self.path = path

    def savefig(self, fig):
        fig.savefig(self.path, dpi=130)


def _fn(s):
    return s.replace(' ', '_').replace('(', '').replace(')', '').replace('å', 'a').replace('ä', 'a').replace('ö', 'o').replace('Ä', 'A')


def write_pngs(model, outdir, sektioner):
    os.makedirs(outdir, exist_ok=True)
    ritningar.STAMPEL = model.cfg.get('stampel', 'Anbudsmodell')
    ritningar.VERSION = model.cfg.get('modell', '')
    paths = []
    for plan, t in model.cfg.get('stomplaner', []):
        p = os.path.join(outdir, 'stomplan_' + _fn(plan) + '.png')
        ritningar.stomplan(model, plan, _Png(p), '-', t)
        paths.append(p)
    for plan in model.cfg.get('bjalklagsplaner', []):
        p = os.path.join(outdir, 'bjalklag_' + _fn(plan) + '.png')
        ritningar.bjalklagsplan(model, plan, _Png(p), '-')
        paths.append(p)
    for namn, cut in sektioner:
        p = os.path.join(outdir, 'sektion_' + _fn(namn) + '.png')
        ritningar.sektion(model, cut, namn, _Png(p), '-')
        paths.append(p)
    p = os.path.join(outdir, '3d_stomme.png')
    view3d(model, p)
    paths.append(p)
    return paths


def _prism(poly, z0, z1):
    faces = []
    for g in as_polys(poly):
        pts = list(g.exterior.coords)[:-1]
        faces.append([(x, y, z0) for x, y in pts])
        faces.append([(x, y, z1) for x, y in pts])
        for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1]):
            faces.append([(xa, ya, z0), (xb, yb, z0), (xb, yb, z1), (xa, ya, z1)])
    return faces


def view3d(model, path):
    col = {'Yttervägg': '#a08c78', 'Innervägg': '#c8c8c8', 'Plattbärlag': '#9fc5e8', 'HDF': '#b6d7a8', 'RD': '#c9a0dc',
           'Balk': '#d62728', 'Pelare': '#2ca02c', 'Balkong': '#9467bd', 'Bjälklag': '#dddddd'}
    fig = plt.figure(figsize=(16, 10))
    ax = fig.add_subplot(111, projection='3d')
    xs, ys, zs = [], [], []
    for e in model.elements:
        if e.geom is None or e.kategori not in col:
            continue
        if e.kategori in ('Yttervägg', 'Innervägg', 'Balk'):
            g = e.geom.buffer(e.bredd / 2, cap_style=2)
        elif e.kategori == 'Pelare':
            g = e.geom.buffer(max(e.bredd, 0.3) / 2, cap_style=3)
        else:
            g = e.geom
        h = e.hojd if e.hojd else 0.27
        f = _prism(g, e.z, e.z + h)
        ax.add_collection3d(Poly3DCollection(f, facecolor=col[e.kategori], edgecolor='#555555', linewidths=0.05,
                                             alpha=0.95 if e.kategori != 'Innervägg' else 0.6), autolim=False)
        b = g.bounds
        xs += [b[0], b[2]]; ys += [b[1], b[3]]; zs += [e.z, e.z + h]
    if xs:
        ax.set_xlim(min(xs), max(xs)); ax.set_ylim(min(ys), max(ys)); ax.set_zlim(min(zs), max(zs))
        ax.set_box_aspect((max(xs) - min(xs), max(ys) - min(ys), (max(zs) - min(zs))))
    ax.view_init(elev=28, azim=-60)
    ax.set_axis_off()
    ax.set_title(f"{model.cfg['projekt']} – stomme 3D", loc='left')
    fig.savefig(path, dpi=130, bbox_inches='tight')
    plt.close(fig)

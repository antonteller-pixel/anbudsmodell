"""Läs arkitektens IFC (Revit-export) till stomdata för anbudsmodellen.

Ger per element: klass, typnamn, våning, z-intervall, 2D-fotavtryck och för väggar
mittlinje, tjocklek och öppningar (offset längs väggen, bredd, bröstning, höjd).
Arkitektens Pset LoadBearing är ofta inte ifyllt; bärning tolkas därför ur typnamnen
(t.ex. "IVB" = innervägg bärande, "YV" = yttervägg), se config['ifc_typer'].
"""
import math, re, pickle, os, multiprocessing
import numpy as np
from shapely.geometry import Polygon, LineString, Point, MultiPoint
from shapely.ops import unary_union

TYPES = ['IfcWall', 'IfcSlab', 'IfcColumn', 'IfcBeam', 'IfcOpeningElement', 'IfcWindow', 'IfcDoor', 'IfcRoof',
         'IfcStair', 'IfcStairFlight', 'IfcRailing', 'IfcCurtainWall', 'IfcTransportElement', 'IfcCovering']


def read(path, cache=None):
    if cache and os.path.exists(cache) and os.path.getmtime(cache) > os.path.getmtime(path):
        return pickle.load(open(cache, 'rb'))
    import ifcopenshell, ifcopenshell.geom, ifcopenshell.util.element as ue
    f = ifcopenshell.open(path)
    s = ifcopenshell.geom.settings()
    s.set(s.USE_WORLD_COORDS, True)
    els = [e for t in TYPES for e in f.by_type(t)]
    it = ifcopenshell.geom.iterator(s, f, multiprocessing.cpu_count(), include=els)
    geo = {}
    if it.initialize():
        while True:
            sh = it.get()
            v = np.array(sh.geometry.verts).reshape(-1, 3)
            fc = np.array(sh.geometry.faces).reshape(-1, 3)
            geo[sh.id] = (v, fc)
            if not it.next():
                break
    out = []
    for e in els:
        if e.id() not in geo:
            continue
        t = ue.get_type(e)
        c = ue.get_container(e)
        host = None
        if e.is_a('IfcOpeningElement') and e.VoidsElements:
            host = e.VoidsElements[0].RelatingBuildingElement.id()
        fill = None
        if e.is_a() in ('IfcWindow', 'IfcDoor') and e.FillsVoids:
            fill = e.FillsVoids[0].RelatingOpeningElement.id()
        v, fc = geo[e.id()]
        out.append(dict(id=e.id(), guid=e.GlobalId, cls=e.is_a(), name=e.Name or '', type=(t.Name if t else (e.Name or '')),
                        storey=c.Name if c else None, host=host, fill=fill, v=v, f=fc))
    data = dict(path=path, elements=out, schema=f.schema,
                storeys=[(s.Name, float(s.Elevation or 0)) for s in f.by_type('IfcBuildingStorey')])
    if cache:
        pickle.dump(data, open(cache, 'wb'))
    return data


def footprint(v, fc=None, tol=0.002):
    """2D-fotavtryck: union av projicerade trianglar (exakt även för L-former/hål)."""
    if fc is None or len(fc) == 0:
        return MultiPoint([tuple(p) for p in v[:, :2]]).convex_hull
    tris = []
    for a, b, c in fc:
        p = Polygon([v[a][:2], v[b][:2], v[c][:2]])
        if p.area > 1e-6:
            tris.append(p.buffer(tol, join_style=2))
    if not tris:
        return MultiPoint([tuple(p) for p in v[:, :2]]).convex_hull
    return unary_union(tris).buffer(-tol, join_style=2)


def top_face(v, fc, ztol=0.01):
    """Bjälklagets överyta som polygon (trianglar med normal uppåt på högsta nivån)."""
    zmax = v[:, 2].max()
    tris = []
    for a, b, c in fc:
        P = v[[a, b, c]]
        n = np.cross(P[1] - P[0], P[2] - P[0])
        if np.linalg.norm(n) < 1e-9:
            continue
        n = n / np.linalg.norm(n)
        if abs(n[2]) > 0.95 and P[:, 2].min() > zmax - 0.08:
            tris.append(Polygon(P[:, :2]).buffer(0.002, join_style=2))
    if not tris:
        return footprint(v, fc)
    return unary_union(tris).buffer(-0.002, join_style=2)


def thickness_from_type(name, default=0.2):
    m = re.search(r'(\d{2,4})\s*mm', name or '')
    return int(m.group(1)) / 1000 if m else default


def wall_axis(v, t):
    """Mittlinje och längd för en rak vägg ur dess hörnpunkter."""
    mp = MultiPoint([tuple(p) for p in v[:, :2]]).convex_hull
    r = mp.minimum_rotated_rectangle
    c = list(r.exterior.coords)
    a, b = math.dist(c[0], c[1]), math.dist(c[1], c[2])
    if a >= b:
        p, q, n = c[0], c[1], ((c[2][0] - c[1][0]) / 2, (c[2][1] - c[1][1]) / 2)
    else:
        p, q, n = c[1], c[2], ((c[3][0] - c[2][0]) / 2, (c[3][1] - c[2][1]) / 2)
    line = LineString([(p[0] + n[0], p[1] + n[1]), (q[0] + n[0], q[1] + n[1])])
    return line, min(a, b)


def openings_on(line, wall_z0, ops):
    """Öppningar (verts-arrays) projicerade på väggens mittlinje -> (offset, bredd, bröstning, höjd)."""
    (x1, y1), (x2, y2) = line.coords[0], line.coords[-1]
    L = math.hypot(x2 - x1, y2 - y1)
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    out = []
    for v in ops:
        s = (v[:, 0] - x1) * ux + (v[:, 1] - y1) * uy
        a, b = max(0.0, s.min()), min(L, s.max())
        if b - a < 0.2:
            continue
        z0, z1 = v[:, 2].min(), v[:, 2].max()
        out.append((round(a, 3), round(b - a, 3), round(max(0.0, z0 - wall_z0), 3), round(z1 - z0, 3)))
    return sorted(out)

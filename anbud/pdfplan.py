"""Läs vektorgeometri ur arkitektens PDF-planer (AutoCAD-export med lager).

Koordinater returneras i meter (skala 1:100 antas om inget annat anges),
i ritningens visade orientering (sidrotation hanterad), y uppåt.
"""
import re, math, collections
import fitz
from shapely.geometry import LineString, Polygon, Point
from shapely.ops import unary_union, polygonize

PT_MM = 25.4 / 72


class Sheet:
    def __init__(self, path, scale=100):
        self.path = path
        self.doc = fitz.open(path)
        self.page = self.doc[0]
        self.k = PT_MM * scale / 1000.0  # meter per pt
        self.m = self.page.rotation_matrix
        self._dr = None

    def T(self, pt):
        q = pt * self.m
        return (q.x * self.k, -q.y * self.k)

    @property
    def drawings(self):
        if self._dr is None:
            self._dr = self.page.get_drawings()
        return self._dr

    @staticmethod
    def layer(x):
        return (x.get('layer') or '').split('|')[-1]

    def segments(self, layer_re, types=('s', 'fs', 'f')):
        """Alla linjesegment (som LineString) på lager som matchar regex."""
        rx = re.compile(layer_re)
        out = []
        for x in self.drawings:
            if x['type'] not in types or not rx.match(self.layer(x)):
                continue
            for it in x['items']:
                if it[0] == 'l':
                    a, b = self.T(it[1]), self.T(it[2])
                    if a != b:
                        out.append(LineString([a, b]))
                elif it[0] == 'c':
                    a, b = self.T(it[1]), self.T(it[4])
                    if a != b:
                        out.append(LineString([a, b]))
                elif it[0] in ('re', 'qu'):
                    q = it[1].quad if it[0] == 're' else it[1]
                    pts = [self.T(p) for p in (q.ul, q.ur, q.lr, q.ll)]
                    for i in range(4):
                        if pts[i] != pts[(i + 1) % 4]:
                            out.append(LineString([pts[i], pts[(i + 1) % 4]]))
        return out

    def fills(self, layer_re, color=(0.0, 0.0, 0.0)):
        rx = re.compile(layer_re)
        out = []
        for x in self.drawings:
            if x['type'] not in ('f', 'fs') or not rx.match(self.layer(x)):
                continue
            if color is not None and x.get('fill') != color:
                continue
            subs, cur = [], []
            for it in x['items']:
                if it[0] in ('re', 'qu'):
                    q = it[1].quad if it[0] == 're' else it[1]
                    subs.append([self.T(p) for p in (q.ul, q.ur, q.lr, q.ll)])
                elif it[0] == 'l':
                    if not cur:
                        cur.append(self.T(it[1]))
                    cur.append(self.T(it[2]))
                elif it[0] == 'c':
                    if not cur:
                        cur.append(self.T(it[1]))
                    cur.append(self.T(it[4]))
            if cur:
                subs.append(cur)
            for s in subs:
                if len(s) >= 3:
                    pg = Polygon(s).buffer(0)
                    if pg.area > 1e-6:
                        out.append(pg)
        return out

    def texts(self):
        """(text, x, y) för varje textrad, i meter."""
        out = []
        for b in self.page.get_text('dict')['blocks']:
            for l in b.get('lines', []):
                t = ''.join(s['text'] for s in l['spans']).strip()
                if t:
                    r = fitz.Rect(l['bbox'])
                    out.append((t,) + self.T(fitz.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)))
        return out


def wall_polygons(segs, snap=0.003):
    """Polygonisera dubbellinjer (väggkonturer) till ytor."""
    merged = unary_union([s for s in segs])
    polys = list(polygonize(merged))
    return polys


def thickness_length(pg):
    """Tjocklek och längd för en avlång polygon (approx. via min-rektangel)."""
    r = pg.minimum_rotated_rectangle
    c = list(r.exterior.coords)
    a, b = math.dist(c[0], c[1]), math.dist(c[1], c[2])
    t = min(a, b)
    # för sammansatta polygoner: längd = area / tjocklek
    return t, max(a, b)


def _dir(seg):
    (x1, y1), (x2, y2) = seg.coords
    L = math.hypot(x2 - x1, y2 - y1)
    return (x2 - x1) / L, (y2 - y1) / L


def paired_walls(segs, tmin, tmax, min_len=0.15, ang_tol=0.01):
    """Hitta väggar som par av parallella linjer på avstånd tmin..tmax.

    Returnerar lista av (mittlinje: LineString, tjocklek_m, rektangel: Polygon).
    """
    segs = [s for s in segs if s.length >= min_len]
    info = []
    for s in segs:
        ux, uy = _dir(s)
        if ux < -1e-9 or (abs(ux) < 1e-9 and uy < 0):
            ux, uy = -ux, -uy
        info.append((s, ux, uy))
    from shapely.strtree import STRtree
    tree = STRtree(segs)
    out = []
    for i, (a, ux, uy) in enumerate(info):
        nx, ny = -uy, ux
        (x1, y1), (x2, y2) = a.coords
        best = {}
        for j in tree.query(a.buffer(tmax + 0.01)):
            if j <= i:
                continue
            b, vx, vy = info[j]
            if abs(ux * vy - uy * vx) > ang_tol:
                continue
            (p1, q1), (p2, q2) = b.coords
            d = (p1 - x1) * nx + (q1 - y1) * ny
            if not (tmin <= abs(d) <= tmax):
                continue
            # överlapp längs riktningen
            ta = sorted([0, (x2 - x1) * ux + (y2 - y1) * uy])
            tb = sorted([(p1 - x1) * ux + (q1 - y1) * uy, (p2 - x1) * ux + (q2 - y1) * uy])
            lo, hi = max(ta[0], tb[0]), min(ta[1], tb[1])
            if hi - lo < min_len:
                continue
            side = 1 if d > 0 else -1
            if side not in best or abs(d) < abs(best[side][0]):
                best[side] = (d, lo, hi)
        for side, (d, lo, hi) in best.items():
            cx, cy = x1 + nx * d / 2, y1 + ny * d / 2
            cl = LineString([(cx + ux * lo, cy + uy * lo), (cx + ux * hi, cy + uy * hi)])
            out.append((cl, abs(d), cl.buffer(abs(d) / 2, cap_style=2)))
    return out


def merge_centerlines(walls, off_tol=0.03, gap=0.05):
    """Slå ihop kolinjära mittlinjer till sammanhängande väggsträckor."""
    groups = []
    for cl, t, _ in walls:
        ux, uy = _dir(cl)
        if ux < -1e-9 or (abs(ux) < 1e-9 and uy < 0):
            ux, uy = -ux, -uy
        ang = math.atan2(uy, ux)
        (x1, y1), (x2, y2) = cl.coords
        off = -uy * x1 + ux * y1
        a, b = sorted([ux * x1 + uy * y1, ux * x2 + uy * y2])
        groups.append([ang, off, a, b, t, ux, uy])
    groups.sort(key=lambda g: (round(g[0], 2), g[1], g[2]))
    merged = []
    for g in groups:
        for m in merged:
            if abs(m[0] - g[0]) < 0.01 and abs(m[1] - g[1]) < off_tol and g[2] <= m[3] + gap and g[3] >= m[2] - gap:
                m[2], m[3] = min(m[2], g[2]), max(m[3], g[3])
                m[4] = max(m[4], g[4])
                break
        else:
            merged.append(list(g))
    out = []
    for ang, off, a, b, t, ux, uy in merged:
        nx, ny = -uy, ux
        p = (ux * a + nx * off, uy * a + ny * off)
        q = (ux * b + nx * off, uy * b + ny * off)
        out.append((LineString([p, q]), t))
    return out


def closed_faces(segs, snap=0.002):
    """Polygonisera linjer (med liten snäppning) till slutna ytor."""
    merged = unary_union([LineString([(round(x / snap) * snap, round(y / snap) * snap) for x, y in s.coords]) for s in segs])
    return list(polygonize(merged))


def rect_dims(pg):
    r = pg.minimum_rotated_rectangle
    c = list(r.exterior.coords)
    a, b = math.dist(c[0], c[1]), math.dist(c[1], c[2])
    return min(a, b), max(a, b)


def balconies(sheet, outline_polys, layer=r'A-27C'):
    """Balkonger = slutna rektanglar på ytterväggslagret utanför fasadlinjen."""
    out = []
    for f in closed_faces(sheet.segments(layer, ('s',))):
        w, l = rect_dims(f)
        if 0.9 <= w <= 3.0 and 1.5 <= l <= 8.0 and abs(f.area - w * l) < 0.15 * w * l:
            inside = max((f.intersection(o).area for o in outline_polys), default=0)
            if inside < 0.3 * f.area:
                out.append(f)
    return out


def building_outlines(sheet, min_area=60.0, close=0.6, ext_layers=r'A-(27C|42D|43C)', fill_layers=r'A-------H--'):
    """Ytterkontur per byggnadskropp (yttre fasadliv), i meter."""
    segs = sheet.segments(ext_layers, ('s',))
    # ta bort balkongrektanglar innan stängning
    faces = closed_faces(sheet.segments(r'A-27C', ('s',)))
    balk = [f for f in faces if 0.9 <= rect_dims(f)[0] <= 3.0 and 1.5 <= rect_dims(f)[1] <= 8.0]
    if balk:
        bu = unary_union([b.buffer(-0.02) for b in balk])
        segs = [s for s in segs if not bu.contains(s)]
    g = unary_union([s.buffer(close / 2) for s in segs] + [f.buffer(close / 2) for f in sheet.fills(fill_layers)])
    polys = list(g.geoms) if g.geom_type == 'MultiPolygon' else [g]
    out = []
    for p in polys:
        q = Polygon(p.exterior).buffer(-close / 2, join_style=2)
        if q.area >= min_area:
            out.append(q.simplify(0.02))
    return out


def split_protrusions(outline, depth=2.6, min_area=2.0):
    """Dela kontur i kärna (byggnadskropp) och utskjutande delar (balkonger)."""
    core = outline.buffer(-depth, join_style=2).buffer(depth, join_style=2)
    core = core.intersection(outline)
    rest = outline.difference(core.buffer(0.01, join_style=2))
    parts = list(rest.geoms) if hasattr(rest, 'geoms') else [rest]
    prot = [p for p in parts if p.area >= min_area and rect_dims(p)[0] >= 0.8]
    if prot:
        core = outline.difference(unary_union(prot).buffer(0.01, join_style=2))
        if hasattr(core, 'geoms'):
            core = max(core.geoms, key=lambda g: g.area)
    return core, prot


def fill_edges(sheet, layer_re=r'A-------H--', min_len=0.1):
    """Kantlinjer från sammanslagna svarta fyllningar (väggar ritade som fyllda ytor)."""
    U = unary_union([f.buffer(0.004, join_style=2) for f in sheet.fills(layer_re)]).buffer(-0.004, join_style=2)
    U = U.simplify(0.01)
    polys = list(U.geoms) if hasattr(U, 'geoms') else [U]
    out = []
    for p in polys:
        for ring in [p.exterior] + list(p.interiors):
            c = list(ring.coords)
            for a, b in zip(c, c[1:]):
                if math.dist(a, b) >= min_len:
                    out.append(LineString([a, b]))
    return out


def interior_bearing_walls(sheet, outlines, tmin=0.14, tmax=0.36, ext_margin=0.35):
    """Bärande innerväggar (betong) som mittlinjer med tjocklek.

    Källor: lager A-27B (bärande vägg) samt kanter av svarta fyllningar.
    Väggar som ligger i fasadlinjen räknas inte (de hör till ytterväggen).
    """
    walls = paired_walls(sheet.segments(r'A-27B', ('s',)), tmin, tmax)
    walls += paired_walls(fill_edges(sheet), tmin, tmax, min_len=0.4, ang_tol=0.04)
    ring = unary_union([o.exterior for o in outlines]).buffer(0.6) if outlines else None
    inside = unary_union(outlines).buffer(-ext_margin) if outlines else None
    keep = []
    for cl, t, r in walls:
        if ring is not None and cl.within(ring):
            continue
        if inside is not None and not cl.intersects(inside):
            continue
        keep.append((cl, t, r))
    return keep


def columns(sheet, layer=r'A-27D', smin=0.15, smax=0.8):
    """Pelare: små slutna rektanglar/kvadrater på pelarlagret."""
    out = []
    for f in closed_faces(sheet.segments(layer, ('s', 'fs', 'f'))):
        w, l = rect_dims(f)
        if smin <= w <= smax and l <= smax * 1.6:
            out.append(f)
    # ta bort dubbletter (inre/yttre kontur)
    res = []
    for f in sorted(out, key=lambda g: -g.area):
        if not any(f.centroid.distance(g.centroid) < 0.2 for g in res):
            res.append(f)
    return res

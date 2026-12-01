"""Läs vektorgeometri ur Revit-exporterade PDF-planer (utan lager).

Revit ritar snittade väggar med tjock linje (här 0,99 pt svart). Andra linjer
(möbler, fönster, mått) är tunna eller grå. Vi använder därför linjebredd och
färg i stället för AutoCAD-lager.

Koordinater i meter (skala 1:100), y uppåt.
"""
import math, collections
import pymupdf as fitz
from shapely.geometry import LineString, Polygon, Point, box
from shapely.ops import unary_union, polygonize

PT_MM = 25.4 / 72
BLACK = (0.0, 0.0, 0.0)


class RevitSheet:
    def __init__(self, path, page, scale=100, origo=(0.0, 0.0)):
        self.doc = fitz.open(path)
        self.page = self.doc[page]
        self.k = PT_MM * scale / 1000.0
        self.ox, self.oy = origo
        self._dr = None

    def T(self, p):
        return (p.x * self.k - self.ox, -p.y * self.k - self.oy)

    @property
    def drawings(self):
        if self._dr is None:
            self._dr = self.page.get_drawings()
        return self._dr

    def segments(self, widths=(0.99,), color=BLACK, wtol=0.02, clip=None):
        out = []
        for x in self.drawings:
            if x['type'] != 's':
                continue
            w = x.get('width') or 0
            if not any(abs(w - ww) < wtol for ww in widths):
                continue
            if color is not None and tuple(round(c, 2) for c in (x.get('color') or ())) != color:
                continue
            for it in x['items']:
                pts = []
                if it[0] == 'l':
                    pts = [(it[1], it[2])]
                elif it[0] == 'c':
                    pts = [(it[1], it[4])]
                elif it[0] in ('re', 'qu'):
                    q = it[1].quad if it[0] == 're' else it[1]
                    c = [q.ul, q.ur, q.lr, q.ll]
                    pts = [(c[i], c[(i + 1) % 4]) for i in range(4)]
                for a, b in pts:
                    a, b = self.T(a), self.T(b)
                    if a != b:
                        s = LineString([a, b])
                        if clip is None or s.intersects(clip):
                            out.append(s)
        return out

    def texts(self):
        out = []
        for b in self.page.get_text('dict')['blocks']:
            for l in b.get('lines', []):
                for s in l['spans']:
                    t = s['text'].strip()
                    if t:
                        x0, y0, x1, y1 = s['bbox']
                        out.append((t, self.T(fitz.Point((x0 + x1) / 2, (y0 + y1) / 2)), s['size']))
        return out


def faces(segs, snap=0.002):
    g = unary_union([LineString([(round(x / snap) * snap, round(y / snap) * snap) for x, y in s.coords]) for s in segs])
    return list(polygonize(g))


def rect_dims(pg):
    r = pg.minimum_rotated_rectangle
    c = list(r.exterior.coords)
    a, b = math.dist(c[0], c[1]), math.dist(c[1], c[2])
    return min(a, b), max(a, b)


def thin_faces(segs, tmax=0.62, min_area=0.004):
    """Väggytor = slutna ytor ur tjocka linjer som är smala (2A/P < tmax)."""
    out = []
    for f in faces(segs):
        if f.area < min_area:
            continue
        t_eq = 2 * f.area / f.length
        if t_eq <= tmax / 2 + 0.02 or rect_dims(f)[0] <= tmax:
            out.append(f)
    return out

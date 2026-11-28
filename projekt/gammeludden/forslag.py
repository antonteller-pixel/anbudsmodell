"""Gammeludden – förslag massiva RDF + SW, samt analys av dagens bärning.

Indata: geo.pkl från extract.py (A-översiktsplaner 1:200, lager A-01SC/A-27B/A-27D/A-71/A-01SH).
"""
import sys, os, math, pickle, collections, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, os.environ.get('ANBUD_ROOT', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')))
from shapely.geometry import LineString, Polygon, Point, MultiLineString
from shapely.ops import unary_union, split, linemerge
from anbud.model import Element, as_polys, split_line
from anbud.model_v4 import chord_span, grid_angles, lay_strips, best_direction

# ------------------------------------------------------------------ antaganden
A = dict(
    vaningshojd=3.10,
    z={  # golvnivå per hus och plan (A-40-2 sektioner)
        'Hus 1': {'10': 2.70, '11': 5.80, '12': 8.90, '13': 12.00},
        'Hus 2': {'10': 2.70, '11': 5.80, '12': 8.90, '13': 12.00},
        'Hus 3': {'09': 1.20, '10': 3.70, '11': 6.80, '12': 9.90},
    },
    betongplan={'Hus 1': ['10', '11', '12'], 'Hus 2': ['10', '11', '12'], 'Hus 3': ['10', '11']},
    rdf_bredd=2.4,
    rdf_maxlangd=12.0,
    rdf_tjocklek=[(7.2, 0.25), (8.4, 0.30)],   # (max spann, tjocklek) massiva RDF
    rdf_maxspann=8.4,
    sw_maxlangd=7.2,
    sw_tjocklek=0.15,       # bärande innerskiva
    sw_total=0.40,          # innerskiva + isolering + ytterskiva/fasadskikt
    oppningsandel=0.20,     # fönster/dörr andel av SW brutto (antagande, ej uppmätt)
    oppningsandel_entre=0.30,
    vagg_bar=0.20,
    langsvagg_min=3.0,
    kv_balk=(0.50, 0.50),   # överföringsbalk b x h
    pelare=0.30,
)
PLAN_ORDER = ['09', '10', '11', '12', '13']

from extract import Sheet  # noqa
D = pickle.load(open('geo.pkl', 'rb'))


def lines_of(g):
    if g.is_empty:
        return []
    if g.geom_type == 'LineString':
        return [g]
    return [h for h in getattr(g, 'geoms', []) if h.geom_type == 'LineString']


def ang(l):
    (x1, y1), (x2, y2) = l.coords[0], l.coords[-1]
    return math.atan2(y2 - y1, x2 - x1) % math.pi


def adiff(a, b):
    d = abs(a - b) % math.pi
    return min(d, math.pi - d)


def outline(plan, hus):
    return D[plan]['outlines'].get(hus)


def walls_in(plan, hus):
    o = outline(plan, hus)
    if o is None:
        return []
    inner = o.buffer(-0.25)
    return [(cl, t) for cl, t in D[plan]['walls'] if cl.intersection(inner).length > 0.5 * cl.length]


def facade_edges(o, min_len=0.5):
    out = []
    for g in as_polys(o):
        c = list(g.exterior.coords)
        out += [LineString([a, b]) for a, b in zip(c, c[1:]) if math.dist(a, b) >= min_len]
    return out


def cores(plan, hus):
    o = outline(plan, hus)
    d = D[plan]
    g = [h for h in d['hiss'] if o is not None and h.intersects(o)]
    tr = [t for t in as_polys(d['trapp']) if o is not None and t.intersects(o) and t.area > 3]
    return g, tr


# ------------------------------------------------------------------ klassning av väggar
def classify(plan, hus):
    """-> list of (cl, t, klass) klass in core / langs / tvar / kort"""
    o = outline(plan, hus)
    hiss, tr = cores(plan, hus)
    corezone = unary_union([h.buffer(1.0) for h in hiss] + [t.minimum_rotated_rectangle.buffer(0.8) for t in tr])
    edges = [e for e in facade_edges(o.simplify(0.5)) if e.length >= 5.0]
    out = []
    for cl, t in walls_in(plan, hus):
        a = ang(cl)
        if not corezone.is_empty and cl.intersection(corezone).length > 0.6 * cl.length:
            out.append((cl, t, 'karna'))
            continue
        mid = cl.interpolate(0.5, normalized=True)
        near = [e for e in edges if e.distance(mid) < 9.0]
        ref = max(near, key=lambda e: e.length / (1 + e.distance(mid))) if near else None
        if ref is None:
            out.append((cl, t, 'kort'))
            continue
        if adiff(a, ang(ref)) < 0.2 and cl.length >= 1.0:
            out.append((cl, t, 'langs'))
        elif adiff(a, ang(ref)) > math.pi / 2 - 0.2:
            out.append((cl, t, 'tvar'))
        else:
            out.append((cl, t, 'kort' if cl.length < A['langsvagg_min'] else 'langs'))
    return out


# ------------------------------------------------------------------ modell
class Forslag:
    def __init__(self):
        self.elements = []
        self.n = collections.Counter()
        self.notes = []
        self.kept = {}       # (plan,hus) -> [LineString] bärande innerväggar i förslaget
        self.analys = []     # dagens bärning
        self.fields = []     # (plan, hus, field, span, ang, t)

    def nid(self, p):
        self.n[p] += 1
        return f'{p}{self.n[p]:03d}'

    def add(self, **kw):
        e = Element(**kw)
        self.elements.append(e)
        return e

    # ---------------- dagens bärning (A-27B = stomväggar enl. A/K)
    def analys_idag(self):
        for hus, plans in A['betongplan'].items():
            for i, p in enumerate(plans):
                w = walls_in(p, hus)
                L = sum(c.length for c, t in w)
                over = 0.0
                if i > 0:
                    below = plans[i - 1]
                    sup = unary_union([c.buffer(0.35) for c, t in walls_in(below, hus)] +
                                      [outline(below, hus).exterior.buffer(0.5)])
                    for c, t in w:
                        over += c.difference(sup).length
                cls = classify(p, hus)
                self.analys.append(dict(hus=hus, plan=p, barande_vaggar_m=round(L, 1),
                                        tvarvaggar_m=round(sum(c.length for c, t, k in cls if k == 'tvar'), 1),
                                        langsvaggar_m=round(sum(c.length for c, t, k in cls if k == 'langs'), 1),
                                        karnvaggar_m=round(sum(c.length for c, t, k in cls if k == 'karna'), 1),
                                        overforing_m=round(over, 1),
                                        fasad_m=round(outline(p, hus).exterior.length, 1)))

    # ---------------- väggar
    def build_walls(self):
        for hus, plans in A['betongplan'].items():
            for p in plans:
                z = A['z'][hus][p]
                h = A['vaningshojd']
                o = outline(p, hus)
                # SW fasad
                win = unary_union([s.buffer(0.3) for s in D[p]['ext_segs']])  # används ej, se fönster nedan
                for e in facade_edges(o.simplify(0.2), 0.3):
                    for s in split_line(e, A['sw_maxlangd']):
                        br = s.length * h
                        op = br * (A['oppningsandel_entre'] if p == '10' and hus != 'Hus 3' else A['oppningsandel'])
                        self.add(id=self.nid('SW'), kategori='Yttervägg', typ='SW sandwich, bärande innerskiva 150',
                                 plan=p, byggnad=hus, z=z, langd=s.length, bredd=A['sw_tjocklek'], hojd=h,
                                 area=br, area_netto=br - op, volym=(br - op) * A['sw_tjocklek'], geom=s)
                # innerväggar
                kept = []
                for cl, t, k in classify(p, hus):
                    bar = k in ('karna', 'langs')
                    typ = ('Bärande innervägg betong 200 (' + ('kärna' if k == 'karna' else 'korridor/längs') + ')') if bar \
                        else 'Ej bärande lgh-skiljande vägg (fd bärande betong)'
                    self.add(id=self.nid('IV' if bar else 'LV'), kategori='Innervägg' if bar else 'Innervägg ej bärande',
                             typ=typ, plan=p, byggnad=hus, z=z, langd=cl.length, bredd=A['vagg_bar'] if bar else 0.10,
                             hojd=h - 0.25, area=cl.length * (h - 0.25), area_netto=cl.length * (h - 0.25),
                             volym=cl.length * (h - 0.25) * (A['vagg_bar'] if bar else 0), anm=k, geom=cl)
                    if bar:
                        kept.append(cl)
                gaps = []
                self.kept[(p, hus)] = barlinjer(kept, o, [cl for cl, t, k in classify(p, hus) if k == 'karna'], gaps_out=gaps)
                for l in gaps:
                    zt = z + h
                    self.add(id=self.nid('B'), kategori='Balk', typ='Korridorbalk 500x500 där vägg saknas', plan=p,
                             byggnad=hus, z=zt - 0.25 - 0.5, langd=l.length, bredd=0.5, hojd=0.5, volym=l.length * 0.25,
                             anm='bärlinje genom öppen del (dagrum/kök)', geom=l)
                    nP = max(0, math.ceil(l.length / 7.2) - 1)
                    for k in range(1, nP + 1):
                        P = l.interpolate(k / (nP + 1), normalized=True)
                        self.add(id=self.nid('P'), kategori='Pelare', typ='Pelare 300x300', plan=p, byggnad=hus,
                                 z=z, bredd=0.3, hojd=h - 0.75, langd=0.3, volym=0.2, geom=P)

    def window_width(self, p, s):
        """Summa fönster/dörrbredd längs fasadsegment ur lager A-42D (projicerat)."""
        if not hasattr(self, '_win'):
            self._win = {}
        if p not in self._win:
            sys.path.insert(0, '.')
            from extract import Sheet, A as AP, SHEETS
            sh = Sheet(AP + SHEETS[p] + '.pdf', scale=200)
            self._win[p] = [x for x in sh.segments(r'A-42D', ('s',)) if x.length > 0.3]
        zone = s.buffer(0.45, cap_style=2)
        a = ang(s)
        ivs = []
        (x0, y0) = s.coords[0]
        ux, uy = math.cos(ang(s)), math.sin(ang(s))
        if (s.coords[-1][0] - x0) * ux + (s.coords[-1][1] - y0) * uy < 0:
            ux, uy = -ux, -uy
        for w in self._win[p]:
            if adiff(ang(w), a) > 0.1 or not w.intersects(zone):
                continue
            c = w.intersection(zone)
            for l in lines_of(c):
                t = sorted(((x - x0) * ux + (y - y0) * uy) for x, y in (l.coords[0], l.coords[-1]))
                ivs.append(t)
        ivs.sort()
        tot, cur = 0.0, None
        for a0, a1 in ivs:
            if a1 - a0 < 0.4:
                continue
            if cur and a0 <= cur[1]:
                cur[1] = max(cur[1], a1)
            else:
                if cur:
                    tot += cur[1] - cur[0]
                cur = [a0, a1]
        if cur:
            tot += cur[1] - cur[0]
        # fönster ritas med karmlinjer på båda sidor -> bredd av överlappande intervall är rimlig
        return min(tot, s.length * 0.7)

    # ---------------- överföring i förslaget
    def build_transfer(self):
        for hus, plans in A['betongplan'].items():
            for i, p in enumerate(plans[1:], 1):
                below = plans[i - 1]
                sup = unary_union([c.buffer(0.35) for c in self.kept[(below, hus)]] +
                                  [outline(below, hus).exterior.buffer(0.5)])
                ob = outline(below, hus)
                for cl in self.kept[(p, hus)]:
                    rest = cl.difference(sup)
                    for l in lines_of(rest):
                        if l.length < 1.0:
                            continue
                        if not l.intersects(ob.buffer(-0.3)):
                            continue   # står på mark/grund
                        zb = A['z'][hus][p] - 0.25
                        self.add(id=self.nid('B'), kategori='Balk', typ='Överföringsbalk 500x500 (betong/stål)', plan=below,
                                 byggnad=hus, z=zb - A['kv_balk'][1], langd=l.length, bredd=A['kv_balk'][0],
                                 hojd=A['kv_balk'][1], volym=l.length * 0.25, anm=f'bär bärande vägg plan {p}', geom=l)
                        for pt in (l.coords[0], l.coords[-1]):
                            P = Point(pt)
                            if P.distance(sup) < 0.4:
                                continue
                            self.add(id=self.nid('P'), kategori='Pelare', typ='Pelare 300x300', plan=below, byggnad=hus,
                                     z=A['z'][hus][below], bredd=A['pelare'], hojd=A['vaningshojd'] - 0.25 - A['kv_balk'][1],
                                     langd=A['pelare'], volym=0.09 * 2.35, geom=P)

    # ---------------- bjälklag
    def build_slabs(self):
        for hus, plans in A['betongplan'].items():
            for p in plans:
                o = outline(p, hus)
                zt = A['z'][hus][p] + A['vaningshojd']
                hiss, tr = cores(p, hus)
                holes = unary_union([h.buffer(0.05) for h in hiss] + [t.minimum_rotated_rectangle for t in tr])
                slab = o.difference(holes)
                grid = grid_angles(o, 4.0)
                sup_lines = [e for e in facade_edges(o)]
                for cl in self.kept[(p, hus)]:
                    # förläng korridorväggar så de når fasad/annan vägg, slut dörrhål
                    sup_lines += lines_of(extend(cl, 1.5).intersection(o.buffer(0.05)))
                sup_lines += [e for h in hiss for e in facade_edges(h)]
                sup = unary_union([l.buffer(0.1, cap_style=2) for l in sup_lines])
                fields = [f for f in as_polys(slab.difference(sup)) if f.area > 0.8]
                self._sup_lines = sup_lines
                self._fac_n = len(facade_edges(o))
                for f in fields:
                    self.layout(p, hus, f, zt, grid, 0)

    def layout(self, p, hus, f, zt, grid, depth):
        # spannriktning: vinkelrätt mot den bärlinje som har längst kontakt med fältet
        touch = []
        fb = f.exterior.buffer(0.25)
        for i, l in enumerate(self._sup_lines):
            c = l.intersection(fb).length
            if c > 1.0:
                touch.append((c * (1.5 if i < self._fac_n else 1.0), ang(l)))
        if touch:
            w = collections.Counter()
            for c, a0 in touch:
                key = min(w, key=lambda k: adiff(k, a0)) if w and min(adiff(k, a0) for k in w) < 0.08 else a0
                w[key] += c
            a = (w.most_common(1)[0][0] + math.pi / 2) % math.pi
            span = chord_span(f, a)
        else:
            a, span = best_direction(f, grid)
        strips = lay_strips(f, a, A['rdf_bredd'], min_area=0.3, Lmax=A['rdf_maxlangd'])
        if max((L for _, _, L in strips), default=0) > 8.6 and depth < 2 and f.area > 40 and A.get('mellanbalk', False):
            # mellanbalk mitt i fältet, vinkelrätt mot spannet
            longu = unary_union([q for q, w_, L_ in strips if L_ > 8.6]).buffer(0.05)
            c = longu.centroid
            ux, uy = math.cos(a), math.sin(a)
            L = 200
            beam = LineString([(c.x - uy * L, c.y + ux * L), (c.x + uy * L, c.y - ux * L)]).intersection(f).intersection(longu)
            bl = [l for l in lines_of(beam) if l.length > 0.5]
            if bl:
                for l in bl:
                    self.add(id=self.nid('B'), kategori='Balk', typ='Mellanbalk 500x500 i bjälklag (stora rum)', plan=p,
                             byggnad=hus, z=zt - 0.25 - 0.5, langd=l.length, bredd=0.5, hojd=0.5, volym=l.length * 0.25,
                             anm=f'spann {span:.1f} m > {A["rdf_maxspann"]} m', geom=l)
                    for pt in (l.coords[0], l.coords[-1]):
                        pass
                    # pelare under balken var ~7 m om balken inte når väggar i båda ändar
                    nP = max(0, math.ceil(l.length / 7.0) - 1)
                    for k in range(1, nP + 1):
                        P = l.interpolate(k / (nP + 1), normalized=True)
                        self.add(id=self.nid('P'), kategori='Pelare', typ='Pelare 300x300', plan=p, byggnad=hus,
                                 z=A['z'][hus][p], bredd=0.3, hojd=A['vaningshojd'] - 0.75, langd=0.3, volym=0.2, geom=P)
                parts = as_polys(f.difference(unary_union([l.buffer(0.1, cap_style=2) for l in bl])))
                for q in parts:
                    if q.area > 0.8:
                        self.layout(p, hus, q, zt, grid, depth + 1)
                return
        t = next((tt for s, tt in A['rdf_tjocklek'] if span <= s), A['rdf_tjocklek'][-1][1])
        self.fields.append((p, hus, f, span, a, t))
        for poly, w, L in strips:
            t = next((tt for s_, tt in A['rdf_tjocklek'] if L <= s_ + 0.2), 0.32)
            typ_ = f'Massiv RDF {int(t * 1000)}' + (' (spann > 8,6 m, kontrollera)' if t > 0.31 else '')
            self.add(id=self.nid('RDF'), kategori='RDF massiv', typ=typ_, plan=p, byggnad=hus,
                     z=zt - t, langd=L, bredd=w, hojd=t, area=poly.area, area_netto=poly.area, volym=poly.area * t,
                     anm=f'fältspann {span:.1f} m, elementlängd {L:.1f} m' + (' passbit' if w < A['rdf_bredd'] - 0.05 else '') + (' KONTROLLERA: längd > 8,6 m' if L > 8.6 else ''), geom=poly)

    def run(self):
        self.analys_idag()
        self.build_walls()
        self.build_transfer()
        self.build_slabs()
        return self


def barlinjer(kept, o, karna, gap=15.0, minsum=4.0, ext=2.5, gaps_out=None):
    """Slå ihop kolinjära längsväggar (dörrhål) till genomgående bärlinjer, förläng mot fasad."""
    karna_set = set(id(c) for c in karna)
    groups = []
    for cl in kept:
        if any(cl.equals(k) for k in karna):
            continue
        a = ang(cl)
        ux, uy = math.cos(a), math.sin(a)
        (x1, y1), (x2, y2) = cl.coords[0], cl.coords[-1]
        off = -uy * x1 + ux * y1
        t0, t1 = sorted([ux * x1 + uy * y1, ux * x2 + uy * y2])
        for g in groups:
            if adiff(g['a'], a) < 0.06 and abs(g['off'] - off) < 0.25 and t0 <= g['t1'] + gap and t1 >= g['t0'] - gap:
                g['t0'], g['t1'] = min(g['t0'], t0), max(g['t1'], t1); g['sum'] += cl.length
                g['iv'].append((t0, t1))
                break
        else:
            groups.append(dict(a=a, off=off, t0=t0, t1=t1, sum=cl.length, ux=ux, uy=uy, iv=[(t0, t1)]))
    # andra varvet: slå ihop grupper som nu överlappar
    out = []
    for g in groups:
        if g['sum'] < minsum:
            continue
        ux, uy, off = g['ux'], g['uy'], g['off']
        nx, ny = -uy, ux
        p = (ux * (g['t0'] - ext) + nx * off, uy * (g['t0'] - ext) + ny * off)
        q = (ux * (g['t1'] + ext) + nx * off, uy * (g['t1'] + ext) + ny * off)
        L = LineString([p, q]).intersection(o.buffer(0.05))
        if gaps_out is not None:
            iv = sorted(g['iv'])
            cur = iv[0][1]
            for a0, a1 in iv[1:]:
                if a0 - cur >= 2.0:
                    gaps_out.append(LineString([(ux * cur + nx * off, uy * cur + ny * off), (ux * a0 + nx * off, uy * a0 + ny * off)]))
                cur = max(cur, a1)
        # behåll den del som innehåller originalväggarna
        parts = [l for l in lines_of(L) if l.length > 1.0]
        out += parts
    out = out + list(karna)
    nk = len(out) - len(karna)
    return close_gaps(out, o, gaps_out=gaps_out, nlong=nk)


def close_gaps(lines, o, maxext=9.0, gaps_out=None, nlong=None):
    """Förläng varje bärlinjes ändar tills de möter fasad eller annan bärlinje (max maxext)."""
    res = []
    ring = o.exterior
    for i, l in enumerate(lines):
        others = unary_union([ring] + [m for j, m in enumerate(lines) if j != i])
        (x1, y1), (x2, y2) = l.coords[0], l.coords[-1]
        L = l.length
        if L < 0.5:
            res.append(l); continue
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        pts = []
        mx = maxext if (nlong is None or i < nlong) else 1.5
        for (px, py), s in (((x1, y1), -1), ((x2, y2), 1)):
            P = Point(px, py)
            if P.distance(others) < 0.15:
                pts.append((px, py)); continue
            ray = LineString([(px + s * ux * 0.05, py + s * uy * 0.05), (px + s * ux * mx, py + s * uy * mx)])
            hit = ray.intersection(others.buffer(0.3))
            if hit.is_empty:
                pts.append((px, py)); continue
            d = min(Point(px, py).distance(g) for g in getattr(hit, 'geoms', [hit])) + 0.3
            q = (px + s * ux * d, py + s * uy * d)
            if gaps_out is not None and d > 2.0:
                gaps_out.append(LineString([(px, py), q]))
            pts.append(q)
        res.append(LineString([pts[0], pts[1]]))
    return res


def extend(cl, d):
    (x1, y1), (x2, y2) = cl.coords[0], cl.coords[-1]
    L = cl.length
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    return LineString([(x1 - ux * d, y1 - uy * d), (x2 + ux * d, y2 + uy * d)])


if __name__ == '__main__':
    m = Forslag().run()
    pickle.dump(m, open('forslag.pkl', 'wb'))
    import pandas as pd
    print(pd.DataFrame(m.analys).to_string())
    df = pd.DataFrame([e.row() for e in m.elements])
    print(df.groupby(['kategori', 'typ']).agg(n=('id', 'count'), L=('langd', 'sum'), A=('area', 'sum'), An=('area_netto', 'sum')).round(1).to_string())

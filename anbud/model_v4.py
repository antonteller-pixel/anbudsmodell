"""Anbudsmodell v4: ny bjälklagsindelning.

Regler (generella, lärda av hur konstruktören delat in plattbärlag/HDF i facit):
- Bjälklagsytan delas i fält av bärande väggar/balkar under (dörrhål i bärande väggar
  sluts, så att ett fält = ett rum mellan bärlinjer). Lätta väggar ignoreras.
- Varje fält läggs med kortast spann: spannriktning = normalen mot den fältkant som ger
  kortast typiskt spann (80-percentil av korda). Korridorer får korta plattor tvärs.
- Plattor läggs som raka band (2,4 m plattbärlag, 1,2 m HDF) vinkelräta mot spannet.
  Sista bandet blir passbit; blir resten < 0,6 m delas de två sista lika.
- Hela bjälklagsytan täcks: fält utan stöd på rimligt avstånd får mellanbalkar
  (överföringsbalk + pelare) så att spannet blir ≤ max.
- Podiebjälklaget: inom huskropparna plattbärlag; på gården plattbärlag om spann ≤ 7 m,
  annars HDF 320 (spann ≤ 8,9 m). Längre spann -> mellanbalk.
- Hisschakt och trapphål (fält < 20 m² med text HISS eller trapplinjer) lämnas öppna.
"""
import math, collections
import numpy as np
from shapely.geometry import LineString, Polygon, Point, box, MultiPolygon
from shapely.ops import unary_union
from shapely import affinity

from . import pdfplan as pp
from .model import Element, as_polys, split_line
from .model_v3 import ModelV3


def _rot(g, ang, origin):
    return affinity.rotate(g, -ang, origin=origin, use_radians=True)


def _unrot(g, ang, origin):
    return affinity.rotate(g, ang, origin=origin, use_radians=True)


def chord_span(field, ang, step=0.3, q=80):
    """Typiskt spann i riktning ang: q-percentil av kordalängder genom fältet."""
    c = field.centroid
    f = _rot(field, ang, c)
    x0, y0, x1, y1 = f.bounds
    L = []
    for y in np.arange(y0 + step / 2, y1, step):
        h = f.intersection(LineString([(x0 - 1, y), (x1 + 1, y)]))
        for p in getattr(h, 'geoms', [h]):
            if not p.is_empty and p.length > 0.2:
                L.append(p.length)
    if not L:
        return 1e9
    return float(np.percentile(L, q))


def grid_angles(poly, min_len=3.0):
    """Byggnadens huvudriktningar (modullinjer) ur konturens långa kanter, plus normaler."""
    cand = set()
    for g in as_polys(poly):
        cc = list(g.exterior.simplify(0.1).coords)
        for a, d in zip(cc, cc[1:]):
            if math.dist(a, d) > min_len:
                t = math.atan2(d[1] - a[1], d[0] - a[0]) % math.pi
                cand.add(round(t, 2))
                cand.add(round((t + math.pi / 2) % math.pi, 2))
    out = []
    for a in sorted(cand):
        if all(min(abs(a - b), math.pi - abs(a - b)) > 0.03 for b in out):
            out.append(a)
    return out


def field_angles(field, grid=()):
    if grid:
        # fältets dominerande kantriktning (längdviktad), snäppt till byggnadens rutnät
        w = collections.Counter()
        cc = list(field.exterior.simplify(0.15).coords)
        for a, d in zip(cc, cc[1:]):
            L = math.dist(a, d)
            t = math.atan2(d[1] - a[1], d[0] - a[0]) % math.pi
            g = min(grid, key=lambda x: min(abs(t - x), math.pi - abs(t - x)))
            if min(abs(t - g), math.pi - abs(t - g)) < 0.12:
                w[g % (math.pi / 2)] += L
        if w:
            base = w.most_common(1)[0][0]
            return [base, base + math.pi / 2]
        return list(grid)
    cand = set()
    cc = list(field.exterior.simplify(0.1).coords)
    for a, d in zip(cc, cc[1:]):
        if math.dist(a, d) > 0.9:
            t = math.atan2(d[1] - a[1], d[0] - a[0]) % math.pi
            cand.add(round(t, 3))
            cand.add(round((t + math.pi / 2) % math.pi, 3))
    return sorted(cand)


def best_direction(field, grid=()):
    best = None
    for a in field_angles(field, grid):
        s = chord_span(field, a)
        if best is None or s < best[1] - 0.05:
            best = (a, s)
    return best


def strip_widths(H, W, min_rest=0.6):
    n = int(H // W)
    rest = H - n * W
    if rest < 0.05:
        return [W] * n
    if rest < min_rest and n >= 1:
        return [W] * (n - 1) + [(W + rest) / 2] * 2
    return [W] * n + [rest]


def lay_strips(field, ang, W, min_area=0.15, Lmax=None):
    """Raka band med bredd W vinkelrätt mot spannriktningen ang. -> [(poly, bredd, längd)]."""
    c = field.centroid
    f = _rot(field, ang, c)
    x0, y0, x1, y1 = f.bounds
    out = []
    y = y0
    for w in strip_widths(y1 - y0, W):
        piece = f.intersection(box(x0 - 1, y, x1 + 1, y + w))
        parts = []
        for p in as_polys(piece):
            bx0, by0, bx1, by1 = p.bounds
            if Lmax and bx1 - bx0 > Lmax:
                # för lång platta (fält med flera ben): dela i lika delar, skarv över stöd/lätt vägg
                k = math.ceil((bx1 - bx0) / Lmax)
                for j in range(k):
                    parts += as_polys(p.intersection(box(bx0 + (bx1 - bx0) * j / k, by0 - 1, bx0 + (bx1 - bx0) * (j + 1) / k, by1 + 1)))
            else:
                parts.append(p)
        for p in parts:
            if p.area < min_area:
                continue
            bx0, by0, bx1, by1 = p.bounds
            out.append((_unrot(p, ang, c), min(w, by1 - by0), bx1 - bx0))
        y += w
    return out


class ModelV4(ModelV3):

    def run(self):
        import anbud.model as M
        M.PLANK_SCORE = 'kortast_spann'
        for sname, z, h, pd in self.storeys():
            self.build_walls(sname, z, h, pd)
        self._prepare_podium()
        self.build_transfer()
        self._prune_facade_fb()
        self.build_slabs()
        return self

    # --------------------------------------------------------------- podium
    def _prepare_podium(self):
        st = self.storeys()
        pod = [s for s in st if s[3].p['typ'] == 'entreplan']
        self.pod_outline = None
        if not pod:
            return
        i = st.index(pod[0])
        pd = pod[0][3]
        above = st[i + 1]
        o = pd.buildings['Podium']['raw']
        o = unary_union([Polygon(g.exterior) for g in as_polys(o.buffer(4.0, join_style=2).buffer(-4.0, join_style=2))])
        houses = unary_union([bd['core'] for bd in above[3].buildings.values()])
        # gården på plan 11 sträcker sig mellan husen ner till podiets fasad: stäng konturen
        # (fyller inåtgående hörn < 2r) och ta bort smala utstick (trappor/ramper utanför fasad)
        r, r2 = self.A.get('podium_stangning', 8.0), self.A.get('podium_oppning', 3.0)
        P = unary_union([o, houses]).buffer(r, join_style=1).buffer(-r, join_style=1).simplify(0.05)
        o = max(as_polys(P), key=lambda g: g.area)
        o, _ = pp.split_protrusions(Polygon(o.exterior), depth=r2)
        o = Polygon(o.exterior)
        self.pod_outline = o
        self.houses11 = houses
        gard = o.difference(houses.buffer(0.05, join_style=2))
        self.gard = unary_union([g for g in as_polys(gard) if g.area > 5])

    def _prune_facade_fb(self):
        """FB längs podiets fasad behövs inte: helsandwich bär som väggbalk."""
        if self.pod_outline is None:
            return
        ring = self.pod_outline.exterior.buffer(1.0)
        keep = []
        for e in self.elements:
            if e.kategori == 'Balk' and e.typ.startswith('FB') and e.geom.intersection(ring).length > 0.5 * e.geom.length:
                continue
            keep.append(e)
        n = len(self.elements) - len(keep)
        self.elements = keep
        if n:
            self.notes.append(f'{n} FB längs podiets fasad borttagna: helsandwich-elementen bär som väggbalk.')

    # --------------------------------------------------------------- stöd
    def wall_geoms(self, sname, b=None):
        """Bärande innerväggar som byggts som element på planet (samma väggar som i mängdlistan)."""
        return [e.geom.buffer(max(e.bredd, 0.15) / 2, cap_style=2) for e in self.elements
                if e.kategori == 'Innervägg' and e.plan == sname and (not b or e.byggnad in (b, 'Podium'))]

    def supports_of(self, storey, b=None):
        sname, z, h, pd = storey
        geoms = []
        for bb, bd in pd.buildings.items():
            if b and bb != b and bb != 'Podium':
                continue
            geoms.append(bd['core'].difference(bd['core'].buffer(-0.5, join_style=2)))
        geoms += self.wall_geoms(sname, b)
        geoms += self.drawn_bearing(pd, b)
        return unary_union(geoms) if geoms else Polygon()

    def drawn_bearing(self, pd, b=None):
        """Bärande väggar direkt ur ritningen: lager A-27B (konturlinjer) + svarta fyllningar.
        Fångar korta väggpartier mellan dörrar som väggigenkänningen tappar."""
        key = (pd.name, b)
        cache = self.__dict__.setdefault('_drawn_cache', {})
        if key not in cache:
            g = [sg.buffer(0.1, cap_style=2) for sg in pd.sheet.segments(r'A-27B', ('s',)) if sg.length > 0.25]
            g += [f.buffer(0.03) for f in pd.sheet.fills(r'A-------H--') if f.area > 0.02]
            U = unary_union(g) if g else Polygon()
            cores = [bd['core'] for bb, bd in pd.buildings.items() if not b or bb in (b, 'Podium')]
            U = U.intersection(unary_union(cores).buffer(-0.3, join_style=2)) if cores else Polygon()
            # bara långsträckta partier (väggar), inte små rutor (pelare, schaktväggar < 0,8 m)
            U = unary_union([q for q in as_polys(U) if max(pp.rect_dims(q)) > self.A.get('ritad_barvagg_min_langd', 1.5)])
            cache[key] = [U]
        return cache[key]

    def _facade_extensions(self, sup):
        """Husens fasadlinjer mot gården förlängs över gården till nästa stöd -> bärlinjer (balk)."""
        A = self.A
        gard = self.gard
        out = []
        for g in as_polys(self.houses11):
            cc = list(g.exterior.simplify(0.15).coords)
            for a, d in zip(cc, cc[1:]):
                L = math.dist(a, d)
                if L < A.get('fasadlinje_min_langd', 4.0):
                    continue
                ln = LineString([a, d])
                if ln.buffer(0.6).intersection(gard).area < 1.0:
                    continue
                ux, uy = (d[0] - a[0]) / L, (d[1] - a[1]) / L
                for end, sgn in ((a, -1), (d, 1)):
                    ray = LineString([end, (end[0] + sgn * ux * 40, end[1] + sgn * uy * 40)])
                    hit = ray.intersection(gard.buffer(0.05))
                    for piece in getattr(hit, 'geoms', [hit]):
                        if piece.is_empty or piece.geom_type != 'LineString':
                            continue
                        if piece.distance(Point(end)) > 0.4 or piece.length < 2.0:
                            continue
                        free = piece.difference(sup.buffer(0.1))
                        if free.length > 2.0:
                            out.append(piece)
        # ta bort dubbletter (samma linje från två håll)
        res = []
        for l in sorted(out, key=lambda l: -l.length):
            if all(l.buffer(0.3).intersection(r).length < 0.5 * l.length for r in res):
                res.append(l)
        return res

    # --------------------------------------------------------------- bjälklag
    def build_slabs(self):
        A = self.A
        st = self.storeys()
        by_b = collections.defaultdict(list)
        for s in st:
            for b in s[3].buildings:
                by_b[b].append(s)
        self.slab_cover = []
        for i, (sname, z, h, pd) in enumerate(st):
            below = st[i - 1] if i > 0 else None
            if pd.p['typ'] == 'entreplan':
                if below and below[3].p['typ'] == 'kallare':
                    for bb, bbd in below[3].buildings.items():
                        self._slab_job(sname, z, 'Podium', bbd['core'], self.supports_of(below, None), A['bjalklag_tjocklek_podium'], below)
                continue
            if pd.p['typ'] == 'kallare' or (below and below[3].p['typ'] == 'entreplan'):
                continue
            for b, bd in pd.buildings.items():
                poly = bd['core']
                if below and b in below[3].buildings:
                    poly = unary_union([poly, below[3].buildings[b]['core']])
                self._slab_job(sname, z, b, poly, self.supports_of(below, b), A['bjalklag_tjocklek_bostad'], below)
        if self.pod_outline is not None:
            pod = [s for s in st if s[3].p['typ'] == 'entreplan'][0]
            above = st[st.index(pod) + 1]
            self._podium_slab(above[0], pod[1] + pod[2], pod)
        for b, ss in by_b.items():
            if b == 'Podium':
                continue
            sname, z, h, pd = ss[-1]
            self._slab_job(f'Tak {b}', z + h, b, pd.buildings[b]['core'], self.supports_of(ss[-1], b), A['bjalklag_tjocklek_tak'], ss[-1])

    def _openings(self, storey):
        """Hiss/trapphål: små fält med text HISS eller trapplinjer (A-45C)."""
        if storey is None:
            return [], []
        pd = storey[3]
        txt = [Point(x, y) for t, x, y in pd.sheet.texts() if 'HISS' in str(t).upper()]
        tr = pd.sheet.segments(r'A-45C', ('s',))
        return txt, tr

    def _fields(self, poly, sup):
        A = self.A
        cl = A.get('dorrhal_slut_bjalklag', 0.7)
        supc = sup.buffer(cl, join_style=2).buffer(-cl, join_style=2) if not sup.is_empty else sup
        fields = poly.difference(supc)
        out = []
        for f in as_polys(fields):
            if f.area <= 0.3:
                continue
            # väggstumpar och små pelare inne i fältet bryter inte plattorna (plattan går över)
            r = A.get('stump_utjamning', 0.3)
            g = f.buffer(r, join_style=2).buffer(-r, join_style=2).intersection(poly)
            g = max(as_polys(g), key=lambda q: q.area) if not g.is_empty else f
            g = Polygon(g.exterior, [h for h in g.interiors if Polygon(h).area > 1.0])
            out.append(g)
        return out, supc

    def _slab_job(self, plan, z, b, poly, sup, t, storey_for_holes=None, kind_fn=None, beams=None):
        A = self.A
        if poly.is_empty:
            return
        fields, supc = self._fields(poly, sup)
        self._grid = grid_angles(poly)
        hiss, trappa = self._openings(storey_for_holes)
        out = []
        for f in fields:
            if f.area < 20 and (any(f.contains(p) for p in hiss) or sum(s.intersection(f).length for s in trappa) > 2.0):
                self.notes.append(f'{plan} {b}: öppning {f.area:.1f} m² (hiss/trappa) lämnas utan bjälklag.')
                continue
            out += self._layout_field(plan, b, f, kind_fn, beams)
        zt = z - t
        for kind, g, w, L, span in out:
            if kind == 'PB':
                W, name, cat, th, pre = A['plattbarlag_bredd'], 'Plattbärlag 50', 'Plattbärlag', 0.05, 'PB'
            else:
                W, name, cat, th, pre = 1.2, f'HDF {int(A.get("hdf_tjocklek", 0.32) * 1000)}', 'HDF', A.get('hdf_tjocklek', 0.32), 'HD'
            std = abs(w - W) < 0.05 and g.area > 0.9 * w * L
            typ = f'{name} b={int(W * 1000)}' if std else f'{name} passbit'
            el = Element(self.nid(pre), cat, typ, plan, b, zt, L, w, th, g.area, g.area, g.area * th,
                         f'{"standard" if std else "passbit"} b={w:.2f}; spann {span:.1f} m', g)
            el.antal_plattor = 1
            self.elements.append(el)
        # pågjutning (netto innanför ytterväggar, minus bärande väggar under)
        area = poly.difference(supc).area
        has_hdf = any(k == 'HDF' for k, *_ in out)
        tp = t - 0.05
        el = Element(self.nid('BJ'), 'Pågjutning', f'Pågjutning {int(round(tp * 1000))}', plan, b, z - tp, 0, 0, tp,
                     area, area, area * tp, 'nettoarea mellan bärande väggar' + (' (HDF-delen: 50 mm)' if has_hdf else ''), poly)
        self.elements.append(el)
        cov = sum(g.area for k, g, *_ in out)
        self.slab_cover.append((plan, b, round(poly.area, 1), round(poly.difference(supc).area, 1), round(cov, 1)))

    def _layout_field(self, plan, b, f, kind_fn=None, beams=None, depth=0, kind=None):
        """Lägg ut plattor i ett fält; dela fältet med mellanbalk om spannet blir för långt."""
        A = self.A
        ang, span = best_direction(f, self._grid)
        if kind is None:
            kind = kind_fn(f, span) if kind_fn else 'PB'
        smax = A.get('hdf_max_spann', 8.9) if kind == 'HDF' else A.get('plattbarlag_max_spann', 8.0)
        if span > smax and depth < 2 and beams is not None:
            # mellanbalk(ar) vinkelrätt mot spannet
            c = f.centroid
            fr = _rot(f, ang, c)
            x0, y0, x1, y1 = fr.bounds
            n = math.ceil(span / (A.get('hdf_mal_spann', 8.5) if kind == 'HDF' else A.get('mellanbalk_mal_spann', 7.5)))
            cut = []
            for k in range(1, n):
                x = x0 + (x1 - x0) * k / n
                ln = _unrot(LineString([(x, y0 - 1), (x, y1 + 1)]), ang, c).intersection(f)
                for s in getattr(ln, 'geoms', [ln]):
                    if s.length > 1.0:
                        cut.append(s)
            if cut:
                beams.extend(cut)
                parts = f.difference(unary_union([s.buffer(0.25, cap_style=2) for s in cut]))
                res = []
                for p in as_polys(parts):
                    if p.area > 0.3:
                        res += self._layout_field(plan, b, p, kind_fn, beams, depth + 1, kind)
                return res
        W = A['plattbarlag_bredd'] if kind == 'PB' else 1.2
        return [(kind, g, w, L, span) for g, w, L in lay_strips(f, ang, W, Lmax=smax + 0.3)]

    def _podium_slab(self, plan, z, pod):
        A = self.A
        pd10 = pod[3]
        pd11 = self.storeys()[self.storeys().index(pod) + 1][3]
        beams_now = [e.geom for e in self.elements if e.kategori == 'Balk']
        inne = self.houses11.buffer(-0.3, join_style=2)
        # under gården: plan 10:s väggar och fasader; inom huskropparna: bostadsplanets indelning
        sup10 = unary_union(self.wall_geoms(pod[0]) + [g.buffer(0.05) for g in pd10.ext_solid if g.area > 0.05]
                            + self.drawn_bearing(pd10)).difference(inne)
        sup = unary_union([self.pod_outline.difference(self.pod_outline.buffer(-0.5, join_style=2)), sup10]
                          + [g.buffer(0.25) for g in beams_now if g.intersection(inne).length < 0.5 * g.length]
                          + [bd['core'].exterior.buffer(0.2) for bd in pd11.buildings.values()]
                          + self.wall_geoms(self.storeys()[self.storeys().index(pod) + 1][0])
                          + self.drawn_bearing(pd11))
        houses = self.houses11
        ext = self._facade_extensions(sup)
        sup = unary_union([sup] + [l.buffer(0.25, cap_style=2) for l in ext])
        pb_max_gard = A.get('gard_plattbarlag_max_spann', 7.0)

        def kind_fn(f, span):
            inside = f.intersection(houses).area > 0.5 * f.area
            return 'PB' if inside or span <= pb_max_gard else 'HDF'

        new_beams = []
        self._ext_beams = ext
        self._slab_job(plan, z, 'Podium', self.pod_outline, sup, A['bjalklag_tjocklek_podium'], None, kind_fn, new_beams)
        # mellanbalkar + pelare
        zt = z - A['bjalklag_tjocklek_podium']
        sup10 = unary_union([r for c, t, r in pd10.int_walls_raw] + [g for g in pd10.ext_solid if g.area > 0.05]
                            + [self.pod_outline.exterior.buffer(0.3)])
        cols = [e.geom for e in self.elements if e.kategori == 'Pelare' and e.plan == 'Plan 10']
        maxlen = A.get('balk_max_langd_v3', 9.5)
        added_cols = 0
        for ln, why in [(l, 'förlängd fasadlinje över gården (bärlinje)') for l in ext] + [(l, 'mellanbalk: bjälklagsfält utan stöd inom max spann') for l in new_beams]:
            for piece in split_line(ln, maxlen):
                bl = piece.length
                self.elements.append(Element(self.nid('RB'), 'Balk', 'RB 500x1000', 'Plan 10 (under bjälklag 11)', 'Podium',
                                             zt - 1.0 + A['bjalklag_tjocklek_podium'] * 0, bl, 0.5, 1.0, 0, 0, bl * 0.5,
                                             why, piece))
                for pt in (Point(piece.coords[0]), Point(piece.coords[-1])):
                    if pt.distance(sup10) > 0.5 and all(pt.distance(c) > 1.2 for c in cols):
                        d = A['pelare_dim']
                        g = pt.buffer(d / 2, cap_style=3)
                        cols.append(g)
                        added_cols += 1
                        self.elements.append(Element(self.nid('RP'), 'Pelare', f'RP {int(d * 1000)}x{int(d * 1000)}', 'Plan 10', 'Podium',
                                                     pod[1], 0, d, pod[2] - A['bjalklag_tjocklek_podium'], 0, 0, d * d * (pod[2] - A['bjalklag_tjocklek_podium']),
                                                     'tillagd: ände av mellanbalk', pt))
        if ext:
            self.notes.append(f'Podiebjälklaget: {len(ext)} husfasadlinjer förlängda över gården som bärlinjer ({sum(l.length for l in ext):.0f} m balk).')
        if new_beams:
            self.notes.append(f'Podiebjälklaget: {len(new_beams)} mellanbalkar ({sum(l.length for l in new_beams):.0f} m) och {added_cols} pelare '
                              f'tillagda där fältet saknade stöd inom max spann.')

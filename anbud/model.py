"""Blind anbudsmodell för betongstomme ur arkitektens PDF-planer.

Flöde:
  1. Läs varje plan (PDF) -> byggnadskonturer, balkonger, bärande innerväggar, pelare.
  2. Bygg element: ytterväggar (helsandwich/halvsandwich), innerväggar, bjälklag
     (plattbärlag), balkonger, pelare, samt överföringsbalkar/pelare i första bjälklaget.
  3. Exportera mängdlista (CSV/XLSX/JSON), rapport och IFC.

Alla antaganden styrs av projektets config.json (sektion "antaganden").
"""
import json, math, os, collections
from dataclasses import dataclass, field, asdict
from shapely.geometry import LineString, Polygon, MultiPolygon, Point
from shapely.ops import unary_union

from . import pdfplan as pp


# ----------------------------------------------------------------- datatyper

@dataclass
class Element:
    id: str
    kategori: str          # Yttervägg, Innervägg, Bjälklag, Balkong, Balk, Pelare
    typ: str               # t.ex. Halvsandwich, Gråvägg 200, Plattbärlag 50+220
    plan: str
    byggnad: str
    z: float               # underkant (m, RH)
    langd: float = 0.0     # m
    bredd: float = 0.0     # m (tjocklek för väggar, bredd för balk/pelare)
    hojd: float = 0.0      # m
    area: float = 0.0      # m² brutto (vägg: L*H, bjälklag: planarea)
    area_netto: float = 0.0
    volym: float = 0.0     # m³ betong (approx)
    anm: str = ''
    geom: object = field(default=None, repr=False)   # LineString (väggar/balkar) / Polygon / Point

    def row(self):
        d = asdict(self)
        d.pop('geom')
        for k in ('z', 'langd', 'bredd', 'hojd', 'area', 'area_netto', 'volym'):
            d[k] = round(d[k], 3)
        return d


def split_line(line, maxlen):
    n = max(1, math.ceil(line.length / maxlen - 1e-6))
    return [LineString([line.interpolate(i / n, normalized=True), line.interpolate((i + 1) / n, normalized=True)])
            for i in range(n)]


def as_polys(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type == 'Polygon':
        return [g]
    return [h for h in getattr(g, 'geoms', []) if h.geom_type == 'Polygon']


PLANK_SCORE = 'farst_plattor'


def plank_layout(slab, sup, W, dirs, gap_close=0.85, min_area=0.4, wall_angles=None):
    """Lägg ut plattbärlag (bredd W) i fält mellan bärlinjer.

    Fält = bjälklagsyta minus stöd (dörröppningar stängs med gap_close).
    För varje fält väljs den väggriktning som ger kortast spann: plattorna
    spänner då vinkelrätt mot stödväggarna. Varje bit av en remsa = en platta.
    Returnerar (antal, [(spann, area)], [plattpolygoner]).
    """
    from shapely import affinity
    zones = as_polys(slab.difference(sup.buffer(gap_close, join_style=2)))
    n_tot, spans, geoms = 0, [], []
    for z in zones:
        z = z.buffer(gap_close - 0.1, join_style=2).intersection(slab).difference(sup.buffer(0.1, join_style=2))
        if z.area < min_area:
            continue
        best = None
        zb = z.buffer(1.0)
        local = collections.Counter()
        for ang, rect in (wall_angles or []):
            if rect.intersects(zb):
                local[round(math.degrees(ang)) % 180] += rect.area
        ldirs = [math.radians(a) for a, _ in local.most_common(2)] or dirs
        for d in ldirs:
            for a in (d, d + math.pi / 2):
                # rotera så att spannriktningen blir x-axeln
                zr = affinity.rotate(z, -a, origin=(0, 0), use_radians=True)
                x0, y0, x1, y1 = zr.bounds
                pcs = []
                y = y0
                while y < y1 - 1e-6:
                    strip = Polygon([(x0 - 1, y), (x1 + 1, y), (x1 + 1, y + W), (x0 - 1, y + W)])
                    for p in as_polys(zr.intersection(strip)):
                        if p.area >= min_area:
                            bx = p.bounds
                            pcs.append((bx[2] - bx[0], p))
                    y += W
                if not pcs:
                    continue
                maxspan = max(L for L, p in pcs)
                meanspan = sum(L for L, p in pcs) / len(pcs)
                if PLANK_SCORE == 'kortast_spann':
                    score = (maxspan > 8.0, meanspan)
                else:
                    score = (maxspan > 8.0, len(pcs) + 0.5 * maxspan)
                if best is None or score < best[0]:
                    best = (score, a, pcs)
        if best:
            _, a, pcs = best
            n_tot += len(pcs)
            for L, p in pcs:
                spans.append((L, p.area))
                geoms.append(affinity.rotate(p, a, origin=(0, 0), use_radians=True))
    return n_tot, spans, geoms


# ----------------------------------------------------------------- planläsning

class PlanData:
    def __init__(self, cfg, pcfg, base):
        self.cfg, self.p = cfg, pcfg
        self.A = cfg['antaganden']
        self.sheet = pp.Sheet(os.path.join(base, pcfg['blad']), cfg.get('skala', 100))
        self.name = pcfg['namn']
        s = self.sheet
        outlines = pp.building_outlines(s)
        self.buildings = {}
        for o in outlines:
            core, prot = pp.split_protrusions(o)
            b = self._which(core)
            if b not in pcfg['byggnader']:
                continue
            self.buildings[b] = dict(raw=o, core=core, balk=prot)
        cores = [v['core'] for v in self.buildings.values()]
        self.int_walls_raw = pp.interior_bearing_walls(s, cores)
        self.columns = pp.columns(s)
        # solida ytterväggsbitar (pelare/pelarväggar mellan fönster)
        self.ext_solid = [r for _, t, r in pp.paired_walls(s.segments(r'A-27C', ('s',)), 0.3, 0.62)]
        self.ext_solid += [f for f in s.fills(r'A-------H--')]
        self.ext_solid_u = unary_union([g.buffer(0.02) for g in self.ext_solid]) if self.ext_solid else Polygon()

    def _which(self, poly):
        x = poly.centroid.x
        for b in self.p['byggnader']:
            r = self.cfg['byggnader'][b]
            if r['xmin'] <= x < r['xmax']:
                return b
        return '?'

    def walls_in(self, b):
        core = self.buildings[b]['core'].buffer(0.3)
        return [w for w in self.int_walls_raw if w[0].intersects(core)]


# ----------------------------------------------------------------- modell

class Model:
    def __init__(self, config_path):
        self.cfg_path = config_path
        self.cfg = json.load(open(config_path))
        self.base = os.path.normpath(os.path.join(os.path.dirname(config_path), self.cfg['underlag_dir']))
        self.A = self.cfg['antaganden']
        self.plans = [PlanData(self.cfg, p, self.base) for p in self.cfg['plan']]
        self.elements = []
        self.notes = []
        self._n = collections.Counter()

    def nid(self, prefix):
        self._n[prefix] += 1
        return f'{prefix}{self._n[prefix]:03d}'

    # storeys utvecklade (Plan 12-14 -> 12, 13, 14)
    def storeys(self):
        out = []
        for pd in self.plans:
            n = pd.p.get('antal', 1)
            if n == 1:
                out.append((pd.name, pd.p['golv'], pd.p['hojd'], pd))
            else:
                first = int(pd.name.split()[1].split('-')[0])
                for i in range(n):
                    out.append((f'Plan {first + i}', pd.p['golv'] + i * pd.p['hojd'], pd.p['hojd'], pd))
        return sorted(out, key=lambda s: s[1])

    # ------------------------------------------------------------- väggar
    def slab_t(self, pd):
        return self.A['bjalklag_tjocklek_podium'] if pd.p['typ'] in ('entreplan',) else self.A['bjalklag_tjocklek_bostad']

    def build_walls(self, sname, z, h, pd):
        A = self.A
        t_slab_above = self.slab_t(pd)
        wall_h = h - t_slab_above
        for b, bd in pd.buildings.items():
            core = bd['core']
            # --- ytterväggar längs konturens raka sträckor
            typ = pd.p.get('yttervagg', 'Halvsandwich')
            oh = A['oppningshojd_entreplan'] if pd.p['typ'] == 'entreplan' else A['oppningshojd_bostad']
            ring = core.exterior.simplify(0.05)
            coords = list(ring.coords)
            edges = [LineString([a, c]) for a, c in zip(coords, coords[1:]) if math.dist(a, c) > 0.6]
            for e in edges:
                # andel solid vägg längs sträckan (resten = fönster/dörr/glasparti)
                band = e.buffer(0.6, cap_style=2)
                solid = pd.ext_solid_u.intersection(band)
                cov = 0.0
                if not solid.is_empty:
                    # projicera solida bitar på kantlinjen
                    ivs = []
                    for g in as_polys(solid):
                        ps = [e.project(Point(c)) for c in g.exterior.coords]
                        ivs.append((min(ps), max(ps)))
                    ivs.sort()
                    cur = None
                    for a_, b_ in ivs:
                        if cur and a_ <= cur[1]:
                            cur[1] = max(cur[1], b_)
                        else:
                            if cur:
                                cov += cur[1] - cur[0]
                            cur = [a_, b_]
                    if cur:
                        cov += cur[1] - cur[0]
                cov = min(cov, e.length)
                open_len = max(0.0, e.length - cov)
                ext_h = h  # ytterväggselement = våningshöjd (täcker bjälklagskant)
                for piece in split_line(e, A['element_max_langd_yttervagg']):
                    f = piece.length / e.length
                    ar = piece.length * ext_h
                    an = ar - open_len * f * oh
                    tt = A['helsandwich_tjocklek'] if 'Hel' in typ else A['yttervagg_tjocklek_ritad']
                    tbet = tt if 'Hel' in typ else A['halvsandwich_innerskiva']
                    if 'Källar' in typ:
                        tt = tbet = 0.25
                    self.elements.append(Element(self.nid('YV'), 'Yttervägg', typ, sname, b, z, piece.length, tt, ext_h,
                                                 ar, max(an, 0.2 * ar), max(an, 0.2 * ar) * tbet,
                                                 f'öppningar ~{open_len * f:.1f} m × {oh} m', piece))
            # --- bärande innerväggar
            if pd.p['typ'] == 'kallare':
                continue
            walls = pd.walls_in(b)
            merged = pp.merge_centerlines(walls, gap=A['dorroppning_slas_ihop_max'])
            raw_len = collections.defaultdict(float)
            for cl, t in merged:
                if cl.length < 0.5:
                    continue
                # dörröppningar = sammanslagen längd minus faktisk ritad vägg
                drawn = unary_union([r for c, tt, r in walls if c.distance(cl) < 0.05]).length / 2 if walls else cl.length
                for piece in split_line(cl, A['element_max_langd_innervagg']):
                    ar = piece.length * wall_h
                    tt = A['innervagg_tjocklek'] if t < 0.24 else round(t, 2)
                    vt = 'Gråvägg 200' if t < 0.24 else 'Gråvägg 250–340 (kontrollera)'
                    self.elements.append(Element(self.nid('IV'), 'Innervägg', vt, sname, b, z,
                                                 piece.length, tt, wall_h, ar, ar, ar * tt, '', piece))
            # --- balkonger (utskjutande) + loggior (manuellt)
            for q in (bd['balk'] if pd.p['typ'] == 'bostad' else []):
                w, l = pp.rect_dims(q)
                self.elements.append(Element(self.nid('BK'), 'Balkong', 'Balkongplatta prefab', sname, b, z - 0.2,
                                             l, w, 0.2, q.area, q.area, q.area * 0.2, 'utkragande, läst ur plan', q))
            nlog = self.A.get('loggior_manuellt', {}).get(pd.name, {}).get(b, 0)
            for i in range(nlog):
                ar = self.A['loggia_storlek_m2']
                self.elements.append(Element(self.nid('BK'), 'Balkong', 'Loggiaplatta/indragen balkong', sname, b, z - 0.2,
                                             0, 0, 0.2, ar, ar, ar * 0.2, 'manuellt räknad i plan (inglasad loggia)', None))

    # ------------------------------------------------------------- bjälklag
    def build_slabs(self):
        A = self.A
        st = self.storeys()
        by_b = collections.defaultdict(list)
        for s in st:
            for b in s[3].buildings:
                by_b[b].append(s)
        slabs = []   # (plan, z, byggnad, polygon, stödjande storey)
        for i, (sname, z, h, pd) in enumerate(st):
            below = st[i - 1] if i > 0 else None
            for b, bd in pd.buildings.items():
                if pd.p['typ'] == 'entreplan':
                    # bjälklag över källare (del av plan 10)
                    if below and below[3].p['typ'] == 'kallare':
                        for bb, bbd in below[3].buildings.items():
                            slabs.append((sname, z, 'Podium', bbd['core'], below, A['bjalklag_tjocklek_podium']))
                    continue
                if pd.p['typ'] == 'kallare':
                    continue
                poly = bd['core']
                if below and below[3].p['typ'] == 'entreplan':
                    continue   # hanteras som podiebjälklag nedan
                if below and b in below[3].buildings:
                    poly = unary_union([poly, below[3].buildings[b]['core']])
                slabs.append((sname, z, b, poly, below, A['bjalklag_tjocklek_bostad']))
        # podiebjälklag plan 11 = hela entréplanets kontur inkl. underbyggd gård
        pod = [s for s in st if s[3].p['typ'] == 'entreplan']
        if pod:
            sname, z, h, pd = pod[0]
            above = st[st.index(pod[0]) + 1]
            o = pd.buildings['Podium']['raw']
            o = Polygon(o.buffer(4.0, join_style=2).buffer(-4.0, join_style=2).exterior)
            slabs.append((above[0], z + h, 'Podium', o, pod[0], A['bjalklag_tjocklek_podium']))
        # yttertak / takbjälklag per byggnad
        for b, ss in by_b.items():
            if b == 'Podium':
                continue
            sname, z, h, pd = ss[-1]
            slabs.append((f'Tak {b}', z + h, b, pd.buildings[b]['core'], ss[-1], A['bjalklag_tjocklek_tak']))

        for plan, z, b, poly, sup, t in slabs:
            self._plattbarlag(plan, z, b, poly, sup, t)

    def _wall_dirs(self, storey, b):
        """Dominerande väggriktningar (rad) i våningen under, viktat med längd."""
        if storey is None:
            return [0.0, math.pi / 2]
        h = collections.Counter()
        pd = storey[3]
        for bb in pd.buildings:
            if b and bb != b and bb != 'Podium':
                continue
            for c, t, r in pd.walls_in(bb):
                (x1, y1), (x2, y2) = c.coords
                a = round(math.degrees(math.atan2(y2 - y1, x2 - x1)) % 180)
                h[a] += c.length
        dirs = []
        for a, L in h.most_common():
            if all(min(abs(a - d), 180 - abs(a - d)) > 4 for d in dirs):
                dirs.append(a)
            if len(dirs) >= 4:
                break
        dirs = dirs or [0, 90]
        return [math.radians(d) for d in dirs]

    def _wall_angles(self, storey, b, poly):
        out = []
        if storey is None:
            return out
        pd = storey[3]
        for bb, bd in pd.buildings.items():
            if b and bb != b and bb != 'Podium':
                continue
            for c, t, r in pd.walls_in(bb):
                (x1, y1), (x2, y2) = c.coords
                out.append((math.atan2(y2 - y1, x2 - x1) % math.pi, r))
            cc = list(bd['core'].exterior.simplify(0.05).coords)
            for a, d in zip(cc, cc[1:]):
                if math.dist(a, d) > 1.0:
                    out.append((math.atan2(d[1] - a[1], d[0] - a[0]) % math.pi, LineString([a, d]).buffer(0.25)))
        return out

    def supports_of(self, storey, b=None):
        """Stödlinjer (väggytor) i våningen under ett bjälklag."""
        sname, z, h, pd = storey
        geoms = []
        for bb, bd in pd.buildings.items():
            if b and bb != b and bb != 'Podium':
                continue
            geoms.append(bd['core'].difference(bd['core'].buffer(-0.5, join_style=2)))
            geoms += [r for c, t, r in pd.walls_in(bb)]
        return unary_union(geoms) if geoms else Polygon()

    def _plattbarlag(self, plan, z, b, poly, sup_storey, t):
        A = self.A
        W = A['plattbarlag_bredd']
        sup = self.supports_of(sup_storey, b) if sup_storey else Polygon()
        if plan.startswith('Plan 11') and b == 'Podium':
            # stöd = väggar plan 10 + överföringsbalkar (läggs till senare) -> använd bostadsplanets väggar som linjer
            pd11 = [s for s in self.storeys() if s[0] == 'Plan 11'][0][3]
            sup = unary_union([sup] + [r for bb in pd11.buildings for c, tt, r in pd11.walls_in(bb)]
                              + [pd11.buildings[bb]['core'].exterior.buffer(0.25) for bb in pd11.buildings])
        tot_n, spans, planks = plank_layout(poly, sup, W, self._wall_dirs(sup_storey, b),
                                            wall_angles=self._wall_angles(sup_storey, b, poly))
        self.plank_records = getattr(self, 'plank_records', []) + [(plan, z - t, t, planks)]
        area = poly.area
        if A.get('bjalklag_netto_utan_vaggar'):
            # nettoarea = innanför ytterväggarnas tjocklek, minus bärande innerväggar under
            inner = poly.buffer(-A['yttervagg_tjocklek_ritad'], join_style=2)
            iw = unary_union([r for bb in (sup_storey[3].buildings if sup_storey else [])
                              if bb in (b, 'Podium') for c, tt, r in sup_storey[3].walls_in(bb)]) if sup_storey else Polygon()
            area = inner.difference(iw).area
        big = sum(a for s, a in spans if s > A['hdf_rekommenderas_over_spann'])
        typ = f'Plattbärlag 50+{int(round((t - 0.05) * 1000))}'
        anm = f'{tot_n} st plattbärlag à {W} m (uppskattat ur fält mellan bärlinjer)'
        if big > 0:
            anm += f'; {big:.0f} m² med spann > {A["hdf_rekommenderas_over_spann"]} m (överväg HDF eller balkar)'
        self.elements.append(Element(self.nid('BJ'), 'Bjälklag', typ, plan, b, z - t, 0, 0, t, area, area,
                                     area * t, anm, poly))
        self.elements[-1].antal_plattor = tot_n

    # ------------------------------------------------------------- överföring plan 10 -> 11
    def build_transfer(self):
        A = self.A
        st = self.storeys()
        pod = [s for s in st if s[3].p['typ'] == 'entreplan']
        if not pod:
            return
        i = st.index(pod[0])
        sname, z10, h10, p10 = pod[0]
        s11 = st[i + 1]
        p11 = s11[3]
        zt = z10 + h10 - A['bjalklag_tjocklek_podium']
        # stöd i plan 10: bärande innerväggar, solida fasadpartier, befintliga pelare
        sup_geoms = [r for c, t, r in p10.int_walls_raw]
        sup_geoms += [g for g in p10.ext_solid if g.area > 0.05]
        sup_geoms += [c.buffer(0.05) for c in p10.columns]
        sup = unary_union(sup_geoms)
        supb = sup.buffer(0.25)
        cols = list(p10.columns)
        # linjer i plan 11 som behöver bäras
        lines = []
        for b, bd in p11.buildings.items():
            ring = bd['core'].exterior.simplify(0.05)
            c = list(ring.coords)
            off = bd['core'].buffer(-A['yttervagg_tjocklek_ritad'] / 2, join_style=2)
            for pg in as_polys(off):
                cc = list(pg.exterior.simplify(0.05).coords)
                lines += [('Yttervägg', b, LineString([a, d])) for a, d in zip(cc, cc[1:]) if math.dist(a, d) > 0.4]
            for cl, t in pp.merge_centerlines(p11.walls_in(b), gap=A['dorroppning_slas_ihop_max']):
                if cl.length > 0.5:
                    lines.append(('Innervägg', b, cl))
        self.transfer = []
        new_cols = []
        def add_col(pt):
            if all(pt.distance(c.centroid) > 1.0 for c in cols + new_cols):
                new_cols.append(pt.buffer(A['pelare_dim'] / 2, cap_style=3))

        maxlen = A.get('balk_max_langd', 9.0)
        for kind, b, ln in lines:
            if kind == 'Yttervägg' and not A.get('fasadbalk_under_ytterväggar', True):
                continue  # helsandwich i plan 10 antas bära som väggbalk över öppningar
            free = ln.difference(supb)
            ivs = []
            for seg in ([free] if free.geom_type == 'LineString' else list(getattr(free, 'geoms', []))):
                if seg.is_empty or seg.length < 0.4:
                    continue
                ivs.append(sorted((ln.project(Point(seg.coords[0])), ln.project(Point(seg.coords[-1])))))
            ivs.sort()
            # slå ihop fria sträckor som bara skiljs av korta stöd (pelare/pelarväggar)
            merged = []
            for a_, b_ in ivs:
                if merged and a_ - merged[-1][1] < A.get('balk_slå_ihop_over_stod', 1.5):
                    merged[-1][1] = b_
                    merged[-1][2].append((a_, b_))
                else:
                    merged.append([a_, b_, [(a_, b_)]])
            for a_, b_, parts in merged:
                L = b_ - a_
                if L < 0.6:
                    continue
                seg = LineString([ln.interpolate(a_), ln.interpolate(b_)])
                # ändstöd
                for pt in (Point(seg.coords[0]), Point(seg.coords[-1])):
                    if pt.distance(sup) > 0.45:
                        add_col(pt)
                # mellanpelare där en fri delsträcka är för lång
                maxfree = 0.0
                for pa, pb in parts:
                    f = pb - pa
                    nsp = max(1, math.ceil(f / A['balk_max_spann_utan_pelare']))
                    for k in range(1, nsp):
                        add_col(ln.interpolate(pa + f * k / nsp))
                    maxfree = max(maxfree, f / nsp)
                hb = max(A['balk_min_hojd'], math.ceil(maxfree / A['balk_spann_hojd_kvot'] * 10) / 10)
                bw = A['balk_bredd'] if kind == 'Innervägg' else 0.45
                typ = ('Överföringsbalk' if kind == 'Innervägg' else 'Fasadbalk') + f' {int(bw * 1000)}x{int(hb * 1000)}'
                for piece in split_line(seg, maxlen):
                    bl = piece.length + 0.4
                    self.elements.append(Element(self.nid('BA'), 'Balk', typ,
                                                 'Plan 10 (under bjälklag 11)', b, zt - hb, bl, bw, hb, 0, 0, bl * bw * hb,
                                                 f'bär {kind.lower()} plan 11; max fritt spann {maxfree:.1f} m', piece))
        for c in cols:
            w, l = pp.rect_dims(c)
            self.elements.append(Element(self.nid('PE'), 'Pelare', f'Betongpelare {int(round(w * 100)) * 10}x{int(round(l * 100)) * 10}',
                                         'Plan 10', 'Podium', z10, 0, w, h10 - A['bjalklag_tjocklek_podium'], 0, 0,
                                         w * l * (h10 - A['bjalklag_tjocklek_podium']), 'ritad i A-plan', c.centroid))
        for c in new_cols:
            d = A['pelare_dim']
            self.elements.append(Element(self.nid('PE'), 'Pelare', f'Betongpelare {int(d * 1000)}x{int(d * 1000)}',
                                         'Plan 10', 'Podium', z10, 0, d, h10 - A['bjalklag_tjocklek_podium'], 0, 0,
                                         d * d * (h10 - A['bjalklag_tjocklek_podium']),
                                         'tillagd: balkände/mellanstöd utan stöd i A-plan', c.centroid))

    # ------------------------------------------------------------- kör
    def run(self):
        global PLANK_SCORE
        PLANK_SCORE = self.A.get('plattbarlag_val', 'farst_plattor')
        for sname, z, h, pd in self.storeys():
            self.build_walls(sname, z, h, pd)
        self.build_slabs()
        self.build_transfer()
        return self

"""Anbudsmodell ur Revit-PDF (utan lager) + arkitektens IFC som komplement.

Första projekt: Täby Vårdboende (Bergkristallen 3, Hus B).

Flöde per plan (PDF-blad):
  1. Tjocka svarta linjer (snittade väggar) -> väggpar med tjocklek. Par med andra linjer
     emellan förkastas (två väggar bredvid varandra är inte en tjock vägg).
  2. Tjocklek -> klass: ~0,48 yttervägg, 0,17-0,33 betong (lgh-skiljande/schakt), övrigt lätt.
  3. Byggnadskontur = morfologisk stängning av väggarna; fasadöppningar = luckor i ytterväggen.
  4. Bjälklag per nivå: fält = bjälklagsytan minus bärande linjer under (dörrar slutna),
     plattbärlag 2,4 m i raka rektanglar, högst en passbit/fält och passbit >= 1,2 m, RD vid
     trapphus och hiss, HDF där spannet är för långt för plattbärlag.
  5. Överföring plan 10 -> 11: betongväggar på plan 11 utan stöd i plan 10 bärs av balkar
     (huvudlinjer) och pelare.
Öppningshöjder och våningshöjder tas från arkitektens IFC (om given).
"""
import json, math, os, collections, statistics
import numpy as np
from shapely.geometry import LineString, Polygon, Point, MultiPolygon, box
from shapely.ops import unary_union, substring
from shapely.strtree import STRtree
from shapely import affinity

from . import pdfplan as pp
from .revitplan import RevitSheet, faces, rect_dims
from .model import Element, as_polys
from .model_v3 import intervals_on, plan_joints
from .model_v4 import chord_span, lay_strips, lay_hdf_rows, strip_widths, _rot, _unrot


def _ang(l):
    (x1, y1), (x2, y2) = l.coords[0], l.coords[-1]
    return math.atan2(y2 - y1, x2 - x1)


STD_T = (0.08, 0.10, 0.12, 0.15, 0.20, 0.25, 0.30, 0.40, 0.48)


def clean_pairs(segs, tmin=0.07, tmax=0.62, min_len=0.25, ang_tol=0.01):
    """Väggar som par av parallella linjer. Varje linje är ytan på en vägg (väggen ligger på
    en sida om linjen). Par tilldelas i ordning standardtjocklekar (tunnast först) och ett par
    förkastas om någon av linjerna redan är vägg på motsatt sida, eller om andra parallella
    linjer ligger mellan (luftspalt mellan två väggar blir då inte en tjock vägg)."""
    segs = [g for g in segs if g.length >= 0.05]
    info = []
    for g in segs:
        (x1, y1), (x2, y2) = g.coords[0], g.coords[-1]
        L = g.length
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        if ux < -1e-9 or (abs(ux) < 1e-9 and uy < 0):
            ux, uy = -ux, -uy
        info.append((x1, y1, x2, y2, ux, uy))
    tree = STRtree(segs)
    cand = []
    for i, g in enumerate(segs):
        if g.length < min_len:
            continue
        x1, y1, x2, y2, ux, uy = info[i]
        nx, ny = -uy, ux
        for j in tree.query(g.buffer(tmax + 0.01)):
            if j == i or segs[j].length < min_len:
                continue
            p1, q1, p2, q2, vx, vy = info[j]
            if abs(ux * vy - uy * vx) > ang_tol:
                continue
            d = (p1 - x1) * nx + (q1 - y1) * ny
            if not (tmin <= d <= tmax):   # bara j på positiva sidan -> varje par en gång
                continue
            ta = sorted([0, (x2 - x1) * ux + (y2 - y1) * uy])
            tb = sorted([(p1 - x1) * ux + (q1 - y1) * uy, (p2 - x1) * ux + (q2 - y1) * uy])
            lo, hi = max(ta[0], tb[0]), min(ta[1], tb[1])
            if hi - lo < min_len:
                continue
            cx, cy = x1 + nx * d / 2, y1 + ny * d / 2
            cl = LineString([(cx + ux * lo, cy + uy * lo), (cx + ux * hi, cy + uy * hi)])
            std = min(STD_T, key=lambda s_: abs(s_ - d))
            pri = (0 if abs(std - d) < 0.015 else 1, d)
            cand.append((pri, i, j, d, cl))
    cand.sort(key=lambda c: c[0])
    side = {}   # seg -> +1/-1 (väggens sida relativt normalen)
    out = []
    for pri, i, j, d, cl in cand:
        # i har väggen på +n-sidan, j har väggen på -n-sidan
        if side.get(i, 1) != 1 or side.get(j, -1) != -1:
            continue
        inner = substring(cl, 0.03, cl.length - 0.03).buffer(max(d / 2 - 0.02, 0.005), cap_style=2)
        a0 = _ang(cl)
        bad = False
        for k in tree.query(inner):
            if k in (i, j):
                continue
            dd = abs((_ang(segs[k]) - a0 + math.pi / 2) % math.pi - math.pi / 2)
            if dd > 0.2:
                continue
            h = segs[k].intersection(inner)
            if not h.is_empty and h.length > 0.04:
                bad = True
                break
        if bad:
            continue
        side[i], side[j] = 1, -1
        out.append((cl, d, cl.buffer(d / 2, cap_style=2)))
    return out


def merge_walls(walls, gap):
    """Slå ihop kolinjära väggbitar; luckor <= gap blir öppningar (dörrar) i väggen.
    Returnerar [(linje, tjocklek, [(offset, bredd)])]."""
    groups = []
    for cl, t, _ in walls:
        (x1, y1), (x2, y2) = cl.coords
        L = cl.length
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        if ux < -1e-9 or (abs(ux) < 1e-9 and uy < 0):
            ux, uy = -ux, -uy
        ang = math.atan2(uy, ux)
        off = -uy * x1 + ux * y1
        a, b = sorted([ux * x1 + uy * y1, ux * x2 + uy * y2])
        groups.append(dict(ang=ang, off=off, ux=ux, uy=uy, t=t, ivs=[(a, b)]))
    groups.sort(key=lambda g: (round(g['ang'], 2), round(g['off'], 1), g['ivs'][0][0]))
    merged = []
    for g in groups:
        for m in merged:
            if abs(m['ang'] - g['ang']) < 0.012 and abs(m['off'] - g['off']) < 0.06 and abs(m['t'] - g['t']) < 0.06:
                a, b = g['ivs'][0]
                lo, hi = min(i[0] for i in m['ivs']), max(i[1] for i in m['ivs'])
                if a <= hi + gap and b >= lo - gap:
                    m['ivs'].append((a, b))
                    break
        else:
            merged.append(dict(g, ivs=list(g['ivs'])))
    out = []
    for m in merged:
        ivs = sorted(m['ivs'])
        lo, hi = ivs[0][0], max(i[1] for i in ivs)
        ops, cur = [], ivs[0][1]
        for a, b in ivs[1:]:
            if a > cur + 0.05:
                ops.append((cur - lo, a - cur))
            cur = max(cur, b)
        ux, uy = m['ux'], m['uy']
        nx, ny = -uy, ux
        p = (ux * lo + nx * m['off'], uy * lo + ny * m['off'])
        q = (ux * hi + nx * m['off'], uy * hi + ny * m['off'])
        out.append((LineString([p, q]), m['t'], ops))
    return out


class Plan:
    """En planritning (PDF-blad) tolkad."""

    def __init__(self, pdf, pcfg, A):
        self.p = pcfg
        self.name = pcfg['namn']
        self.sheet = RevitSheet(pdf, pcfg['sida'])
        s = self.sheet
        clip = box(*pcfg['ram']) if pcfg.get('ram') else None
        self.segs = [g for g in s.segments(widths=(0.99,)) if clip is None or g.within(clip)]
        segs = self.segs
        # kontur
        r = A.get('kontur_stangning', 1.8)
        u = unary_union([g.buffer(r, cap_style=3, join_style=2) for g in segs])
        polys = [Polygon(g.exterior).buffer(-r, join_style=2) for g in getattr(u, 'geoms', [u])]
        polys = [q for q in polys if q.area > A.get('kontur_min_area', 40)]
        outl = unary_union(polys).buffer(0.05, join_style=2).buffer(-0.05, join_style=2).simplify(A.get('kontur_forenkla', 0.12))
        for ex in pcfg.get('kontur_minus', []):
            outl = outl.difference(Polygon(ex))
        for ad in pcfg.get('kontur_plus', []):
            outl = outl.union(Polygon(ad))
        self.outline = outl
        W = clean_pairs(segs)
        self.ext_pieces = [r for cl, t, r in W if 0.38 <= t <= 0.58]
        band = unary_union([e.buffer(0.65) for e in self._edges()]) if not outl.is_empty else Polygon()
        conc = [(cl, t, r) for cl, t, r in W if A['betong_tmin'] <= t <= A['betong_tmax']]
        conc = [w for w in conc if not w[0].within(band)]
        self.conc_raw = conc
        merged = merge_walls(conc, A.get('dorr_max', 1.4))
        self.walls = [(l, t, ops) for l, t, ops in merged if l.length >= A.get('innervagg_min_langd', 0.9)]
        self.light = [(cl, t, r) for cl, t, r in W if t < A['betong_tmin']]
        self.columns = []
        for c in pcfg.get('pelare', []):
            self.columns.append(Point(c))

    def _edges(self):
        out = []
        for g in as_polys(self.outline):
            for ring in [g.exterior] + list(g.interiors):
                cc = list(ring.coords)
                for a, b in zip(cc, cc[1:]):
                    if math.dist(a, b) > 0.05:
                        out.append(LineString([a, b]))
        return out

    def bearing(self, A, close=0.7, extra=()):
        """Bärande geometri på planet (för bjälklaget ovanför). Väggändar som slutar nära
        ett annat stöd (dörr/korridoröppning, schaktvägg) förlängs dit så att fälten sluts."""
        ring = unary_union([LineString(list(p.exterior.coords)).buffer(A['yttervagg_bredd'] / 2, cap_style=2, join_style=2)
                            for p in as_polys(self.outline.buffer(-A['yttervagg_bredd'] / 2, join_style=2))])
        rects = [l.buffer(t / 2 + 0.01, cap_style=2) for l, t, ops in self.walls] + list(extra)
        allsup = unary_union([ring] + rects)
        ext = []
        reach = A.get('vagg_forlang', 1.7)
        for l, t, ops in self.walls:
            L = l.length
            (x1, y1), (x2, y2) = l.coords[0], l.coords[-1]
            ux, uy = (x2 - x1) / L, (y2 - y1) / L
            for (px, py), sx in (((x1, y1), -1), ((x2, y2), 1)):
                ray = LineString([(px + sx * ux * 0.12, py + sx * uy * 0.12), (px + sx * ux * reach, py + sx * uy * reach)])
                own = l.buffer(t / 2 + 0.02, cap_style=2)
                h = ray.intersection(allsup.difference(own))
                if h.is_empty:
                    continue
                d = min(Point(px, py).distance(Point(c)) for g in getattr(h, 'geoms', [h]) for c in g.coords)
                if d > 0.05:
                    ext.append(LineString([(px, py), (px + sx * ux * (d + 0.05), py + sx * uy * (d + 0.05))]).buffer(t / 2, cap_style=2))
        return unary_union([allsup] + ext)


class ModelRevit:
    def __init__(self, config_path):
        self.cfg_path = config_path
        self.cfg = json.load(open(config_path))
        cfg = self.cfg
        self.base = os.path.normpath(os.path.join(os.path.dirname(config_path), cfg['underlag_dir']))
        self.A = cfg['antaganden']
        pdf = os.path.join(self.base, cfg['planblad'])
        self.plans = [Plan(pdf, p, self.A) for p in cfg['plan']]
        self.P = {p.name: p for p in self.plans}
        self.elements, self.notes = [], []
        self._n = collections.Counter()
        self.plank_records = []
        self.ifc = None
        if cfg.get('ifc'):
            self._load_ifc()

    # ------------------------------------------------------------------ hjälp
    def nid(self, prefix):
        self._n[prefix] += 1
        return f'{prefix}{self._n[prefix]:03d}'

    def storeys(self):
        return [(p.name, p.p['golv'], p.p['hojd'], p) for p in self.plans]

    def _load_ifc(self):
        from . import ifcarkitekt as ia
        c = self.cfg['ifc']
        D = ia.read(os.path.join(self.base, c['fil']), c.get('cache'))
        ang, dx, dy = c['transform']  # PDF -> IFC: rotera ang (grader) kring origo, flytta dx, dy

        def to_pdf(x, y):
            x, y = x - dx, y - dy
            a = math.radians(-ang)
            return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        self.to_pdf = to_pdf
        ops = []
        for e in D['elements']:
            if e['cls'] in ('IfcWindow', 'IfcDoor'):
                v = e['v']
                cx, cy = to_pdf(v[:, 0].mean(), v[:, 1].mean())
                ops.append(dict(cls=e['cls'], x=cx, y=cy, z0=float(v[:, 2].min()), z1=float(v[:, 2].max()), type=e['type']))
        self.ifc = dict(D=D, ops=ops)
        # typiska öppningar per plan ur IFC
        self.op_stats = {}
        for p in self.plans:
            z = p.p['golv']
            ws = [(o['z0'] - z, o['z1'] - o['z0']) for o in ops if o['cls'] == 'IfcWindow' and z - 0.1 <= o['z0'] < z + p.p['hojd'] - 0.5]
            ds = [(o['z0'] - z, o['z1'] - o['z0']) for o in ops if o['cls'] == 'IfcDoor' and z - 0.4 <= o['z0'] < z + 0.5]
            self.op_stats[p.name] = dict(
                fonster=(round(statistics.median([w[0] for w in ws]), 2), round(statistics.median([w[1] for w in ws]), 2)) if ws else None,
                dorr=(0.0, round(statistics.median([d[1] for d in ds]), 2)) if ds else None, n_f=len(ws), n_d=len(ds))

    def opening_height(self, plan, pt, facade=True):
        """(bröstning, höjd) för en öppning: närmaste IFC-fönster/dörr på våningen, annars typvärde."""
        z = plan.p['golv']
        best = None
        if self.ifc:
            for o in self.ifc['ops']:
                if not (z - 0.4 <= o['z0'] < z + plan.p['hojd'] - 0.5):
                    continue
                d = math.hypot(o['x'] - pt.x, o['y'] - pt.y)
                if d < 1.0 and (best is None or d < best[0]):
                    best = (d, o)
        if best:
            o = best[1]
            return max(0.0, round(o['z0'] - z, 2)), round(o['z1'] - o['z0'], 2), 'IFC'
        if plan.p.get('oppning'):
            return plan.p['oppning'][0], plan.p['oppning'][1], 'config'
        st = getattr(self, 'op_stats', {}).get(plan.name, {})
        if facade and st.get('fonster'):
            return st['fonster'][0], st['fonster'][1], 'typ'
        return 0.0, self.A.get('dorrhojd', 2.1), 'typ'

    # ------------------------------------------------------------------ väggar
    def build_walls(self):
        A = self.A
        for p in self.plans:
            z, H = p.p['golv'], p.p['hojd']
            t_sl = A['bjalklag_tjocklek']
            typ = p.p['yttervagg']
            if typ:
                self._facade(p, z, H, typ)
            for l, t, ops in p.walls:
                if p.p.get('innervagg_ej', False):
                    continue
                h = H - t_sl
                L = l.length
                jp = plan_joints(L, A['element_max_langd_innervagg'], [], [(a, a + w) for a, w in ops], margin=0.2) \
                    if L > A['element_max_langd_innervagg'] else [0.0, L]
                for a, b in zip(jp, jp[1:]):
                    seg = substring(l, a, b)
                    so = []
                    for oa, ow in ops:
                        lo, hi = max(oa, a), min(oa + ow, b)
                        if hi - lo > 0.3:
                            so.append((lo - a, hi - lo, 0.0, min(A.get('dorrhojd', 2.1), h - 0.2)))
                    ar = (b - a) * h
                    an = ar - sum(w * hh for _, w, _, hh in so)
                    tb = round(t, 2)
                    kat_typ = f'Gråvägg {int(round(tb * 1000 / 50) * 50)}'
                    if p.p['typ'] == 'kallare':
                        kat_typ += ' (källare)'
                    el = Element(self.nid('IV'), 'Innervägg', kat_typ, p.name, 'Hus B', z, b - a, tb, h, ar, an, an * tb,
                                 f'{len(so)} dörröppningar' if so else '', seg)
                    el.openings = so
                    self.elements.append(el)

    def _facade(self, p, z, H, typ):
        A = self.A
        maxl = A['element_max_langd_yttervagg']
        margin = A.get('skarv_avstand_oppning', 0.3)
        tw = A['yttervagg_bredd']
        solid = [g for g in p.ext_pieces] + [s.buffer(0.01) for s in p.segs]
        for poly in as_polys(p.outline):
            ring = poly.exterior.simplify(0.05)
            cc = list(ring.coords)
            if ring.is_ccw:
                cc = cc[::-1]
            edges = [LineString([a, b]) for a, b in zip(cc, cc[1:]) if math.dist(a, b) > 0.05]
            n = len(edges)
            info = []
            for e in edges:
                cov = intervals_on(e, solid, band=0.55, min_w=0.02, merge_gap=0.05)
                gaps, pos = [], 0.0
                for a, b in cov:
                    if a - pos >= A.get('oppning_min', 0.45):
                        gaps.append((pos, a))
                    pos = max(pos, b)
                if e.length - pos >= A.get('oppning_min', 0.45):
                    gaps.append((pos, e.length))
                if typ.startswith('Källar'):
                    gaps = []
                cuts = []
                for l, t, ops in p.walls:
                    for pt in (Point(l.coords[0]), Point(l.coords[-1])):
                        if pt.distance(e) < tw + 0.3:
                            cuts.append(e.project(pt))
                info.append((e, e.length, gaps, cuts))

            def turn(i):
                a1, a2 = _ang(edges[i - 1]), _ang(edges[i])
                return abs((a2 - a1 + math.pi) % (2 * math.pi) - math.pi)
            brk = [i for i in range(n) if turn(i) > math.radians(20)
                   and not any(b > info[i - 1][1] - margin for a, b in info[i - 1][2])
                   and not any(a < margin for a, b in info[i][2])]
            if not brk:
                brk = [max(range(n), key=turn)]
            for k, s0 in enumerate(brk):
                s1 = brk[(k + 1) % len(brk)]
                idx, i = [], s0
                while True:
                    idx.append(i)
                    i = (i + 1) % n
                    if i == s1:
                        break
                offs, o = [], 0.0
                for i in idx:
                    offs.append(o)
                    o += info[i][1]
                Lc = o
                ops_c = sorted([(a + off, b + off) for i, off in zip(idx, offs) for a, b in info[i][2]])
                cuts_c = [d + off for i, off in zip(idx, offs) for d in info[i][3]]
                jp = plan_joints(Lc, maxl, cuts_c, ops_c, margin=margin, prefer_long=True) if Lc > maxl else [0.0, Lc]
                for a, bb in zip(jp, jp[1:]):
                    subs = []
                    for i, off in zip(idx, offs):
                        e, L = info[i][0], info[i][1]
                        lo, hi = max(a, off), min(bb, off + L)
                        if hi - lo > 0.02:
                            subs.append((substring(e, lo - off, hi - off), lo))
                    if not subs:
                        continue
                    seg_ops, oarea = [], 0.0
                    for sg, s_lo in subs:
                        so = []
                        for oa, ob in ops_c:
                            lo, hi = max(oa, s_lo), min(ob, s_lo + sg.length)
                            if hi - lo < 0.3:
                                continue
                            mid = sg.interpolate((lo + hi) / 2 - s_lo)
                            sill, oh, src = self.opening_height(p, mid)
                            oh = min(oh, H - sill - 0.25)
                            so.append((lo - s_lo, hi - lo, sill, oh))
                            oarea += (hi - lo) * oh
                        seg_ops.append(so)
                    # elementlinje = mitt i ritad vägg (förskjuten inåt från fasadliv)
                    k = max(range(len(subs)), key=lambda j: subs[j][0].length)

                    def inward(sg):
                        return sg.parallel_offset(tw / 2, 'right') if False else _offset(sg, tw / 2, poly)
                    main = inward(subs[k][0])
                    ar = (bb - a) * H
                    an = max(ar - oarea, 0.1 * ar)
                    tb = A['betong_' + typ.split()[0].lower()] if ('betong_' + typ.split()[0].lower()) in A else 0.15
                    nop = sum(len(x) for x in seg_ops)
                    el = Element(self.nid('YV'), 'Yttervägg', typ, p.name, 'Hus B', z, bb - a, tw, H, ar, an, an * tb,
                                 f'{nop} öppningar, {oarea:.1f} m²' + (' (hörnelement)' if len(subs) > 1 else ''), main)
                    el.openings = seg_ops[k]
                    el.extra_segs = [inward(sg) for j, (sg, _) in enumerate(subs) if j != k]
                    el.extra_openings = [so for j, so in enumerate(seg_ops) if j != k]
                    self.elements.append(el)

    # ------------------------------------------------------------------ bjälklag
    def build_slabs(self):
        A = self.A
        for lv in self.cfg['bjalklag']:
            name, z_top, under = lv['namn'], lv['z'], lv.get('under')
            t = lv.get('tjocklek', A['bjalklag_tjocklek'])
            poly = unary_union([self.P[n].outline for n in lv['kontur_av']])
            for ex in lv.get('minus', []):
                poly = poly.difference(Polygon(ex))
            for n in lv.get('minus_av', []):
                poly = poly.difference(self.P[n].outline)
            poly = unary_union([q for q in as_polys(poly) if q.area > 1.0])
            for ad in lv.get('plus', []):
                poly = poly.union(Polygon(ad))
            holes = [Polygon(h['poly']) for h in self.cfg.get('schakt', []) if name in h['bjalklag']]
            slab = poly.difference(unary_union(holes)) if holes else poly
            sup = self.P[under].bearing(A) if under else Polygon()
            beams = [e.geom.buffer(e.bredd / 2, cap_style=2) for e in self.elements if e.kategori == 'Balk' and e.plan == f'{under} (under bjälklag {name.split()[-1]})']
            if beams:
                sup = unary_union([sup] + beams)
            self._slab(name, z_top - t, t, slab, sup, holes, lv)

    def _slab(self, plan, z, t, slab, sup, holes, lv):
        A = self.A
        close = A.get('dorrhal_slut_bjalklag', 0.7)
        fields = as_polys(slab.difference(sup.buffer(close / 2, join_style=2).buffer(-close / 2 + 0.05, join_style=2)))
        if lv.get('typ') == 'platsgjuten':
            fields = []
            ar = slab.area
            el = Element(self.nid('PG'), 'Bjälklag', lv.get('beskr', 'Platsgjutet'), plan, 'Hus B', z, 0, t, t, ar, ar, ar * t,
                         lv.get('anm', ''), slab)
            self.elements.append(el)
            return
        hole_zone = unary_union([h.buffer(A.get('rd_zon', 1.6), join_style=2) for h in holes]) if holes else Polygon()
        pb_area, hdf_area = [], []
        grid = self.cfg.get('husriktningar', [0.0])
        if lv.get('under') and not lv.get('tvinga'):
            fields = self._split_fields(fields, lv, z)
        self.__dict__.setdefault('debug_fields', {})[plan] = (fields, sup)
        for f in sorted(fields, key=lambda g: (-g.centroid.y, g.centroid.x)):
            if f.area < 0.3:
                continue
            fr = f.buffer(-0.02).buffer(0.02)
            kind = None
            if not hole_zone.is_empty and fr.intersects(hole_zone) and fr.area <= A.get('rd_max_falt', 30):
                kind = 'RD'
            # spannriktning: husriktningar (tvärs/längs) -> kortast spann, men tvärs huskroppen föredras
            cands = []
            for g in grid:
                for a in (math.radians(g), math.radians(g) + math.pi / 2):
                    cands.append((a, chord_span(fr, a, q=95)))
            pref = [c for c in cands if any(abs(((c[0] - math.radians(g + 90)) + math.pi / 2) % math.pi - math.pi / 2) < 0.05 for g in grid)]
            best = min(cands, key=lambda c: c[1])
            if A.get('spann_tvars_huskropp') and pref:
                pb = min(pref, key=lambda c: c[1])
                if pb[1] <= A['plattbarlag_max_spann']:
                    best = pb
            ang, span = best
            if kind is None:
                kind = 'PB' if span <= A['plattbarlag_max_spann'] else ('HDF' if span <= A['hdf_max_spann'] else 'HDF*')
            if lv.get('tvinga'):
                kind = lv['tvinga'] if kind != 'RD' else kind
            if kind != 'RD' and rect_dims(fr.minimum_rotated_rectangle)[0] < A.get('passbit_min', 1.2) - 0.05:
                ar = fr.area
                self.elements.append(Element(self.nid('IG'), 'Bjälklag', f'Platsgjuten igjutning {int(t * 1000)}', plan, 'Hus B', z, 0, 0, t,
                                             ar, ar, ar * t, 'smalt fält < passbit min, gjuts på plats', fr))
                continue
            if kind == 'RD':
                ar = fr.area
                el = Element(self.nid('RD'), 'RD', f'RD massiv {int(A["rd_tjocklek"] * 1000)}', plan, 'Hus B', z, span, 0, t,
                             ar, ar, ar * t, 'massiv prefabplatta vid trapphus/hiss', fr)
                self.elements.append(el)
                continue
            self.__dict__.setdefault('debug_kind', []).append((plan, fr, kind, round(math.degrees(ang)), round(span, 2)))
            cores = self._cores(lv)
            pbmax, hdfmax = A['plattbarlag_max_spann'], A['hdf_max_spann']

            def choose(L, force=lv.get('tvinga')):
                if force != 'HDF' and L <= pbmax + 0.1:
                    return 'PB', A['plattbarlag_bredd'], A.get('passbit_min', 1.2), A['plattbarlag_max_langd']
                return ('HDF' if L <= hdfmax + 0.3 else 'HDF*'), 1.2, A.get('hdf_passbit_min', 0.6), hdfmax + 2

            pcs, cover, rest = lay_rect_planks(fr, ang, choose)
            self._igjut(plan, z, t, rest)
            for typ, g, w, L in pcs:
                for g2, w2, L2 in cut_at_walls([(g, w, L)], cores, ang):
                    if typ == 'PB':
                        el = Element(self.nid('PB'), 'Plattbärlag', 'Plattbärlag 50' + (' passbit' if w2 < A['plattbarlag_bredd'] - 0.05 else ''), plan, 'Hus B', z,
                                     L2, w2, 0.05, g2.area, g2.area, g2.area * 0.05, f'spann {L2:.2f} m', g2)
                    else:
                        th = A['hdf_tjocklek']
                        el = Element(self.nid('HD'), 'HDF', f'HDF {int(th * 1000)}' + (' passbit' if w2 < 1.15 else ''), plan, 'Hus B', z,
                                     L2, w2, th, g2.area, g2.area, g2.area * th * 0.55,
                                     'spann > plattbärlag' + (' (kräver mellanbalk/kontroll)' if typ == 'HDF*' else ''), g2)
                    self.elements.append(el)
            if 'PB' in cover:
                pb_area.append(cover['PB'])
            hd = [v for k, v in cover.items() if k.startswith('HDF')]
            if hd:
                hdf_area.append(unary_union(hd))
        # pågjutning över plattbärlag och HDF
        if pb_area:
            u = unary_union(pb_area)
            tp = t - 0.05
            self.elements.append(Element(self.nid('PG'), 'Pågjutning', f'Pågjutning {int(round(tp * 1000))} på plattbärlag', plan, 'Hus B',
                                         z + 0.05, 0, 0, tp, u.area, u.area, u.area * tp, '', u))
        if hdf_area:
            u = unary_union(hdf_area)
            self.elements.append(Element(self.nid('PG'), 'Pågjutning', 'Pågjutning 50 på HDF', plan, 'Hus B',
                                         z + A['hdf_tjocklek'], 0, 0, 0.05, u.area, u.area, u.area * 0.05, '', u))

    def _igjut(self, plan, z, t, rest):
        for q in rest:
            ar = q.area
            self.elements.append(Element(self.nid('IG'), 'Bjälklag', f'Platsgjuten igjutning {int(t * 1000)}', plan, 'Hus B', z, 0, 0, t,
                                         ar, ar, ar * t, 'rest som inte ryms i hela plattor/passbit, gjuts på plats', q))

    def _cores(self, lv):
        """Väggkärnor i våningen under (för kontrollen att ingen platta spänner över en vägg)."""
        u = lv.get('under')
        if not u:
            return Polygon()
        key = ('cores', u)
        if key not in self.__dict__.setdefault('_cache', {}):
            P = self.P[u]
            self._cache[key] = unary_union([l.buffer(max(t / 2 - 0.04, 0.03), cap_style=2) for l, t, o in P.walls])
        return self._cache[key]

    def _span(self, f):
        grid = self.cfg.get('husriktningar', [0.0])
        return min(chord_span(f, a, q=95) for g in grid for a in (math.radians(g), math.radians(g) + math.pi / 2))

    def _split_fields(self, fields, lv, z):
        """Fält med för långt spann delas med bjälklagsbalkar i förlängningen av bärande väggar
        (t.ex. korridorväggar som fortsätter som balk genom allmänna ytor)."""
        from shapely.ops import split
        A = self.A
        under = self.P[lv['under']]
        maxs = A.get('delning_over_spann', A['hdf_max_spann'])
        rays = []
        for l, t, ops in under.walls:
            L = l.length
            (x1, y1), (x2, y2) = l.coords[0], l.coords[-1]
            ux, uy = (x2 - x1) / L, (y2 - y1) / L
            for (px, py), sx in (((x1, y1), -1), ((x2, y2), 1)):
                rays.append(LineString([(px, py), (px + sx * ux * 40, py + sx * uy * 40)]))
        out, queue = [], [(f, 0) for f in fields]
        used = []
        while queue:
            f, d = queue.pop()
            if f.area < 4 or self._span(f) <= maxs or d >= 8:
                out.append(f)
                continue
            best = None
            for r in rays:
                if r.coords[0] and Point(r.coords[0]).distance(f) > 0.5:
                    continue
                h = r.intersection(f.buffer(0.01))
                segs_ = [g for g in getattr(h, 'geoms', [h]) if g.geom_type == 'LineString' and g.length > 1.0]
                if not segs_:
                    continue
                seg = min(segs_, key=lambda g: Point(r.coords[0]).distance(g))
                if Point(r.coords[0]).distance(seg) > 0.6:
                    continue
                (a1, b1), (a2, b2) = seg.coords[0], seg.coords[-1]
                Ls = seg.length
                e = LineString([(a1 - (a2 - a1) / Ls * 0.3, b1 - (b2 - b1) / Ls * 0.3), (a2 + (a2 - a1) / Ls * 0.3, b2 + (b2 - b1) / Ls * 0.3)])
                parts = [q for q in split(f, e).geoms if q.area > 0.5]
                if len(parts) < 2 or min(q.area for q in parts) < 3:
                    continue
                bad = sum(q.area for q in parts if self._span(q) > maxs)
                key = (bad, seg.length)
                if best is None or key < best[0]:
                    best = (key, seg, parts)
            if best is None or best[0][0] > f.area - 2.0:
                out.append(f)
                continue
            _, seg, parts = best
            used.append(seg)
            for q in parts:
                queue.append((q, d + 1))
        # balkar
        sup_below = under.bearing(A).buffer(0.25)
        for seg in used:
            L = seg.length
            n = max(1, math.ceil(L / A['balk_max_spann'] - 1e-6))
            typ = A.get('bjalklagsbalk', 'RB 400x500')
            bw, bh = [float(x) / 1000 for x in typ.split()[-1].split('x')]
            el = Element(self.nid('RB'), 'Balk', typ, f"{lv['under']} (under bjälklag {lv['namn'].split()[-1]})", 'Hus B', z - bh + 0.05,
                         L, bw, bh, 0, 0, L * bw * bh, 'bjälklagsbalk i förlängning av bärande vägg (långt spann)', seg)
            self.elements.append(el)
            for k in range(n + 1):
                pt = seg.interpolate(L * k / n)
                if pt.buffer(0.1).intersects(sup_below.buffer(-0.2)):
                    continue
                if any(e.kategori == 'Pelare' and e.geom.distance(pt) < 0.6 for e in self.elements):
                    continue
                dn = under
                h = dn.p['hojd'] - A['bjalklag_tjocklek'] - bh
                d_ = A['pelare_dim']
                self.elements.append(Element(self.nid('RP'), 'Pelare', f'RP {int(d_ * 1000)}x{int(d_ * 1000)}', dn.name, 'Hus B',
                                             dn.p['golv'], h, d_, h, 0, 0, d_ * d_ * h, 'tillagd (stöd bjälklagsbalk)', pt))
        return out

    # ------------------------------------------------------------------ överföring
    def build_transfer(self):
        A = self.A
        tr = self.cfg.get('overforing')
        if not tr:
            return
        up, dn = self.P[tr['ovan']], self.P[tr['under']]
        sup = dn.bearing(A).buffer(A.get('stod_tolerans', 0.3))
        cols = [Point(c) for c in tr.get('ritade_pelare', [])]
        z_slab = up.p['golv'] - A['bjalklag_tjocklek']
        plan_name = f"{dn.name} (under bjälklag {up.name.split()[-1]})"
        beams = []
        for l, t, ops in up.walls:
            if l.length < A.get('huvudlinje_min_langd', 1.5):
                continue
            free = l.difference(sup)
            for part in getattr(free, 'geoms', [free]):
                if part.is_empty or part.length < A.get('balk_min_langd', 0.8):
                    continue
                beams.append(part)
        # slå ihop kolinjära delar
        mb = merge_walls([(b, 0.2, None) for b in beams], gap=0.6)
        for line, _, _ in mb:
            L = line.length
            # förläng in på stöd
            ux, uy = (line.coords[-1][0] - line.coords[0][0]) / L, (line.coords[-1][1] - line.coords[0][1]) / L
            ext = A.get('balk_upplag', 0.2)
            line = LineString([(line.coords[0][0] - ux * ext, line.coords[0][1] - uy * ext),
                               (line.coords[-1][0] + ux * ext, line.coords[-1][1] + uy * ext)])
            L = line.length
            # stödpunkter: ändar på vägg? annars pelare. Mellanpelare så att spann <= max.
            pts = []
            for d in (0.0, L):
                pt = line.interpolate(d)
                if not pt.buffer(0.05).intersects(sup.buffer(-0.25)):
                    pts.append(d)
            # ritade pelare nära linjen
            near = sorted(line.project(c) for c in cols if c.distance(line) < 0.8)
            spans = sorted(set([0.0, L] + near))
            sup_pts = [0.0] + [d for d in near if 0.5 < d < L - 0.5] + [L]
            # dela långa spann
            final = [sup_pts[0]]
            for a, b in zip(sup_pts, sup_pts[1:]):
                n = math.ceil((b - a) / A['balk_max_spann'] - 1e-6)
                for k in range(1, n):
                    final.append(a + (b - a) * k / n)
                final.append(b)
            maxspan = max(b - a for a, b in zip(final, final[1:]))
            typ = A['balk_tung'] if maxspan > A['balk_tung_over_spann'] else A['balk_latt']
            bw, bh = [float(x) / 1000 for x in typ.split()[-1].split('x')]
            el = Element(self.nid('RB'), 'Balk', typ, plan_name, 'Hus B', z_slab - bh, L, bw, bh, 0, 0, L * bw * bh,
                         f'bär betongvägg plan {up.name.split()[-1]}; max spann {maxspan:.1f} m', line)
            self.elements.append(el)
            for d in final:
                pt = line.interpolate(d)
                on_wall = pt.buffer(0.1).intersects(sup.buffer(-0.25))
                if on_wall:
                    continue
                if any(e.kategori == 'Pelare' and e.geom.distance(pt) < 0.6 for e in self.elements):
                    continue
                ritad = any(c.distance(pt) < 0.8 for c in cols)
                h = dn.p['hojd'] - A['bjalklag_tjocklek'] - bh
                d_ = A['pelare_dim']
                self.elements.append(Element(self.nid('RP'), 'Pelare', f'RP {int(d_ * 1000)}x{int(d_ * 1000)}', dn.name, 'Hus B',
                                             dn.p['golv'], h, d_, h, 0, 0, d_ * d_ * h,
                                             'ritad i A-plan' if ritad else 'tillagd (balkstöd)', pt))

    def build_balconies(self):
        A = self.A
        for b in self.cfg.get('balkonger', []):
            g = Polygon(b['poly'])
            for plan in b['plan']:
                p = self.P[plan]
                ar = g.area
                w, l = rect_dims(g)
                self.elements.append(Element(self.nid('BK'), 'Balkong', f'Balkongplatta {int(A["balkong_tjocklek"] * 1000)}', plan, 'Hus B',
                                             p.p['golv'] - A['balkong_tjocklek'], l, w, A['balkong_tjocklek'], ar, ar,
                                             ar * A['balkong_tjocklek'], b.get('anm', ''), g))

    def run(self):
        self.build_walls()
        self.build_transfer()
        self.build_slabs()
        self.build_balconies()
        return self


def rect_runs(field, ang, tol=0.3, step=0.05):
    """Delar fältet i raka rektanglar (i roterad ram: band i y, längd i x = spannet).
    Kordor med samma ändar (inom tol) bildar en körning -> en rektangel med median-ändar."""
    import numpy as np
    from .model_v4 import _chords
    c = field.centroid
    f = _rot(field, ang, c)
    x0, y0, x1, y1 = f.bounds
    runs, open_ = [], []
    for y in np.arange(y0 + step / 2, y1, step):
        ch = _chords(f, y)
        nxt = []
        for lo, hi in ch:
            m = None
            for r in open_:
                if abs(r['lo0'] - lo) < tol and abs(r['hi0'] - hi) < tol and r not in nxt:
                    m = r
                    break
            if m is None:
                m = {'lo0': lo, 'hi0': hi, 'ys': [], 'lo': [], 'hi': []}
                runs.append(m)
            m['ys'].append(y); m['lo'].append(lo); m['hi'].append(hi)
            nxt.append(m)
        open_ = nxt
    out = []
    for r in runs:
        ya, yb = r['ys'][0] - step / 2, r['ys'][-1] + step / 2
        out.append([ya, yb, float(np.median(r['lo'])), float(np.median(r['hi']))])
    return out, c


def merge_narrow(rects, min_w, end_tol=0.6):
    """Smala körningar (< min_w) slås ihop med en angränsande körning med nästan samma ändar."""
    rects = sorted(rects, key=lambda r: r[0])
    changed = True
    while changed:
        changed = False
        for i, r in enumerate(rects):
            if r[1] - r[0] >= min_w - 0.02:
                continue
            best = None
            for j, q in enumerate(rects):
                if j == i:
                    continue
                touch = abs(q[1] - r[0]) < 0.06 or abs(r[1] - q[0]) < 0.06
                d = max(abs(q[2] - r[2]), abs(q[3] - r[3]))
                if touch and d < end_tol and (best is None or d < best[0]):
                    best = (d, j)
            if best:
                q = rects[best[1]]
                hq, hr = q[1] - q[0], r[1] - r[0]
                lo = (q[2] * hq + r[2] * hr) / (hq + hr)
                hi = (q[3] * hq + r[3] * hr) / (hq + hr)
                rects[best[1]] = [min(q[0], r[0]), max(q[1], r[1]), lo, hi]
                rects.pop(i)
                changed = True
                break
    return rects


def lay_rect_planks(field, ang, choose, bear=0.1):
    """Raka rektangulära element: fältet delas i rektanglar (körningar med samma spann), och
    varje rektangel får sin elementtyp efter sitt eget spann: choose(L) -> (typ, W, min_rest, Lmax).
    Varje rektangel läggs med hela bredder W + högst en passbit >= min_rest.
    Det som inte ryms (smala remsor) returneras som igjutning. Returnerar ([(typ, g, w, L)], {typ: täckning}, rest)."""
    rects, c = rect_runs(field, ang)
    rects = merge_narrow(rects, 1.2)
    out, cover = [], collections.defaultdict(list)
    for ya, yb, lo, hi in rects:
        H = yb - ya
        typ, W, min_rest, Lmax = choose(hi - lo)
        if H < min_rest - 0.02 or hi - lo < 0.8:
            continue
        ws = strip_widths(H, W, min_rest=min_rest)
        L = hi - lo + 2 * bear
        k = math.ceil(L / Lmax) if Lmax and L > Lmax else 1
        y = ya
        for w in ws:
            for j in range(k):
                g = box(lo - bear + L * j / k, y, lo - bear + L * (j + 1) / k, y + w)
                out.append((typ, _unrot(g, ang, c), w, L / k))
            y += w
        cover[typ].append(_unrot(box(lo, ya, hi, yb), ang, c))
    allc = [g for v in cover.values() for g in v]
    rest = field.difference(unary_union(allc).buffer(0.03, join_style=2)) if allc else field
    rest = [q for q in as_polys(rest) if q.area > 0.3 and rect_dims(q.minimum_rotated_rectangle)[0] > 0.2]
    return out, {k: unary_union(v) for k, v in cover.items()}, rest


def lay_strips_min(field, ang, W, min_rest, Lmax=None, min_area=0.3):
    """Som model_v4.lay_strips men passbit >= min_rest (annars delas de två sista lika)."""
    from .model_v4 import median_rect, strip_widths
    c = field.centroid
    f = _rot(field, ang, c)
    x0, y0, x1, y1 = f.bounds
    fu = f.buffer(0.1, join_style=2)
    out, y = [], y0
    for w in strip_widths(y1 - y0, W, min_rest=min_rest):
        r = median_rect(fu, y, w)
        if r:
            lo, hi = r
            L = hi - lo
            k = math.ceil(L / Lmax) if Lmax and L > Lmax else 1
            for j in range(k):
                g = box(lo + L * j / k, y, lo + L * (j + 1) / k, y + w)
                if g.area >= min_area:
                    out.append((_unrot(g, ang, c), w, L / k))
        y += w
    return out


def cut_at_walls(pcs, cores, ang):
    """Ett bjälklagselement får aldrig spänna över en vägg: en platta som korsar en väggkärna
    delas där (vinkelrätt mot spannet), varje del får 0,1 m upplag på väggen."""
    if cores.is_empty:
        return pcs
    out = []
    for g, w, L in pcs:
        h = g.buffer(-0.12).intersection(cores)
        if h.is_empty or h.area < 0.02:
            out.append((g, w, L))
            continue
        c = g.centroid
        gr = _rot(g, ang, c)
        x0, y0, x1, y1 = gr.bounds
        cuts = []
        for q in as_polys(_rot(h, ang, c)):
            a, b, cc, d = q.bounds
            cuts.append((a, cc))
        cuts.sort()
        xs, cur = [], x0
        for a, b in cuts:
            if a - 0.1 > cur + 0.3:
                xs.append((cur, min(a + 0.1, x1)))
            cur = max(cur, b - 0.1)
        if x1 > cur + 0.3:
            xs.append((cur, x1))
        for a, b in xs:
            if b - a >= 0.6:
                out.append((_unrot(box(a, y0, b, y1), ang, c), w, b - a))
    return out


def _offset(seg, d, poly):
    """Förskjut segment d inåt i polygonen."""
    (x1, y1), (x2, y2) = seg.coords[0], seg.coords[-1]
    L = math.hypot(x2 - x1, y2 - y1)
    nx, ny = -(y2 - y1) / L, (x2 - x1) / L
    m = Point((x1 + x2) / 2 + nx * d, (y1 + y2) / 2 + ny * d)
    if not poly.contains(m):
        nx, ny = -nx, -ny
    return LineString([(x1 + nx * d, y1 + ny * d), (x2 + nx * d, y2 + ny * d)])

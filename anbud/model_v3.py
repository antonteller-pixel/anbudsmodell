"""Anbudsmodell v3: generella regler lärda av facit (Bergkristallen 2), byggd blint från PDF.

Skillnader mot v1/v2 (se projekt/<p>/jamforelse_facit.md):
  * Öppningar i fasad med verkliga mått: bredd ur fönsterlagret i planen (A-42D),
    höjd ur fasadritningarnas fönsterrutor (median), dörrhöjd där öppningen leder ut på balkong/loggia.
  * Elementskarvar i fasad där lägenhetsskiljande väggar möter fasaden, max typlängd, inga mini-element.
  * Gråväggar: dubbeldetekterade tjocka väggar tas bort, korta stumpar slås ihop.
  * Plattbärlag som enskilda element (2,4 m + passbitar), kortast spann, nettoarea (pågjutning separat).
  * Podiebjälklag: plattbärlag inom huskropparna, HDF 1,2 m över gården (spann > ~8 m).
  * Överföring plan 10 -> 11: bara huvudbärlinjer (långa, vertikalt genomgående väggar) får
    överföringsbalk 500x1000; kortare/ej genomgående väggar bärs av bjälklaget (linjelast).
    Fasadlinjer som står på entréplanets fasad bärs av sandwichelementen (väggbalk) – ingen balk.
    HDF-kanter utan stöd får FB-balk (L-balk 400/700). Pelare bara där balkände saknar stöd.
  * Små ritade pelare (≤ 320 mm) klassas som trä/stål enligt A, inte betong.
  * Loggior detekteras automatiskt och räknas som balkonger; hörnloggior får stålpelare.
"""
import math, collections, statistics
from shapely.geometry import LineString, Polygon, Point, box
from shapely.ops import unary_union, polygonize
from shapely import affinity

from . import pdfplan as pp
from .model import Model, Element, split_line, as_polys, plank_layout


# ------------------------------------------------------------------ hjälp

def intervals_on(edge, geoms, band=0.5, min_w=0.35, merge_gap=0.08):
    """Projicera geometrier nära en kant till intervall [a, b] längs kanten."""
    zone = edge.buffer(band, cap_style=2)
    ivs = []
    for g in geoms:
        if not g.intersects(zone):
            continue
        h = g.intersection(zone)
        if h.is_empty:
            continue
        cs = []
        for part in getattr(h, 'geoms', [h]):
            cs += list(part.coords) if part.geom_type in ('LineString', 'LinearRing') else \
                list(part.exterior.coords) if part.geom_type == 'Polygon' else []
        if not cs:
            continue
        ps = [edge.project(Point(c)) for c in cs]
        ivs.append([min(ps), max(ps)])
    ivs.sort()
    out = []
    for a, b in ivs:
        if out and a <= out[-1][1] + merge_gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out if b - a >= min_w]


def facade_opening_heights(sheets):
    """Typiska öppningshöjder ur fasadritningarnas fönsterrutor (bågar) och dörrar."""
    win, door = [], []
    for s in sheets:
        segs = [g for g in s.segments(r'A-----------18|0$', ('s',)) if 0.3 < g.length < 4]
        for f in pp.closed_faces(segs):
            x0, y0, x1, y1 = f.bounds
            w, h = x1 - x0, y1 - y0
            if f.area < 0.9 * w * h:
                continue
            if 0.45 <= w <= 0.8 and 1.0 <= h <= 2.0:
                win.append(h)
            elif 0.8 <= w <= 2.5 and 2.0 <= h <= 2.6:
                door.append(h)
    wh = statistics.median(win) + 0.3 if win else 1.7      # båge + karm/foder (~150 mm upp och ned)
    dh = statistics.median(door) if door else 2.3
    return round(wh, 2), round(dh, 2), len(win), len(door)


def chain_lines(lines, tol_ang=0.02, tol_off=0.1, gap=0.6):
    """Slå ihop kolinjära linjer (inkl. små luckor) till kedjor."""
    walls = [(l, 0.2, l.buffer(0.1)) for l in lines]
    return [l for l, t in pp.merge_centerlines(walls, off_tol=tol_off, gap=gap)]


# ------------------------------------------------------------------ modell

def plan_joints(L, maxl, cand, ops, margin=0.3, minlen=1.2, min_pier=0.8, prefer_long=False, long_gain=1.5):
    """Skarvlägen för ett väggelement-band med längd L.
    - så få skarvar som möjligt (längsta element <= maxl)
    - i första hand vid anslutande innervägg (cand), annars mitt i ett väggliv mellan öppningar
    - aldrig i eller närmare än margin från en öppning (fönster/dörr)."""
    def free(d):
        return all(not (a - margin < d < b + margin) for a, b in ops)
    cand = sorted(d for d in cand if free(d))
    sel, cur = [0.0], 0.0
    while L - cur > maxl:
        lo, hi = cur + minlen, cur + maxl
        ok = [d for d in cand if lo < d <= hi and L - d >= minlen]
        # fria lägen i väggliv (inte vid innervägg) – används om de ger klart längre element
        pier_pts = [d / 10 for d in range(int(lo * 10) + 1, int(hi * 10) + 1)
                    if free(d / 10) and L - d / 10 >= minlen] if prefer_long else []
        if ok and (not pier_pts or max(pier_pts) <= max(ok) + long_gain):
            cur = max(ok)
        elif pier_pts and prefer_long:
            cur = max(pier_pts)
        else:
            # väggliv (solida partier) mellan öppningarna inom intervallet
            edges = sorted([(a - margin, b + margin) for a, b in ops])
            piers, x = [], lo
            for a, b in edges:
                if a > x:
                    piers.append((x, min(a, hi)))
                x = max(x, b)
                if x >= hi:
                    break
            if x < hi:
                piers.append((x, hi))
            piers = [(a, b) for a, b in piers if b - a >= min_pier - 2 * margin and b > a]
            if piers:
                cur = (piers[-1][0] + piers[-1][1]) / 2
            else:
                # inget väggliv inom maxlängden: ta närmaste fria läge (kortare eller något längre element)
                fr = [d / 20 for d in range(int((cur + 0.6) * 20), int((cur + maxl + 2.0) * 20)) if free(d / 20)]
                fr = [d for d in fr if L - d >= minlen or d >= L]
                cur = min(fr, key=lambda d: abs(d - hi)) if fr else hi
        sel.append(cur)
    return sel + [L]


class ModelV3(Model):

    def __init__(self, config_path):
        super().__init__(config_path)
        A = self.A
        fs = [pp.Sheet(f'{self.base}/{b}', self.cfg.get('skala', 100)) for b in self.cfg.get('fasadblad', [])]
        if fs:
            wh, dh, nw, nd = facade_opening_heights(fs)
        else:
            wh, dh, nw, nd = A.get('oppningshojd_bostad', 1.7), 2.3, 0, 0
        self.win_h, self.door_h = wh, dh
        self.notes.append(f'Fönsterhöjd {wh} m (median av {nw} fönsterbågar + karm), dörrhöjd {dh} m ({nd} dörrar) ur fasadritningar.')
        self.loggias = {}
        self.extra_cols = []

    # ---------------------------------------------------------- loggior
    def find_loggias(self, pd, b):
        """Indragna balkonger: rumsytor mot fasaden utan rumsnamn, 3–14 m²."""
        if pd.p['typ'] != 'bostad':
            return []
        key = (pd.name, b)
        if key in self.loggias:
            return self.loggias[key]
        s = pd.sheet
        core = pd.buildings[b]['core']
        segs = s.segments(r'A-(27B|27C|42D|43C)', ('s',))
        segs = [g for g in segs if g.intersects(core.buffer(0.2))]
        faces = pp.closed_faces(segs, snap=0.01)
        texts = [Point(x, y) for t, x, y in s.texts() if any(ch.isalpha() for ch in t)]
        ring = core.exterior
        out = []
        for f in faces:
            if not (2.5 <= f.area <= 14):
                continue
            w, l = pp.rect_dims(f)
            if w < 1.1 or f.area < 0.75 * w * l:
                continue
            if f.exterior.intersection(ring.buffer(0.45)).length < 1.2:
                continue
            if any(f.contains(p) for p in texts):
                continue
            if not core.buffer(0.05).contains(f):
                continue
            # rummet ska ligga i ytterväggslivet: minst halva omkretsen nära kontur eller fönster
            out.append(f)
        # ta bort överlappande (inre/yttre kontur av samma loggia)
        res = []
        for f in sorted(out, key=lambda g: -g.area):
            if not any(f.intersection(g).area > 0.3 * f.area for g in res):
                res.append(f)
        self.loggias[key] = res
        return res

    # ---------------------------------------------------------- fasadkedjor (v5)
    def _facade_chains(self, sname, z, h, pd, b, edges, typ, win_geoms, outdoor, iw):
        """Ytterväggselement längs hela fasadkedjor: en hörnpunkt bryter bara kedjan om den är
        ett verkligt hörn (> 20°) och ingen öppning ligger vid hörnet. Skarvar läggs med
        plan_joints: vid anslutande innervägg, annars i väggliv; aldrig i/vid en öppning."""
        from shapely.ops import substring
        A = self.A
        margin = A.get('skarv_avstand_oppning', 0.3)
        maxl = A.get('element_max_langd_yttervagg_v3', 8.4)
        n = len(edges)
        if n == 0:
            return
        info = []
        for e in edges:
            L = e.length
            ops = intervals_on(e, win_geoms, band=0.5) if 'Källar' not in typ else []
            if 'Källar' not in typ:
                solid = intervals_on(e, [g for g in pd.ext_solid if g.area > 0.03], band=0.5, min_w=0.05, merge_gap=0.05)
                cov = sorted(solid + ops)
                pos, gaps = 0.0, []
                for a, bb in cov:
                    if a - pos >= 0.6:
                        gaps.append((pos, a))
                    pos = max(pos, bb)
                if L - pos >= 0.6:
                    gaps.append((pos, L))
                ops = sorted(ops + [(a, bb) for a, bb in gaps if bb - a <= 3.2])
            cuts = []
            for c, t, r in (iw if pd.p['typ'] == 'bostad' else []):
                for pt in (Point(c.coords[0]), Point(c.coords[-1])):
                    if pt.distance(e) < 0.8:
                        cuts.append(e.project(pt))
            info.append((e, L, ops, cuts))

        def ang(e):
            (x1, y1), (x2, y2) = e.coords[0], e.coords[-1]
            return math.atan2(y2 - y1, x2 - x1)

        brk = []
        for i in range(n):
            ep, Lp, opp, _ = info[i - 1]
            e, L, op, _ = info[i]
            turn = abs((ang(e) - ang(ep) + math.pi) % (2 * math.pi) - math.pi)
            blocked = any(bb > Lp - margin for a, bb in opp) or any(a < margin for a, bb in op)
            brk.append((turn > math.radians(20) and not blocked, turn, blocked))
        starts = [i for i in range(n) if brk[i][0]]
        if not starts:
            cand = [i for i in range(n) if not brk[i][2]] or list(range(n))
            starts = [max(cand, key=lambda i: brk[i][1])]
        chains = []
        for k, s0 in enumerate(starts):
            s1 = starts[(k + 1) % len(starts)]
            idx = []
            i = s0
            while True:
                idx.append(i)
                i = (i + 1) % n
                if i == s1:
                    break
            chains.append(idx)
        for idx in chains:
            offs, o = [], 0.0
            for i in idx:
                offs.append(o)
                o += info[i][1]
            Lc = o
            ops_c, cuts_c = [], []
            for i, off in zip(idx, offs):
                ops_c += [(a + off, bb + off) for a, bb in info[i][2]]
                cuts_c += [d + off for d in info[i][3]]
            ops_c.sort()
            mo = []
            for a, bb in ops_c:
                if mo and a <= mo[-1][1] + 0.15:
                    mo[-1][1] = max(mo[-1][1], bb)
                else:
                    mo.append([a, bb])
            ops_c = [tuple(x) for x in mo]
            jp = plan_joints(Lc, maxl, cuts_c, ops_c, margin=margin, prefer_long=A.get('skarv_langa_element', False)) if Lc > maxl else [0.0, Lc]
            self.__dict__.setdefault('skarv_stat', collections.Counter())
            for d in jp[1:-1]:
                self.skarv_stat['skarv'] += 1
                if any(oa - margin + 0.01 < d < ob + margin - 0.01 for oa, ob in ops_c):
                    self.skarv_stat['skarv_vid_oppning'] += 1
            # kedjans ändar = verkliga hörn utan öppning (per definition)
            for d in (0.0, Lc):
                if any(oa - 0.05 < d < ob + 0.05 for oa, ob in ops_c):
                    self.skarv_stat['kedjeande_i_oppning'] += 1
            for a, bb in zip(jp, jp[1:]):
                subs = []
                for i, off in zip(idx, offs):
                    e, L = info[i][0], info[i][1]
                    lo, hi = max(a, off), min(bb, off + L)
                    if hi - lo > 0.02:
                        subs.append((substring(e, lo - off, hi - off), lo))
                seg_ops = []
                oa_ = 0.0
                for sg, s_lo in subs:
                    so = []
                    for oa, ob in ops_c:
                        lo, hi = max(oa, s_lo), min(ob, s_lo + sg.length)
                        if hi - lo < 0.3:
                            continue
                        mid = sg.interpolate((lo + hi) / 2 - s_lo)
                        if pd.p['typ'] == 'entreplan':
                            oh, sill = A.get('oppningshojd_entreplan_v3', 2.8), 0.0
                        elif mid.distance(outdoor) < 0.05:
                            oh, sill = self.door_h, 0.0
                        else:
                            oh, sill = self.win_h, 0.8
                        so.append((lo - s_lo, hi - lo, sill, oh))
                        oa_ += (hi - lo) * oh
                    seg_ops.append(so)
                k = max(range(len(subs)), key=lambda j: subs[j][0].length)
                main = subs[k][0]
                ar = (bb - a) * h
                an = max(ar - oa_, 0.15 * ar)
                tt = A['helsandwich_tjocklek'] if 'Hel' in typ else A['yttervagg_tjocklek_ritad']
                tbet = tt if 'Hel' in typ else A['halvsandwich_innerskiva']
                if 'Källar' in typ:
                    tt = tbet = 0.25
                nop = sum(len(x) for x in seg_ops)
                el = Element(self.nid('YV'), 'Yttervägg', typ, sname, b, z, bb - a, tt, h, ar, an, an * tbet,
                             f'{nop} öppningar, {oa_:.1f} m²' + (' (hörnelement)' if len(subs) > 1 else ''), main)
                el.openings = seg_ops[k]
                el.extra_segs = [sg for j, (sg, _) in enumerate(subs) if j != k]
                el.extra_openings = [so for j, so in enumerate(seg_ops) if j != k]
                self.elements.append(el)

    # ---------------------------------------------------------- väggar
    def build_walls(self, sname, z, h, pd):
        A = self.A
        wall_h = h - self.slab_t(pd)
        for b, bd in pd.buildings.items():
            core = bd['core']
            typ = pd.p.get('yttervagg', 'Halvsandwich')
            balk = bd['balk'] if pd.p['typ'] == 'bostad' else []
            logg = self.find_loggias(pd, b)
            outdoor = unary_union([q.buffer(0.4) for q in balk + logg]) if (balk or logg) else Polygon()
            # fönster/dörr/glasparti ur planens fönsterlager
            win_geoms = pd.sheet.segments(r'A-42D', ('s',))
            # bärande innerväggar som möter fasaden -> skarvlägen
            iw = pd.walls_in(b) if pd.p['typ'] != 'kallare' else []
            tol = 0.6 if pd.p['typ'] == 'entreplan' else 0.12
            coords = list(core.exterior.simplify(tol).coords)
            edges = [LineString([a, c]) for a, c in zip(coords, coords[1:]) if math.dist(a, c) > 0.3]
            first_idx = len(self.elements)
            if A.get('fasad_kedjor'):
                self._facade_chains(sname, z, h, pd, b, edges, typ, win_geoms, outdoor, iw)
                edges = []
            for e in edges:
                L = e.length
                ops = intervals_on(e, win_geoms, band=0.5) if 'Källar' not in typ else []
                if 'Källar' not in typ:
                    # dörrar/glaspartier: luckor i fasaden som varken är solid vägg eller fönster
                    solid = intervals_on(e, [g for g in pd.ext_solid if g.area > 0.03], band=0.5, min_w=0.05, merge_gap=0.05)
                    cov = sorted(solid + ops)
                    pos, gaps = 0.3, []
                    for a, bb in cov:
                        if a - pos >= 0.6:
                            gaps.append((pos, a))
                        pos = max(pos, bb)
                    if L - 0.3 - pos >= 0.6:
                        gaps.append((pos, L - 0.3))
                    ops = sorted(ops + [(a, bb) for a, bb in gaps if bb - a <= 3.2])
                # skarvar: där lägenhetsskiljande vägg möter fasaden
                cuts = []
                for c, t, r in (iw if pd.p['typ'] == 'bostad' else []):
                    for pt in (Point(c.coords[0]), Point(c.coords[-1])):
                        if pt.distance(e) < 0.8:
                            d = e.project(pt)
                            if 0.8 < d < L - 0.8:
                                cuts.append(d)
                # flytta skarv ut ur öppning
                cuts2 = []
                for d in sorted(cuts):
                    for a, bb in ops:
                        if a - 0.1 < d < bb + 0.1:
                            d = a - 0.1 if d - a < bb - d else bb + 0.1
                    if all(abs(d - x) > 1.2 for x in cuts2):
                        cuts2.append(d)
                pts = [0.0] + [d for d in cuts2 if 0.8 < d < L - 0.8] + [L]
                # dela för långa delar
                maxl = A.get('element_max_langd_yttervagg_v3', 8.4)
                if A.get('sandwich_fa_skarvar'):
                    pts = plan_joints(L, maxl, pts[1:-1], ops, margin=A.get('skarv_avstand_oppning', 0.3))
                pieces = []
                for a, bb in zip(pts, pts[1:]):
                    n = max(1, math.ceil((bb - a) / maxl - 1e-6))
                    for k in range(n):
                        pieces.append((a + (bb - a) * k / n, a + (bb - a) * (k + 1) / n))
                # slå ihop mini-element (< 1.2 m) med granne
                merged = []
                for a, bb in pieces:
                    if merged and (bb - a < 1.2 or merged[-1][1] - merged[-1][0] < 1.2) and bb - merged[-1][0] <= maxl + 1.2:
                        merged[-1] = (merged[-1][0], bb)
                    else:
                        merged.append((a, bb))
                for a, bb in merged:
                    seg = LineString([e.interpolate(a), e.interpolate(bb)])
                    openings = []
                    for oa, ob in ops:
                        lo, hi = max(oa, a), min(ob, bb)
                        if hi - lo < 0.3:
                            continue
                        mid = e.interpolate((lo + hi) / 2)
                        if pd.p['typ'] == 'entreplan':
                            oh, sill = A.get('oppningshojd_entreplan_v3', 2.8), 0.0
                        elif mid.distance(outdoor) < 0.05:
                            oh, sill = self.door_h, 0.0
                        else:
                            oh, sill = self.win_h, 0.8
                        openings.append((lo - a, hi - lo, sill, oh))
                    ext_h = h
                    ar = seg.length * ext_h
                    oa_ = sum(w * hh for _, w, _, hh in openings)
                    an = max(ar - oa_, 0.15 * ar)
                    tt = A['helsandwich_tjocklek'] if 'Hel' in typ else A['yttervagg_tjocklek_ritad']
                    tbet = tt if 'Hel' in typ else A['halvsandwich_innerskiva']
                    if 'Källar' in typ:
                        tt = tbet = 0.25
                    el = Element(self.nid('YV'), 'Yttervägg', typ, sname, b, z, seg.length, tt, ext_h, ar, an,
                                 an * tbet, f'{len(openings)} öppningar, {oa_:.1f} m²', seg)
                    el.openings = openings
                    self.elements.append(el)
            # hörnstycken: korta fasadbitar (< min) slås ihop med föregående element (L-element)
            mn = 2.0 if pd.p['typ'] == 'entreplan' else 1.5
            new = self.elements[first_idx:]
            del self.elements[first_idx:]
            keep = []
            for el in new:
                if el.langd < mn and keep:
                    k = keep[-1]
                    k.extra_segs = getattr(k, 'extra_segs', []) + [el.geom]
                    k.langd += el.langd; k.area += el.area; k.area_netto += el.area_netto; k.volym += el.volym
                    k.openings = k.openings  # öppningar i hörnstycket räknas i arean
                    k.anm += ' + hörnstycke'
                elif el.langd < mn and not keep:
                    keep.append(el)
                else:
                    keep.append(el)
            if len(keep) > 1 and keep[0].langd < mn:
                k = keep[-1]; el = keep.pop(0)
                k.extra_segs = getattr(k, 'extra_segs', []) + [el.geom]
                k.langd += el.langd; k.area += el.area; k.area_netto += el.area_netto; k.volym += el.volym
            self.elements += keep
            if pd.p['typ'] == 'kallare':
                continue
            # --- gråväggar
            walls = [w for w in pd.walls_in(b)]
            thin = [w for w in walls if w[1] < 0.24]
            thick = [w for w in walls if w[1] >= 0.24 and not any(w[0].distance(t[0]) < 0.2 and
                     w[0].buffer(0.2).intersection(t[0]).length > 0.5 * w[0].length for t in thin)]
            for group, vt in ((thin, None), (thick, 'Gråvägg 250+ (kontrollera)')):
                merged = pp.merge_centerlines(group, gap=A['dorroppning_slas_ihop_max'])
                rects = unary_union([r for _, _, r in group]) if group else Polygon()
                for cl, t in merged:
                    if cl.length < 0.8:
                        continue
                    # dörröppningar = luckor i den sammanslagna linjen
                    free = cl.difference(rects.buffer(0.02))
                    doors = []
                    for seg in getattr(free, 'geoms', [free]):
                        if not seg.is_empty and 0.6 <= seg.length <= A['dorroppning_slas_ihop_max'] + 0.1:
                            doors.append(cl.project(Point(seg.coords[0])))
                    maxl = A.get('element_max_langd_innervagg_v3', 8.4)
                    if A.get('sandwich_fa_skarvar'):
                        # skarv vid anslutande vägg (T/L-möte), aldrig genom dörr
                        others = [o for o, _ in merged if o is not cl]
                        cj = [cl.project(o.intersection(cl.buffer(0.3)).centroid) for o in others
                              if o.distance(cl) < 0.3 and not o.intersection(cl.buffer(0.3)).is_empty]
                        jp = plan_joints(cl.length, maxl, cj, [(d, d + 1.0) for d in doors],
                                         margin=A.get('skarv_avstand_oppning', 0.3))
                        parts = [LineString([cl.interpolate(a), cl.interpolate(bb)]) for a, bb in zip(jp, jp[1:])]
                    else:
                        parts = split_line(cl, maxl)
                    for piece in parts:
                        a0 = cl.project(Point(piece.coords[0]))
                        ops = [(d - a0, 1.0, 0.0, 2.1) for d in doors if a0 <= d < a0 + piece.length - 0.5]
                        ar = piece.length * wall_h
                        an = ar - sum(w * hh for _, w, _, hh in ops)
                        tt = 0.2 if t < 0.17 + 0.05 else round(t, 2)
                        typ_iv = vt or ('Gråvägg 150' if t < 0.17 else 'Gråvägg 200')
                        if typ_iv == 'Gråvägg 150':
                            tt = 0.15
                        el = Element(self.nid('IV'), 'Innervägg', typ_iv, sname, b, z, piece.length, tt, wall_h,
                                     ar, an, an * tt, f'{len(ops)} dörröppningar' if ops else '', piece)
                        el.openings = ops
                        self.elements.append(el)
            # --- balkonger och loggior
            for q in balk:
                w, l = pp.rect_dims(q)
                self.elements.append(Element(self.nid('BK'), 'Balkong', 'Balkongplatta 180 (utkragande)', sname, b, z - 0.18,
                                             l, w, 0.18, q.area, q.area, q.area * 0.18, 'läst ur plan', q))
            for q in logg:
                w, l = pp.rect_dims(q)
                self.elements.append(Element(self.nid('BK'), 'Balkong', 'Balkongplatta 180 (loggia)', sname, b, z - 0.18,
                                             l, w, 0.18, q.area, q.area, q.area * 0.18, 'indragen balkong, detekterad i plan', q))
                # hörnloggia -> stålpelare i fria hörnet
                corners = [Point(c) for c in core.exterior.coords]
                near = [c for c in corners if c.distance(q) < 0.6]
                if near:
                    self.extra_cols.append((sname, z, b, near[0], 'Stålpelare VKR150 (hörnloggia)'))

    # ---------------------------------------------------------- bjälklag
    def build_slabs(self):
        A = self.A
        st = self.storeys()
        by_b = collections.defaultdict(list)
        for s in st:
            for b in s[3].buildings:
                by_b[b].append(s)
        jobs = []
        for i, (sname, z, h, pd) in enumerate(st):
            below = st[i - 1] if i > 0 else None
            for b, bd in pd.buildings.items():
                if pd.p['typ'] == 'entreplan':
                    if below and below[3].p['typ'] == 'kallare':
                        for bb, bbd in below[3].buildings.items():
                            jobs.append((sname, z, 'Podium', bbd['core'], below, A['bjalklag_tjocklek_podium'], 'PB'))
                    continue
                if pd.p['typ'] == 'kallare' or (below and below[3].p['typ'] == 'entreplan'):
                    continue
                poly = bd['core']
                if below and b in below[3].buildings:
                    poly = unary_union([poly, below[3].buildings[b]['core']])
                jobs.append((sname, z, b, poly, below, A['bjalklag_tjocklek_bostad'], 'PB'))
        pod = [s for s in st if s[3].p['typ'] == 'entreplan']
        if pod:
            sname, z, h, pd = pod[0]
            above = st[st.index(pod[0]) + 1]
            o = pd.buildings['Podium']['raw']
            o = Polygon(o.buffer(4.0, join_style=2).buffer(-4.0, join_style=2).exterior)
            houses = unary_union([bd['core'] for bd in above[3].buildings.values()])
            # huskroppar -> plattbärlag, gård -> HDF
            for b, bd in above[3].buildings.items():
                jobs.append((above[0], z + h, b, bd['core'].intersection(o), pod[0], A['bjalklag_tjocklek_podium'], 'PB'))
            gard = o.difference(houses.buffer(0.05, join_style=2))
            gard = unary_union([g for g in as_polys(gard) if g.area > 5])
            self.gard = gard
            jobs.append((above[0], z + h, 'Gård', gard, pod[0], A.get('hdf_tjocklek', 0.32) + 0.05, 'HDF'))
        for b, ss in by_b.items():
            if b == 'Podium':
                continue
            sname, z, h, pd = ss[-1]
            jobs.append((f'Tak {b}', z + h, b, pd.buildings[b]['core'], ss[-1], A['bjalklag_tjocklek_tak'], 'PB'))
        for job in jobs:
            self._slab_v3(*job)

    def _support_geom(self, sup_storey, b, plan):
        sup = self.supports_of(sup_storey, b) if sup_storey else Polygon()
        if sup_storey and sup_storey[3].p['typ'] == 'entreplan':
            # podiet: stöd = väggar plan 10 + huvudbärlinjer (överföringsbalkar) + husens fasadlinjer
            pd11 = [s for s in self.storeys() if s[0] == 'Plan 11'][0][3]
            extra = [bd['core'].exterior.buffer(0.25) for bd in pd11.buildings.values()]
            extra += [r for bb in pd11.buildings for c, t, r in pd11.walls_in(bb)]
            sup = unary_union([sup] + extra + [g.buffer(0.1) for g in sup_storey[3].ext_solid if g.area > 0.05])
        return sup

    def _slab_v3(self, plan, z, b, poly, sup_storey, t, kind):
        A = self.A
        if poly.is_empty:
            return
        sup = self._support_geom(sup_storey, b, plan)
        W = A['plattbarlag_bredd'] if kind == 'PB' else 1.2
        import anbud.model as M
        old = M.PLANK_SCORE
        M.PLANK_SCORE = 'kortast_spann'
        n, spans, planks = plank_layout(poly, sup, W, self._wall_dirs(sup_storey, b),
                                        wall_angles=self._wall_angles(sup_storey, b, poly))
        M.PLANK_SCORE = old
        zt = z - t
        # enskilda element
        if kind == 'PB':
            name, cat, th = 'Plattbärlag 50', 'Plattbärlag', 0.05
        else:
            name, cat, th = f'HDF {int(A.get("hdf_tjocklek", 0.32) * 1000)}', 'HDF', A.get('hdf_tjocklek', 0.32)
        for g, (L, a) in zip(planks, spans):
            w, l = pp.rect_dims(g)
            bred = min(w, W)
            pt = 'standard' if abs(bred - W) < 0.05 else 'passbit'
            el = Element(self.nid('PB' if kind == 'PB' else 'HD'), cat, f'{name} b={int(W * 1000)}' if pt == 'standard' else f'{name} passbit',
                         plan, b, zt, L, bred, th, a, a, a * th, f'{pt} b={bred:.2f}; spann {L:.1f} m', g)
            el.antal_plattor = 1
            self.elements.append(el)
        inner = poly.buffer(-A['yttervagg_tjocklek_ritad'], join_style=2) if b != 'Gård' else poly
        iw = unary_union([r for bb in (sup_storey[3].buildings if sup_storey else []) if bb in (b, 'Podium')
                          for c, tt, r in sup_storey[3].walls_in(bb)]) if sup_storey else Polygon()
        area = inner.difference(iw).area
        tp = t - th if kind == 'PB' else 0.05
        el = Element(self.nid('BJ'), 'Pågjutning', f'Pågjutning {int(round(tp * 1000))}', plan, b, z - tp, 0, 0, tp,
                     area, area, area * tp, f'nettoarea innanför ytterväggar; {kind}', poly)
        self.elements.append(el)

    # ---------------------------------------------------------- överföring
    def build_transfer(self):
        A = self.A
        st = self.storeys()
        pod = [s for s in st if s[3].p['typ'] == 'entreplan']
        if not pod:
            return
        i = st.index(pod[0])
        sname, z10, h10, p10 = pod[0]
        p11 = st[i + 1][3]
        p12 = st[i + 2][3]
        zt = z10 + h10 - A['bjalklag_tjocklek_podium']
        sup_geoms = [r for c, t, r in p10.int_walls_raw] + [g for g in p10.ext_solid if g.area > 0.05]
        big_cols = [c for c in p10.columns if pp.rect_dims(c)[0] > 0.32]
        small_cols = [c for c in p10.columns if pp.rect_dims(c)[0] <= 0.32]
        sup_geoms += [c.buffer(0.05) for c in big_cols]
        sup = unary_union(sup_geoms)
        supb = sup.buffer(0.25)
        pod_ring = p10.buildings['Podium']['core'].exterior.simplify(0.3)
        walls12 = unary_union([r for bb in p12.buildings for c, t, r in p12.walls_in(bb)]) if p12.buildings else Polygon()
        lines = []
        for b, bd in p11.buildings.items():
            off = bd['core'].buffer(-A['yttervagg_tjocklek_ritad'] / 2, join_style=2)
            for pg in as_polys(off):
                cc = list(pg.exterior.simplify(0.1).coords)
                for a, d in zip(cc, cc[1:]):
                    ln = LineString([a, d])
                    if ln.length < 0.6:
                        continue
                    # står på entréplanets fasad -> sandwichelementen bär som väggbalk
                    on_facade = ln.buffer(0.8).intersection(pod_ring).length > 0.6 * ln.length
                    lines.append(('Yttervägg', b, ln, not on_facade))
            for cl, t in pp.merge_centerlines(p11.walls_in(b), gap=A['dorroppning_slas_ihop_max']):
                if cl.length < 0.5:
                    continue
                cont = cl.buffer(0.15).intersection(walls12.buffer(0.1)).area / max(cl.buffer(0.15).area, 1e-6)
                main = cl.length >= A.get('huvudbarlinje_min_langd', 4.5) and cont > 0.5
                lines.append(('Innervägg', b, cl, main))
        new_cols = []
        cols_all = list(big_cols)

        def add_col(pt):
            if pt.distance(sup) > 0.5 and all(pt.distance(c.centroid) > 1.2 for c in cols_all + new_cols):
                new_cols.append(pt.buffer(A['pelare_dim'] / 2, cap_style=3))

        self.linjelast = []
        maxlen = A.get('balk_max_langd_v3', 9.5)
        for kind, b, ln, main in lines:
            free = ln.difference(supb)
            segs = [s for s in getattr(free, 'geoms', [free]) if not s.is_empty and s.length >= 0.6]
            if not segs:
                continue
            if not main:
                self.linjelast += segs
                continue
            ivs = sorted(sorted((ln.project(Point(s.coords[0])), ln.project(Point(s.coords[-1])))) for s in segs)
            merged = []
            for a_, b_ in ivs:
                if merged and a_ - merged[-1][1] < 1.5:
                    merged[-1][1] = b_
                else:
                    merged.append([a_, b_])
            for a_, b_ in merged:
                seg = LineString([ln.interpolate(a_), ln.interpolate(b_)])
                for pt in (Point(seg.coords[0]), Point(seg.coords[-1])):
                    add_col(pt)
                nsp = max(1, math.ceil(seg.length / maxlen))
                for k in range(1, nsp):
                    add_col(seg.interpolate(k / nsp, normalized=True))
                span = seg.length / nsp
                bw, hb = (0.5, 1.0) if span > A.get('balk_tung_over_spann', 4.0) else (0.4, 0.8)
                for piece in split_line(seg, maxlen):
                    bl = piece.length + 0.3
                    self.elements.append(Element(self.nid('RB'), 'Balk', f'RB {int(bw * 1000)}x{int(hb * 1000)}',
                                                 'Plan 10 (under bjälklag 11)', b, zt - hb + A['bjalklag_tjocklek_podium'] * 0,
                                                 bl, bw, hb, 0, 0, bl * bw * hb,
                                                 f'huvudbärlinje under {kind.lower()} plan 11, spann {span:.1f} m', piece))
        # FB-balkar längs HDF-kanter som saknar stöd i plan 10
        gard = getattr(self, 'gard', None)
        if gard is not None and not gard.is_empty:
            rb = unary_union([e.geom.buffer(0.3) for e in self.elements if e.kategori == 'Balk'])
            for g in as_polys(gard):
                cc = list(g.exterior.simplify(0.3).coords)
                for a, d in zip(cc, cc[1:]):
                    ln = LineString([a, d])
                    free = ln.difference(supb).difference(rb)
                    for s in getattr(free, 'geoms', [free]):
                        if s.is_empty or s.length < 1.5:
                            continue
                        for piece in split_line(s, maxlen):
                            bl = piece.length + 0.3
                            self.elements.append(Element(self.nid('FB'), 'Balk', 'FB L-balk 400/700', 'Plan 10 (under bjälklag 11)',
                                                         'Gård', zt - 0.7, bl, 0.4, 0.7, 0, 0, bl * 0.4 * 0.7 * 0.75,
                                                         'upplag HDF vid gårdskant utan vägg under', piece))
                            for pt in (Point(piece.coords[0]), Point(piece.coords[-1])):
                                add_col(pt)
        hp = h10 - A['bjalklag_tjocklek_podium']
        for c in big_cols:
            w, l = pp.rect_dims(c)
            d = 0.4 if w < 0.42 else (0.45 if w < 0.48 else 0.5)
            self.elements.append(Element(self.nid('RP'), 'Pelare', f'RP {int(d * 1000)}x{int(d * 1000)}', 'Plan 10', 'Podium',
                                         z10, 0, d, hp, 0, 0, d * d * hp, 'ritad i A-plan', c.centroid))
        for c in new_cols:
            d = A['pelare_dim']
            self.elements.append(Element(self.nid('RP'), 'Pelare', f'RP {int(d * 1000)}x{int(d * 1000)}', 'Plan 10', 'Podium',
                                         z10, 0, d, hp, 0, 0, d * d * hp, 'tillagd: balkände utan stöd', c.centroid))
        for c in small_cols:
            w, l = pp.rect_dims(c)
            self.elements.append(Element(self.nid('TP'), 'Pelare (trä/stål)', f'Pelare {int(round(w * 100)) * 10}x{int(round(l * 100)) * 10} enl. A',
                                         'Plan 10', 'Podium', z10, 0, w, hp, 0, 0, 0, 'liten ritad pelare: trä/stål, ej betong', c.centroid))
        for sname_, z_, b, pt, typ in self.extra_cols:
            h_ = [s for s in st if s[0] == sname_][0][2] - A['bjalklag_tjocklek_bostad']
            self.elements.append(Element(self.nid('SP'), 'Pelare (trä/stål)', typ, sname_, b, z_, 0, 0.15, h_, 0, 0, 0,
                                         'hörn utan vägg vid loggia', pt))
        if self.linjelast:
            L = sum(s.length for s in self.linjelast)
            self.notes.append(f'{L:.0f} m vägg på plan 11 saknar stöd men är kort/ej genomgående: bärs som linjelast av bjälklaget (ingen balk).')

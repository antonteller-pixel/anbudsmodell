"""Anbudsmodell direkt ur arkitektens IFC + konstruktörens stomsystemsmarkeringar.

Första projekt: Bärnstenen 1 & 2 (Täby Park, Consto/Reliwe). Arkitektens Revit-IFC har alla
väggar typade (IVB 200 = betong, Yttervägg Puts/Tegel/Betong ..., Balk ...), så geometrin tas
direkt ur IFC:n. Bärningen tas ur Structors stomsystemsblad (anbud/stomsystem.py).

Flöde:
  1. Väggar: betongtyper ur IFC -> kedjor av kolinjära segment per våning och typ -> element
     <= max längd, skarvar aldrig i/nära öppningar, helst vid anslutande vägg.
     Bärande/ej bärande ur Structors linjer (SW, V200 med/utan öppningar, gul = ej bärande).
     Lättväggar i IFC som Structor ritat som bärande V200 blir betongväggar (notering).
  2. Balkar och pelare: IFC (arkitekten har ritat Structors balkar) + Structors flänsbalkar,
     balkar i plattbärlag och pelare där IFC saknar dem.
  3. Bjälklag: IFC:s bärande bjälklag (typnamn) -> fält = bjälklag minus bärande väggar/balkar
     under -> raka plattor (plattbärlag 2,4 / HDF 1,2), passbit >= 1,2 m, RD vid trapphus/hiss,
     ingen platta över en vägg. Typ per område ur Structors ytor (HDf 27/38, PB 350, sänkt).
  4. Balkonger och trappor ur IFC.
"""
import json, math, os, re, collections, pickle, statistics
import numpy as np
from shapely.geometry import LineString, Polygon, Point, MultiPolygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

from .model import Element, as_polys
from .model_v3 import plan_joints
from .model_v4 import chord_span, field_angles
from .model_revit import lay_rect_planks, cut_at_walls
from .revitplan import rect_dims
from . import ifcarkitekt as ia
from . import stomsystem as ss


def hus_plan(storey, rules):
    """Våningsnamn -> (hus, plan). rules: [[regex, hus]], plannummer = sista 'PLAN nn'."""
    if not storey:
        return None
    m = re.search(r'PLAN (\d+)', storey)
    for rx, hus in rules:
        if re.search(rx, storey):
            return (hus, int(m.group(1)) if m else None)
    return None


def _dir(l):
    (x1, y1), (x2, y2) = l.coords[0], l.coords[-1]
    L = math.hypot(x2 - x1, y2 - y1)
    return (x2 - x1) / L, (y2 - y1) / L


def _angdiff(a, b):
    d = abs(a - b) % math.pi
    return min(d, math.pi - d)


def chains(walls, ang_tol=0.02, off_tol=0.06, gap=0.08):
    """Slå ihop kolinjära, sammanhängande väggsegment (samma typgrupp) till kedjor.
    walls: [dict(line, t, z0, z1, ops, ...)] -> [dict(line, members=[w...])]"""
    items = []
    for w in walls:
        ux, uy = _dir(w['line'])
        if ux < -1e-9 or (abs(ux) < 1e-9 and uy < 0):
            ux, uy = -ux, -uy
        (x1, y1), (x2, y2) = w['line'].coords[0], w['line'].coords[-1]
        off = -uy * x1 + ux * y1
        a, b = sorted([ux * x1 + uy * y1, ux * x2 + uy * y2])
        items.append([math.atan2(uy, ux), off, a, b, ux, uy, w])
    used = [False] * len(items)
    out = []
    order = sorted(range(len(items)), key=lambda i: (round(items[i][0], 2), round(items[i][1], 1), items[i][2]))
    for i in order:
        if used[i]:
            continue
        ang, off, a, b, ux, uy, w = items[i]
        mem = [w]
        used[i] = True
        changed = True
        while changed:
            changed = False
            for j in order:
                if used[j]:
                    continue
                ang2, off2, a2, b2, _, _, w2 = items[j]
                if _angdiff(ang, ang2) > ang_tol or abs(off2 - off) > off_tol:
                    continue
                if a2 > b + gap or b2 < a - gap:
                    continue
                if abs(w2['z0'] - w['z0']) > 0.3 or abs(w2['z1'] - w['z1']) > 0.3:
                    continue
                a, b = min(a, a2), max(b, b2)
                mem.append(w2)
                used[j] = True
                changed = True
        # mittlinje: medelförskjutning viktad med längd
        offm = sum((-uy * m['line'].coords[0][0] + ux * m['line'].coords[0][1]) * m['line'].length for m in mem) / sum(m['line'].length for m in mem)
        p = (ux * a - uy * offm, uy * a + ux * offm)
        q = (ux * b - uy * offm, uy * b + ux * offm)
        out.append(dict(line=LineString([p, q]), members=mem))
    return out


def main_angles(f, n=2):
    """Fältets huvudriktningar: de n längsta kantriktningarna (längdviktade) + deras normaler."""
    w = collections.Counter()
    cc = list(f.exterior.simplify(0.1).coords)
    for a, d in zip(cc, cc[1:]):
        t = round(math.atan2(d[1] - a[1], d[0] - a[0]) % (math.pi / 2), 2)
        w[t] += math.dist(a, d)
    out = []
    for t, _ in w.most_common(n):
        out += [t, t + math.pi / 2]
    return out or [0.0, math.pi / 2]


class ModelIFC:
    def __init__(self, config_path):
        self.cfg_path = config_path
        self.cfg = json.load(open(config_path))
        self.base = os.path.normpath(os.path.join(os.path.dirname(config_path), self.cfg['underlag_dir']))
        self.A = self.cfg['antaganden']
        self.elements, self.notes = [], []
        self._n = collections.Counter()
        self.stat = collections.Counter()

    def nid(self, prefix):
        self._n[prefix] += 1
        return f'{prefix}{self._n[prefix]:04d}'

    def P(self, hp):
        return f'{hp[0]} Plan {hp[1]:02d}'

    def byggnad(self, hus):
        return self.cfg['hus_namn'].get(hus, hus)

    # ------------------------------------------------------------------ indata
    def load(self):
        c = self.cfg['ifc']
        ifcpath = os.path.join(self.base, c['fil'])
        ia.TYPES = ['IfcWall', 'IfcSlab', 'IfcColumn', 'IfcBeam', 'IfcOpeningElement', 'IfcRoof', 'IfcStair',
                    'IfcCurtainWall', 'IfcMember', 'IfcPlate']
        D = ia.read(ifcpath, c.get('cache'))
        self.D = D
        rules = self.cfg['vaningar']
        hus_poly = {h: Polygon(p) for h, p in self.cfg.get('hus_polygon', {}).items()}

        def hp_of(e, v):
            hp = hus_plan(e['storey'], rules)
            if hp and hp[1] is None:
                ctr = Point(v[:, 0].mean(), v[:, 1].mean())
                hus = next((h for h, g in hus_poly.items() if g.contains(ctr)), hp[0])
                hp = (hus, self.cfg.get('vaning_plan', {}).get(e['storey'], 9))
            return hp

        ops = collections.defaultdict(list)
        for e in D['elements']:
            if e['cls'] == 'IfcOpeningElement' and e['host']:
                ops[e['host']].append(e['v'])
        self.walls, self.slabs, self.columns = [], [], []
        for e in D['elements']:
            v = e['v']
            typ = e['type'].split(':', 1)[1] if ':' in e['type'] else e['type']
            typ = re.sub(r':\d+:\d+$', '', typ)
            hp = hp_of(e, v)
            if e['cls'].startswith('IfcWall'):
                line, t = ia.wall_axis(v, None)
                if line.length < 0.05:
                    continue
                z0, z1 = float(v[:, 2].min()), float(v[:, 2].max())
                self.walls.append(dict(id=e['id'], guid=e['guid'], type=typ, hp=hp, storey=e['storey'], line=line, t=round(t, 3),
                                       z0=z0, z1=z1, ops=ia.openings_on(line, z0, ops.get(e['id'], []))))
            elif e['cls'] in ('IfcSlab', 'IfcRoof'):
                self.slabs.append(dict(id=e['id'], type=typ, hp=hp, storey=e['storey'], z0=float(v[:, 2].min()), z1=float(v[:, 2].max()),
                                       poly=ia.top_face(v, e['f']), fp=ia.footprint(v, e['f'])))
            elif e['cls'] == 'IfcColumn':
                fp = ia.footprint(v, e['f'])
                self.columns.append(dict(id=e['id'], type=typ, hp=hp, z0=float(v[:, 2].min()), z1=float(v[:, 2].max()), fp=fp,
                                         pt=fp.centroid))
        self.ss = ss.load(self.cfg['stomsystem'], self.base) if self.cfg.get('stomsystem') else {}
        self.notes.append(f"IFC: {len(self.walls)} väggar, {len(self.slabs)} bjälklag/tak, {len(self.columns)} pelare lästa ur {c['fil']}.")
        if self.ss:
            n = sum(len(v) for v in self.ss.values())
            self.notes.append(f"Stomsystem (Structor): {n} markeringar på {len(self.ss)} planblad inpassade mot IFC:n.")

    # ------------------------------------------------------------------ klassning
    def wall_class(self, w):
        """Typnamn -> (kategori, typ) eller None (ej i stomentreprenaden)."""
        for rx, kat, typ in self.cfg['vaggtyper']:
            if re.search(rx, w['type']):
                return (kat, typ) if kat else None
        return None

    def ss_class(self, w, items):
        """Structors klass för en IFC-vägg: den markering som täcker mest av väggens längd."""
        if not items:
            return None
        line = w['line']
        a0 = math.atan2(*reversed(_dir(line)))
        tol = max(0.25, w['t'] / 2 + 0.12)
        cov = collections.Counter()
        zone = line.buffer(tol, cap_style=2)
        for i in items['tree'].query(zone):
            kl, g = items['items'][i]
            if kl not in ('SW', 'V200_opp', 'V200_hogbalk', 'ejbar'):
                continue
            if _angdiff(a0, math.atan2(*reversed(_dir(g)))) > 0.09:
                continue
            h = g.intersection(zone)
            if not h.is_empty:
                cov[kl] += h.length
        if not cov:
            return None
        kl, L = cov.most_common(1)[0]
        return kl if L >= min(0.5 * line.length, 1.0) else None

    def _ss_index(self, hp):
        if not hasattr(self, '_ssidx'):
            self._ssidx = {}
        if hp not in self._ssidx:
            it = [(k, g) for k, g in self.ss.get(hp, []) if k in ss.KL.values()]
            self._ssidx[hp] = dict(items=it, tree=STRtree([g for k, g in it])) if it else None
        return self._ssidx[hp]

    # ------------------------------------------------------------------ väggar
    def build_walls(self):
        A = self.A
        groups = collections.defaultdict(list)
        lightweight = collections.defaultdict(list)
        for w in self.walls:
            if w['hp'] is None:
                continue
            kc = self.wall_class(w)
            idx = self._ss_index(w['hp'])
            w['ss'] = self.ss_class(w, idx)
            if kc is None:
                # lättvägg i A-modellen som konstruktören ritat som bärande betongvägg
                if w['ss'] in ('V200_opp', 'V200_hogbalk') and w['t'] >= 0.09 and w['line'].length >= 0.8 and w['z1'] - w['z0'] > 1.5:
                    lightweight[w['hp']].append(w)
                    w['kc'] = ('Innervägg', 'V200')
                    w['konv'] = True
                    groups[(w['hp'], 'Innervägg', 'V200')].append(w)
                continue
            w['kc'] = kc
            groups[(w['hp'],) + kc].append(w)
        nconv = sum(len(v) for v in lightweight.values())
        if nconv:
            self.notes.append(f"{nconv} väggar som är lättväggar i A-modellen är ritade som bärande V200 av Structor -> modellerade som betong V200.")
        self.wall_index = collections.defaultdict(list)
        for (hp, kat, typ), ws in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
            maxl = A['element_max_langd_yttervagg'] if kat == 'Yttervägg' else A['element_max_langd_innervagg']
            others = [x['line'] for x in self.walls if x['hp'] == hp and x.get('kc')]
            for ch in chains(ws):
                self._wall_chain(hp, kat, typ, ch, maxl, others)

    def _wall_chain(self, hp, kat, typ, ch, maxl, others):
        A = self.A
        line = ch['line']
        L = line.length
        if L < A.get('vagg_min_langd', 0.4):
            return
        mem = ch['members']
        z0 = min(m['z0'] for m in mem)
        H = statistics.median([m['z1'] - m['z0'] for m in mem])
        if H < A.get('vagg_min_hojd', 0.8):
            if kat != 'Yttervägg' or H < 0.3:
                self.stat[('låg vägg', kat)] += L
                return
            typ = typ + ' låg (sockel/bröstning)'
        t = statistics.median([m['t'] for m in mem])
        # öppningar i kedjans koordinat
        ops = []
        for m in mem:
            for off, bw, sill, oh in m['ops']:
                a = line.project(m['line'].interpolate(off))
                b = line.project(m['line'].interpolate(off + bw))
                a, b = sorted((a, b))
                if b - a > 0.2:
                    ops.append((a, b, sill, oh))
        ops.sort()
        # skarvkandidater: anslutande väggar
        cand = []
        for o in others:
            if o.distance(line) < 0.3 and _angdiff(math.atan2(*reversed(_dir(o))), math.atan2(*reversed(_dir(line)))) > 0.5:
                d = line.project(o.intersection(line.buffer(0.35)).centroid) if not o.intersection(line.buffer(0.35)).is_empty else None
                if d is not None and 0.3 < d < L - 0.3:
                    cand.append(d)
        cuts = plan_joints(L, maxl, cand, [(a, b) for a, b, _, _ in ops], margin=A.get('skarv_avstand_oppning', 0.3),
                           minlen=A.get('element_min_langd', 1.2), prefer_long=True)
        # Structor-klass (bärande?) för kedjan
        sscl = collections.Counter()
        for m in mem:
            if m.get('ss'):
                sscl[m['ss']] += m['line'].length
        bar = None
        if sscl:
            k = sscl.most_common(1)[0][0]
            bar = 'bärande' if k in ss.BARANDE else 'ej bärande'
        konv = any(m.get('konv') for m in mem)
        for a, b in zip(cuts, cuts[1:]):
            if b - a < 0.05:
                continue
            seg = LineString([line.interpolate(a), line.interpolate(b)])
            Le = b - a
            eops = [(max(oa, a) - a, min(ob, b) - max(oa, a), sill, oh) for oa, ob, sill, oh in ops if ob > a + 0.05 and oa < b - 0.05]
            op_area = sum(w_ * h_ for _, w_, _, h_ in eops)
            brutto = Le * H
            netto = max(0.0, brutto - op_area)
            tb = A['betong_tjocklek'].get(typ, t)
            anm = []
            if bar:
                anm.append(bar + ' (Structor)')
            elif kat == 'Innervägg':
                anm.append('ej markerad i stomsystem')
            if konv:
                anm.append('lättvägg i A-modell, betong enl. Structor')
            if eops:
                anm.append(f'{len(eops)} öppn.')
            el = Element(self.nid('V' if kat == 'Innervägg' else ('K' if 'Källar' in typ else 'Y')), kat, typ, self.P(hp),
                         self.byggnad(hp[0]), z0, Le, t, H, brutto, netto, netto * tb, '; '.join(anm), seg)
            el.oppningar = eops
            el.openings = eops
            el.barande = bar
            self.elements.append(el)
            self.stat[('vägg', kat, bar)] += Le

    # ------------------------------------------------------------------ balkar och pelare
    def build_beams_columns(self):
        A = self.A
        for w in self.walls:
            if w['hp'] is None:
                continue
            for rx, typ in self.cfg['balktyper']:
                if re.search(rx, w['type']):
                    m = re.search(r'(\d{3})x(\d{3,4})', w['type'])
                    bw, bh = (int(m.group(1)) / 1000, int(m.group(2)) / 1000) if m else (w['t'], w['z1'] - w['z0'])
                    tname = typ.format(b=int(bw * 1000), h=int(bh * 1000), t=int(w['t'] * 1000), hh=int(round((w['z1'] - w['z0']) * 1000)))
                    L = w['line'].length
                    hreal = w['z1'] - w['z0']
                    el = Element(self.nid('B'), 'Balk', tname, self.P(w['hp']), self.byggnad(w['hp'][0]), w['z0'], L, w['t'], hreal,
                                 0, 0, L * w['t'] * hreal, 'A-modell (' + w['type'] + ')', w['line'])
                    self.elements.append(el)
                    break
        # Structors balkar som saknas i IFC
        beams_ifc = [e for e in self.elements if e.kategori == 'Balk']
        for hp, items in self.ss.items():
            wz = [w['z1'] for w in self.walls if w['hp'] == hp and w.get('kc') and w['kc'][0] == 'Innervägg']
            ztop = statistics.median(wz) if wz else None
            for kl, g in items:
                if kl not in ('flansbalk', 'balk_pb') or g.length < 0.8 or ztop is None:
                    continue
                near = [b for b in beams_ifc if b.geom.distance(g) < 0.5 and
                        _angdiff(math.atan2(*reversed(_dir(b.geom))), math.atan2(*reversed(_dir(g)))) < 0.1 and
                        b.geom.buffer(0.5).intersection(g).length > 0.5 * g.length]
                if near:
                    continue
                if kl == 'flansbalk':
                    typ = A.get('flansbalk', 'Flänsbalk HSQ/RB 500x400')
                    bw, bh = 0.5, 0.4
                    z0 = ztop - 0.0
                else:
                    typ = 'Balk i plattbärlag (armerad, platsgjuten)'
                    bw, bh = 0.4, 0.27
                    z0 = ztop
                L = g.length
                el = Element(self.nid('B'), 'Balk', typ, self.P(hp), self.byggnad(hp[0]), z0, L, bw, bh, 0, 0, L * bw * bh,
                             'Structor stomsystem (saknas i A-modell)', g)
                self.elements.append(el)
        # pelare
        for c in self.columns:
            if c['hp'] is None:
                continue
            typ = c['type']
            m = re.search(r'(\d{3})x(\d{3})', typ)
            r_ = re.search(r'Round Column:(\d{3})', typ)
            if 'VKR' in typ or re.search(r'Round Column:1\d\d$', typ):
                kat_typ, d = 'Stålpelare ' + typ.split(':')[-1], 0.1
            elif m:
                kat_typ, d = f'RP {m.group(1)}x{m.group(2)}', int(m.group(1)) / 1000
            elif r_:
                kat_typ, d = f'Rund pelare Ø{r_.group(1)}', int(r_.group(1)) / 1000
            else:
                kat_typ, d = 'Pelare ' + typ, 0.35
            h = c['z1'] - c['z0']
            vol = c['fp'].area * h if 'Stål' not in kat_typ else 0
            el = Element(self.nid('P'), 'Pelare', kat_typ, self.P(c['hp']), self.byggnad(c['hp'][0]), c['z0'], h, d, h, 0, 0, vol,
                         'A-modell', c['pt'])
            self.elements.append(el)
        cols = [e for e in self.elements if e.kategori == 'Pelare']
        added = 0
        for hp, items in self.ss.items():
            wz = [(w['z0'], w['z1']) for w in self.walls if w['hp'] == hp and w.get('kc')]
            if not wz:
                continue
            z0 = statistics.median([a for a, b in wz])
            z1 = statistics.median([b for a, b in wz])
            for kl, g in items:
                if kl not in ('pelare', 'pelare_utfack'):
                    continue
                if any(e.geom.distance(g) < 0.6 and abs(e.z - z0) < 1.5 for e in cols):
                    continue
                d = 0.35 if kl == 'pelare' else 0.2
                typ = 'RP 350x350' if kl == 'pelare' else 'Pelare i utfackningsvägg (stål/betong 200)'
                h = z1 - z0
                el = Element(self.nid('P'), 'Pelare', typ, self.P(hp), self.byggnad(hp[0]), z0, h, d, h, 0, 0,
                             d * d * h if kl == 'pelare' else 0, 'Structor stomsystem (saknas i A-modell)', g)
                self.elements.append(el)
                added += 1
        if added:
            self.notes.append(f'{added} pelare finns i Structors stomsystem men inte i A-modellen -> tillagda.')

    # ------------------------------------------------------------------ bjälklag
    def _supports(self, zb, region):
        """Bärande väggar/balkar under ett bjälklag med underkant zb."""
        A = self.A
        tol = A.get('stod_z_tol', 0.35)
        geoms = []
        hps = collections.Counter()
        reg = region.buffer(0.5)
        for e in self.elements:
            if e.kategori in ('Yttervägg', 'Innervägg'):
                top = e.z + e.hojd
                if not (zb - tol <= top <= zb + 0.7 and e.z < zb - 1.0):
                    continue
                if e.kategori == 'Innervägg' and e.barande == 'ej bärande':
                    continue
                if e.kategori == 'Innervägg' and e.barande is None and not A.get('omarkerad_innervagg_bar', True):
                    continue
                if not e.geom.intersects(reg):
                    continue
                geoms.append(e.geom.buffer(e.bredd / 2, cap_style=2, join_style=2))
                hps[e.plan] += e.langd
            elif e.kategori == 'Balk':
                top = e.z + e.hojd
                if zb - 0.6 <= top <= zb + 0.45 and e.geom.intersects(reg):
                    geoms.append(e.geom.buffer(max(e.bredd, 0.3) / 2, cap_style=2))
        return unary_union(geoms) if geoms else Polygon(), hps

    def _cores(self, zb, region):
        geoms = []
        reg = region.buffer(0.5)
        for e in self.elements:
            if e.kategori in ('Yttervägg', 'Innervägg') and (zb - 0.35 <= e.z + e.hojd <= zb + 0.7) and e.z < zb - 1.0 and e.geom.intersects(reg):
                geoms.append(e.geom.buffer(max(e.bredd / 2 - 0.04, 0.03), cap_style=2))
        return unary_union(geoms) if geoms else Polygon()

    def slab_kind(self, s):
        for r in self.cfg['bjalklagstyper']:
            if re.search(r[0], s['type']):
                return r[1], (r[2], r[3] if len(r) > 3 else r[2])
        return None, (None, None)

    def build_slabs(self):
        A = self.A
        jobs = []
        for s in self.slabs:
            if s['hp'] is None:
                continue
            kind, t = self.slab_kind(s)
            if kind is None:
                continue
            if kind == 'Balkong':
                g = s['fp']
                w_, l_ = rect_dims(g.minimum_rotated_rectangle)
                tt = s['z1'] - s['z0']
                self.elements.append(Element(self.nid('BK'), 'Balkong', f'Balkongplatta {int(round(tt * 1000))}', self.P(s['hp']),
                                             self.byggnad(s['hp'][0]), s['z0'], l_, w_, tt, g.area, g.area, g.area * tt, '', g))
                continue
            jobs.append((s, kind, t))
        for s, kind, t in sorted(jobs, key=lambda j: (j[0]['hp'], j[0]['z1'])):
            self._slab(s, kind, t)

    def _structor_polys(self, hps, region):
        """Structors bjälklagsytor från planbladet under bjälklaget."""
        out = []
        for hp in hps:
            for kl, g in self.ss.get(hp, []):
                if kl in ss.PO.values() and g.intersects(region):
                    out.append((kl, g))
        return out

    def _slab(self, s, kind, t):
        A = self.A
        poly = s['poly'].buffer(0)
        if poly.is_empty or poly.area < 1.0:
            return
        hp = s['hp']
        t, t_el = t
        plan = self.P(hp)
        bygg = self.byggnad(hp[0])
        zt = s['z1']
        # Arkitektens bjälklag inkl. ev. golv/ytskikt: bärande tjocklek ur config, underkant = överkant - t
        zb = zt - t
        holes = [Polygon(r) for g in as_polys(poly) for r in g.interiors]
        holes = [h for h in holes if h.area >= A.get('hal_min_area', 1.0)]
        slab = unary_union([Polygon(g.exterior) for g in as_polys(poly)]).difference(unary_union(holes)) if holes else poly
        sup, hps = self._supports(zb, slab)
        hp_under = [self._hp_of_plan(p) for p, _ in hps.most_common(2)]
        spolys = self._structor_polys([h for h in hp_under if h], slab)
        self.slab_log = getattr(self, 'slab_log', [])
        self.slab_log.append((plan, s['type'], round(slab.area, 1), [p for p, _ in hps.most_common(2)], [k for k, _ in spolys]))
        if kind in ('Platsgjutet', 'RD'):
            ar = slab.area
            if kind == 'RD':
                w_, l_ = rect_dims(slab.minimum_rotated_rectangle)
                self.elements.append(Element(self.nid('RD'), 'RD', f'RD massiv {int(t_el * 1000)}', plan, bygg, zt - t_el, l_, w_, t_el, ar, ar,
                                             ar * t_el, s['type'], slab))
            else:
                self.elements.append(Element(self.nid('PG'), 'Bjälklag', f'Platsgjutet {int(t_el * 1000)}', plan, bygg, zt - t_el, 0, 0, t_el,
                                             ar, ar, ar * t_el, s['type'], slab))
            return
        close = A.get('dorrhal_slut_bjalklag', 1.0)
        supc = sup.buffer(close / 2, join_style=2).buffer(-close / 2 + 0.05, join_style=2) if not sup.is_empty else sup
        fields = as_polys(slab.difference(supc)) if not supc.is_empty else as_polys(slab)
        hole_zone = unary_union([h.buffer(A.get('rd_zon', 0.8), join_style=2) for h in holes if h.area >= A.get('trapphus_min_area', 4.0)]) if holes else Polygon()
        cores = self._cores(zb, slab)
        pb_cover, hdf_cover = [], []
        pieces = [q for f in fields for q in as_polys(f.buffer(-0.02).buffer(0.02))]
        for fr in sorted(pieces, key=lambda g: (-g.centroid.y, g.centroid.x)):
            if fr.is_empty or fr.area < 0.3:
                continue
            # typ ur Structors ytor (största överlapp)
            zkind, zt_ = kind, t_el
            best = 0
            for kl, g in spolys:
                ov = fr.intersection(g).area
                if ov > 0.5 * fr.area and ov > best:
                    best = ov
                    zkind = {'HDF380': 'HDF', 'HDF270': 'HDF', 'PB_350': 'PB', 'PB_sankt': 'PB'}[kl]
                    zt_ = {'HDF380': 0.38, 'HDF270': 0.27, 'PB_350': 0.35, 'PB_sankt': t_el}[kl]
                    znote = {'HDF380': 'HDf 38 (Structor)', 'HDF270': 'HDf 27 (Structor)', 'PB_350': 'tjockare PB 350 (Structor)', 'PB_sankt': 'sänkt PB (Structor)'}[kl]
            if not best:
                znote = ''
            # spannriktning: kortaste kordan bland fältets egna kantriktningar
            cands = [(a, chord_span(fr, a, q=90)) for a in main_angles(fr)]
            ang, span = min(cands, key=lambda c: c[1])
            mind = rect_dims(fr.minimum_rotated_rectangle)[0]
            if not hole_zone.is_empty and fr.intersects(hole_zone) and 1.0 <= fr.area <= A.get('rd_max_falt', 18) and zkind == 'PB':
                ar = fr.area
                self.elements.append(Element(self.nid('RD'), 'RD', f'RD massiv {int(zt_ * 1000)}', plan, bygg, zb, span, mind, zt_, ar, ar,
                                             ar * zt_, 'massiv prefabplatta vid trapphus/hiss', fr))
                continue
            if mind < A.get('passbit_min', 1.2) - 0.05 or fr.area < 1.5:
                ar = fr.area
                self.elements.append(Element(self.nid('IG'), 'Bjälklag', f'Platsgjuten igjutning {int(zt_ * 1000)}', plan, bygg, zb, 0, 0, zt_,
                                             ar, ar, ar * zt_, 'smalt fält < passbit min, gjuts på plats', fr))
                continue
            pbmax, hdfmax = A['plattbarlag_max_spann'], A['hdf_max_spann']
            if zt_ >= 0.35 and zkind == 'PB':
                pbmax = A.get('plattbarlag_max_spann_350', 9.0)
            force = 'HDF' if zkind == 'HDF' else None

            def choose(L, force=force):
                if force != 'HDF' and L <= pbmax + 0.1:
                    return 'PB', A['plattbarlag_bredd'], A.get('passbit_min', 1.2), A['plattbarlag_max_langd']
                return ('HDF' if L <= hdfmax + 0.3 else 'HDF*'), 1.2, A.get('hdf_passbit_min', 0.6), hdfmax + 2

            pcs, cover, rest = lay_rect_planks(fr, ang, choose)
            for q in rest:
                ar = q.area
                self.elements.append(Element(self.nid('IG'), 'Bjälklag', f'Platsgjuten igjutning {int(zt_ * 1000)}', plan, bygg, zb, 0, 0, zt_,
                                             ar, ar, ar * zt_, 'rest som inte ryms i hela plattor/passbit', q))
            for typ, g, w, L in pcs:
                for g2, w2, L2 in cut_at_walls([(g, w, L)], cores, ang):
                    if typ == 'PB':
                        ttot = zt_
                        el = Element(self.nid('PB'), 'Plattbärlag', f'Plattbärlag 50 (tot {int(ttot * 1000)})' + (' passbit' if w2 < A['plattbarlag_bredd'] - 0.05 else ''),
                                     plan, bygg, zb, L2, w2, 0.05, g2.area, g2.area, g2.area * 0.05, f'spann {L2:.2f} m' + ('; ' + znote if znote else ''), g2)
                        el.tot_tjocklek = ttot
                    else:
                        th = zt_ if zkind == 'HDF' else (0.27 if L2 <= A.get('hdf27_max_spann', 10.5) else 0.32)
                        if th < 0.3 and L2 > A.get('hdf27_max_spann', 10.5) + 0.2:
                            typ = 'HDF*'
                        el = Element(self.nid('HD'), 'HDF', f'HDF {int(round(th * 1000))}' + (' passbit' if w2 < 1.15 else ''), plan, bygg, zb, L2, w2, th,
                                     g2.area, g2.area, g2.area * th * 0.55,
                                     f'spann {L2:.2f} m' + ('; ' + znote if znote else '; spann > plattbärlag') + (' (kontrollera, långt spann)' if typ == 'HDF*' else ''), g2)
                    self.elements.append(el)
            if 'PB' in cover:
                pb_cover.append((cover['PB'], zt_))
            for k, v in cover.items():
                if k.startswith('HDF'):
                    hdf_cover.append(v)
        by_t = collections.defaultdict(list)
        for g, tt in pb_cover:
            by_t[tt].append(g)
        for tt, gs in by_t.items():
            u = unary_union(gs)
            tp = tt - 0.05
            self.elements.append(Element(self.nid('PG'), 'Pågjutning', f'Pågjutning {int(round(tp * 1000))} på plattbärlag', plan, bygg,
                                         zb + 0.05, 0, 0, tp, u.area, u.area, u.area * tp, '', u))
        if hdf_cover and A.get('hdf_pagjutning', 0.05):
            u = unary_union(hdf_cover)
            pg = A.get('hdf_pagjutning', 0.05)
            self.elements.append(Element(self.nid('PG'), 'Pågjutning', f'Pågjutning {int(pg * 1000)} på HDF', plan, bygg,
                                         zb + 0.38, 0, 0, pg, u.area, u.area, u.area * pg, 'överkant HDF', u))

    def _hp_of_plan(self, name):
        m = re.match(r'(\w+) Plan (\d+)', name)
        return (m.group(1), int(m.group(2))) if m else None

    # ------------------------------------------------------------------ trappor
    def build_stairs(self):
        c = self.cfg['ifc']
        try:
            import ifcopenshell, ifcopenshell.util.element as ue
        except ImportError:
            return
        cache = c.get('trapp_cache')
        if cache and os.path.exists(cache):
            st = pickle.load(open(cache, 'rb'))
        else:
            f = ifcopenshell.open(os.path.join(self.base, c['fil']))
            st = []
            for s in f.by_type('IfcStair'):
                cont = ue.get_container(s)
                t = ue.get_type(s)
                st.append((cont.Name if cont else None, t.Name if t else s.Name, s.GlobalId))
            if cache:
                pickle.dump(st, open(cache, 'wb'))
        rules = self.cfg['vaningar']
        n = 0
        for storey, typ, gid in st:
            hp = hus_plan(storey, rules)
            if not hp or hp[1] is None:
                hp = (hp[0] if hp else 'B2', 9)
            if not re.search(self.cfg.get('trapp_typer', '.'), typ or ''):
                continue
            self.elements.append(Element(self.nid('TR'), 'Trappa', 'Trapplopp prefab', self.P(hp), self.byggnad(hp[0]), 0, 0, 0, 0, 0, 0, 0,
                                         typ or '', None))
            n += 1
        self.notes.append(f'{n} trapplopp ur A-modellen (IfcStair).')

    def storeys(self):
        z = {}
        for e in self.elements:
            if e.plan not in z or e.z < z[e.plan]:
                z[e.plan] = e.z
        return [(p, z[p], 3.0, None) for p in sorted(z, key=lambda p: (p[:2], z[p]))]

    def run(self):
        self.load()
        self.build_walls()
        self.build_beams_columns()
        self.build_slabs()
        self.build_stairs()
        return self

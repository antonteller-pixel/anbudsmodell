"""Gammeludden v2 – massiva RDF + SW, bärning endast på lägenhetsskiljande väggar.

Ändringar mot v1 (Anton 2026-11-28):
- Betongväggar som inte är lägenhetsskiljande tas bort (blir lätta väggar). Bärande innerväggar =
  lägenhetsskiljande väggar (gränsar mot en lägenhet, lager A-A-BOA) + kärnor (trapphus/hiss/schakt).
- Alla bärande väggar är stöd för bjälklaget: RDF-plattorna slutar ovanpå varje bärande vägg och en ny
  platta börjar på andra sidan. Fälten mellan bärlinjerna läggs med kortaste spann.
- Där en icke lgh-skiljande vägg tagits bort och spannet blir > 8,6 m läggs en balk (med pelare) mitt i fältet.
"""
import math, collections
from shapely.geometry import LineString, Point
from shapely.ops import unary_union
import forslag as F
from forslag import (A, D, Forslag, walls_in, outline, classify, cores, facade_edges, lines_of, ang, adiff,
                     extend, as_polys, split_line, chord_span, best_direction, lay_strips, grid_angles)

A['rdf_tjocklek'] = [(7.4, 0.25), (8.6, 0.30)]
A['mellanbalk'] = True
A['dorr_gap'] = 2.2


def lgh_boundary(p, hus):
    o = outline(p, hus)
    gs = [g for g in D[p].get('lgh', []) if g.intersects(o)]
    return unary_union([g.exterior for g in gs]) if gs else None


def merge_doors(lines, gap):
    """Slå ihop kolinjära bärande väggbitar över dörröppningar (gap <= gap)."""
    groups = []
    for cl in lines:
        a = ang(cl)
        ux, uy = math.cos(a), math.sin(a)
        (x1, y1), (x2, y2) = cl.coords[0], cl.coords[-1]
        off = -uy * x1 + ux * y1
        t0, t1 = sorted([ux * x1 + uy * y1, ux * x2 + uy * y2])
        groups.append([a, off, t0, t1, ux, uy])
    groups.sort(key=lambda g: (round(g[0], 1), round(g[1], 1), g[2]))
    changed = True
    while changed:
        changed = False
        out = []
        for g in groups:
            for m in out:
                if adiff(m[0], g[0]) < 0.05 and abs(m[1] - g[1]) < 0.15 and g[2] <= m[3] + gap and g[3] >= m[2] - gap:
                    m[2], m[3] = min(m[2], g[2]), max(m[3], g[3])
                    changed = True
                    break
            else:
                out.append(list(g))
        groups = out
    res = []
    for a, off, t0, t1, ux, uy in groups:
        nx, ny = -uy, ux
        res.append(LineString([(ux * t0 + nx * off, uy * t0 + ny * off), (ux * t1 + nx * off, uy * t1 + ny * off)]))
    return res


class ForslagV2(Forslag):
    def build_walls(self):
        self.vaggstat = []
        for hus, plans in A['betongplan'].items():
            for p in plans:
                z = A['z'][hus][p]
                h = A['vaningshojd']
                o = outline(p, hus)
                for e in facade_edges(o.simplify(0.2), 0.3):
                    for s in split_line(e, A['sw_maxlangd']):
                        br = s.length * h
                        op = br * (A['oppningsandel_entre'] if p == '10' and hus != 'Hus 3' else A['oppningsandel'])
                        self.add(id=self.nid('SW'), kategori='Yttervägg', typ='SW sandwich, bärande innerskiva 150',
                                 plan=p, byggnad=hus, z=z, langd=s.length, bredd=A['sw_tjocklek'], hojd=h,
                                 area=br, area_netto=br - op, volym=(br - op) * A['sw_tjocklek'], geom=s)
                lb = lgh_boundary(p, hus)
                lbz = lb.buffer(0.4) if lb is not None else None
                bear = []
                stat = collections.Counter()
                cls = classify(p, hus)
                kinds = []
                for cl, t, k in cls:
                    lgh = lbz is not None and cl.intersection(lbz).length >= 0.6 * cl.length
                    kinds.append('karna' if k == 'karna' else ('lgh' if lgh else 'utgar'))
                # Ta bort alla icke lgh-skiljande väggar. Om ett fält då får plattor > 8,6 m: behåll den
                # borttagna vägg i fältet som bäst delar spannet (girigt, en i taget).
                skip = []
                for _it in range(40):
                    base = merge_doors([cl for (cl, t, k), kd in zip(cls, kinds) if kd != 'utgar'], A['dorr_gap'])
                    base = F.close_gaps(base, o, maxext=2.5)
                    worst = None
                    for f, Lmx, a in self.test_fields(p, hus, base):
                        if Lmx > 8.6 and not any(f.buffer(-0.2).contains(q) for q in skip):
                            if worst is None or Lmx > worst[1]:
                                worst = (f, Lmx, a)
                    if worst is None:
                        break
                    f, Lmx, a = worst
                    cand = [(cl.length * abs(math.sin(ang(cl) - a + math.pi / 2)), i) for i, (cl, t, k) in enumerate(cls)
                            if kinds[i] == 'utgar' and cl.intersection(f.buffer(0.3)).length > 0.5 * cl.length]
                    cand = [c for c in cand if c[0] > 0.8]
                    if not cand:
                        skip.append(f.representative_point())
                        continue
                    kinds[max(cand)[1]] = 'behalls'
                for (cl, t, k), kd in zip(cls, kinds):
                    if kd == 'karna':
                        typ, kat, kind = 'Bärande innervägg betong 200 (kärna: trapphus/hiss/schakt)', 'Innervägg', 'karna'
                    elif kd == 'lgh':
                        typ, kat, kind = 'Bärande innervägg betong 200 (lägenhetsskiljande)', 'Innervägg', 'lgh'
                    elif kd == 'behalls':
                        typ, kat, kind = 'Bärande innervägg betong 200 (ej lgh-skiljande, behålls för spannet)', 'Innervägg', 'behalls'
                    else:
                        typ, kat, kind = 'Utgår: icke lgh-skiljande betongvägg (blir lätt vägg)', 'Innervägg utgår', 'utgar'
                    stat[kind] += cl.length
                    bar = kat == 'Innervägg'
                    self.add(id=self.nid('IV' if bar else 'UV'), kategori=kat, typ=typ, plan=p, byggnad=hus, z=z,
                             langd=cl.length, bredd=A['vagg_bar'] if bar else 0.0, hojd=h - 0.25,
                             area=cl.length * (h - 0.25), area_netto=cl.length * (h - 0.25),
                             volym=cl.length * (h - 0.25) * (A['vagg_bar'] if bar else 0), anm=k, geom=cl)
                    if bar:
                        bear.append(cl)
                lines = merge_doors(bear, A['dorr_gap'])
                # förläng ändarna lite så att de når fasad / anslutande vägg (sluter fälten)
                self.kept[(p, hus)] = F.close_gaps(lines, o, maxext=2.5)
                self.vaggstat.append(dict(hus=hus, plan=p, idag_barande_m=round(sum(stat.values()), 1),
                                          lgh_skiljande_m=round(stat['lgh'], 1), karna_m=round(stat['karna'], 1),
                                          ej_lgh_behalls_m=round(stat['behalls'], 1), utgar_m=round(stat['utgar'], 1),
                                          barande_kvar_m=round(stat['lgh'] + stat['karna'] + stat['behalls'], 1)))

    def test_fields(self, p, hus, lines):
        o = outline(p, hus)
        hiss, tr = cores(p, hus)
        holes = unary_union([h.buffer(0.05) for h in hiss] + [t.minimum_rotated_rectangle for t in tr])
        sl = facade_edges(o) + [l for cl in lines for l in lines_of(extend(cl, 0.25).intersection(o.buffer(0.05)))]
        sl += [e for h in hiss for e in facade_edges(h)]
        sup = unary_union([l.buffer(0.1, cap_style=2) for l in sl])
        grid = grid_angles(o, 4.0)
        out = []
        for f in as_polys(o.difference(holes).difference(sup)):
            if f.area > 0.5:
                a, span = best_direction(f, grid)
                st = lay_strips(f, a, A['rdf_bredd'], min_area=0.3, Lmax=A['rdf_maxlangd'])
                out.append((f, max((L for _, _, L in st), default=0), a))
        return out

    def build_slabs(self):
        for hus, plans in A['betongplan'].items():
            for p in plans:
                o = outline(p, hus)
                zt = A['z'][hus][p] + A['vaningshojd']
                hiss, tr = cores(p, hus)
                holes = unary_union([h.buffer(0.05) for h in hiss] + [t.minimum_rotated_rectangle for t in tr])
                slab = o.difference(holes)
                grid = grid_angles(o, 4.0)
                sup_lines = facade_edges(o) + [l for cl in self.kept[(p, hus)] for l in lines_of(extend(cl, 0.25).intersection(o.buffer(0.05)))]
                sup_lines += [e for h in hiss for e in facade_edges(h)]
                # överföringsbalkar under bärande väggar i planet ovan är också stöd
                sup_lines += [l for e in self.elements if e.kategori == 'Balk' and e.plan == p and e.byggnad == hus
                              for l in lines_of(extend(e.geom, 0.25).intersection(o.buffer(0.05)))]
                self._sup_lines = sup_lines
                self._fac_n = len(facade_edges(o))
                sup = unary_union([l.buffer(0.1, cap_style=2) for l in sup_lines])
                for f in as_polys(slab.difference(sup)):
                    if f.area > 0.5:
                        self.layout(p, hus, f, zt, grid, 0)

    def layout(self, p, hus, f, zt, grid, depth):
        # kortaste spann mellan stöd; plattan slutar alltid vid fältets kant (= bärande vägg/fasad)
        a, span = best_direction(f, grid)
        self._dir = (a, span)
        return Forslag.layout(self, p, hus, f, zt, grid, depth)


# v1:s layout väljer riktning själv; i v2 vill vi kortaste spann -> byt ut riktningsvalet
def _layout_v2(self, p, hus, f, zt, grid, depth):
    a, span = best_direction(f, grid)
    strips = lay_strips(f, a, A['rdf_bredd'], min_area=0.3, Lmax=A['rdf_maxlangd'])
    if max((L for _, _, L in strips), default=0) > 8.6 and depth < 2 and f.area > 25:
        longu = unary_union([q for q, w_, L_ in strips if L_ > 8.6]).buffer(0.05)
        c = longu.centroid
        ux, uy = math.cos(a), math.sin(a)
        beam = LineString([(c.x - uy * 200, c.y + ux * 200), (c.x + uy * 200, c.y - ux * 200)]).intersection(f).intersection(longu)
        bl = [l for l in lines_of(beam) if l.length > 0.5]
        if bl:
            for l in bl:
                self.add(id=self.nid('B'), kategori='Balk', typ='Balk 500x500 där vägg tagits bort (stort fält)', plan=p,
                         byggnad=hus, z=zt - 0.25 - 0.5, langd=l.length, bredd=0.5, hojd=0.5, volym=l.length * 0.25,
                         anm=f'fältspann {span:.1f} m', geom=l)
                self._sup_lines.append(l)
                nP = max(0, math.ceil(l.length / 7.2) - 1)
                for k in range(1, nP + 1):
                    P = l.interpolate(k / (nP + 1), normalized=True)
                    self.add(id=self.nid('P'), kategori='Pelare', typ='Pelare 300x300', plan=p, byggnad=hus,
                             z=A['z'][hus][p], bredd=0.3, hojd=A['vaningshojd'] - 0.75, langd=0.3, volym=0.2, geom=P)
            for q in as_polys(f.difference(unary_union([l.buffer(0.1, cap_style=2) for l in bl]))):
                if q.area > 0.5:
                    _layout_v2(self, p, hus, q, zt, grid, depth + 1)
            return
    t0 = next((tt for s, tt in A['rdf_tjocklek'] if span <= s), 0.32)
    self.fields.append((p, hus, f, span, a, t0))
    for poly, w, L in strips:
        t = next((tt for s_, tt in A['rdf_tjocklek'] if L <= s_ + 0.2), 0.32)
        typ_ = f'Massiv RDF {int(t * 1000)}' + (' (spann > 8,6 m, kontrollera)' if t > 0.31 else '')
        self.add(id=self.nid('RDF'), kategori='RDF massiv', typ=typ_, plan=p, byggnad=hus, z=zt - t, langd=L, bredd=w,
                 hojd=t, area=poly.area, area_netto=poly.area, volym=poly.area * t,
                 anm=f'spann {L:.1f} m mellan bärlinjer' + (' passbit' if w < A['rdf_bredd'] - 0.05 else ''), geom=poly)


ForslagV2.layout = _layout_v2

if __name__ == '__main__':
    import pandas as pd
    m = ForslagV2().run()
    print(pd.DataFrame(m.vaggstat).to_string())
    df = pd.DataFrame([e.row() for e in m.elements])
    print(df.groupby(['kategori', 'typ']).agg(n=('id', 'count'), L=('langd', 'sum'), A=('area', 'sum')).round(1).to_string())

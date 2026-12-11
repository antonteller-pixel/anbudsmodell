"""Översätter vår anbudsmodell (IFC skriven av export.write_ifc) till ett enkelt
JSON-format som Tekla-bryggan (tools/tekla-mcp) bygger riktiga Tekla-element av.

Varför inte bara IFC in i Tekla? IFC-referensmodell eller IFC object converter
ger geometri, men vi vill styra Teklas egna parametrar: elementtyp (panel,
balk, pelare, platta), profil, material, klass, namn, fas och UDA:er. Det här
formatet beskriver varje element parametriskt (mittlinje + tjocklek + höjd,
eller kontur + tjocklek) så att bryggan kan skapa dem med Tekla Open API.

Kör:  python3 -m anbud.tekla_json <anbudsmodell.ifc> <ut.json> [--byggnad "Bärnstenen 1"] [--plan "B1 Plan 10"]

Koordinater skrivs i millimeter, relativt `origin_m` (modellens minsta x/y),
eftersom SWEREF-koordinater (155 000 / 6 592 000 m) blir opraktiska i Tekla.
"""
import json, math, sys, collections
import numpy as np

# kategori (ur Anbud-psetets ElementID-prefix eller IFC-klass) -> Tekla-inställningar.
# Klassnummer styr färg i Tekla; ändra fritt efter företagets standard.
TEKLA_DEFAULTS = {
    'wall_inner':  {'kind': 'panel',  'class': '1', 'prefix': 'IV'},
    'wall_outer':  {'kind': 'panel',  'class': '2', 'prefix': 'YV'},
    'beam':        {'kind': 'beam',   'class': '3', 'prefix': 'B'},
    'column':      {'kind': 'column', 'class': '4', 'prefix': 'P'},
    'plank':       {'kind': 'slab',   'class': '5', 'prefix': 'PB'},
    'hdf':         {'kind': 'slab',   'class': '6', 'prefix': 'HD'},
    'slab':        {'kind': 'slab',   'class': '7', 'prefix': 'BJ'},
    'balcony':     {'kind': 'slab',   'class': '8', 'prefix': 'BK'},
}


def _mat(place):
    import ifcopenshell.util.placement as up
    return up.get_local_placement(place) if place else np.eye(4)


def _axis2(pos):
    import ifcopenshell.util.placement as up
    return up.get_axis2placement(pos) if pos else np.eye(4)


def _solid(el):
    for rep in (el.Representation.Representations if el.Representation else []):
        for it in rep.Items:
            if it.is_a('IfcExtrudedAreaSolid') and it.SweptArea.is_a('IfcArbitraryClosedProfileDef'):
                return it
    return None


def _footprint(el, solid):
    """Världskoordinater (m) för profilens hörn, underkant z och extruderingsdjup."""
    curve = solid.SweptArea.OuterCurve
    pts = [p.Coordinates for p in curve.Points] if curve.is_a('IfcPolyline') else \
        [tuple(c) for c in curve.Points.CoordList]
    if len(pts) > 1 and np.allclose(pts[0], pts[-1]):
        pts = pts[:-1]
    M = _mat(el.ObjectPlacement) @ _axis2(solid.Position)
    w = [(M @ np.array([p[0], p[1], 0.0, 1.0]))[:3] for p in pts]
    return [(float(x), float(y)) for x, y, _ in w], float(w[0][2]), float(solid.Depth)


def _centerline(fp):
    """Rektangel (4 hörn) -> (start, slut, bredd) längs långa sidan, mittlinje."""
    a, b, c, d = [np.array(p) for p in fp[:4]]
    if np.linalg.norm(b - a) >= np.linalg.norm(c - b):
        s, e, w = (a + d) / 2, (b + c) / 2, np.linalg.norm(d - a)
    else:
        s, e, w = (a + b) / 2, (d + c) / 2, np.linalg.norm(b - a)
    return s, e, float(w)


def _category(el, ps):
    cls, eid, ot = el.is_a(), (ps.get('ElementID') or ''), (el.ObjectType or '')
    if cls == 'IfcWall':
        return 'wall_inner' if el.PredefinedType == 'SOLIDWALL' else 'wall_outer'
    if cls == 'IfcBeam':
        return 'beam'
    if cls == 'IfcColumn':
        return 'column'
    if cls == 'IfcPlate':
        return 'plank'
    if 'Balkong' in ot or eid.startswith('BK'):
        return 'balcony'
    if eid.startswith('HD') or 'HDF' in (ps.get('Typ') or ''):
        return 'hdf'
    return 'slab'


def convert(ifc_path, byggnad=None, plan=None, material='C30/37'):
    import ifcopenshell, ifcopenshell.util.element as ue
    f = ifcopenshell.open(ifc_path)
    rows, skipped = [], collections.Counter()
    for el in f.by_type('IfcElement'):
        if el.is_a('IfcOpeningElement'):
            continue
        ps = ue.get_psets(el).get('Anbud', {})
        if byggnad and ps.get('Byggnad') != byggnad:
            continue
        if plan and ps.get('Plan') != plan:
            continue
        solid = _solid(el)
        if solid is None:
            skipped[el.is_a()] += 1
            continue
        fp, z, depth = _footprint(el, solid)
        cat = _category(el, ps)
        d = TEKLA_DEFAULTS[cat]
        r = {'id': ps.get('ElementID') or el.Name, 'kind': d['kind'], 'category': cat,
             'name': ps.get('Typ') or el.Name or '', 'class': d['class'], 'prefix': d['prefix'],
             'material': material, 'plan': ps.get('Plan', ''), 'building': ps.get('Byggnad', ''),
             'guid': el.GlobalId}
        if d['kind'] in ('panel', 'beam'):
            s, e, w = _centerline(fp)
            r.update(start=[*s, z], end=[*e, z], thickness=w, height=depth)
            if d['kind'] == 'panel':
                r['openings'] = _openings(el, s, e, z)
        elif d['kind'] == 'column':
            xs, ys = zip(*fp)
            r.update(base=[sum(xs) / len(xs), sum(ys) / len(ys), z], height=depth,
                     width=max(xs) - min(xs), depth=max(ys) - min(ys))
        else:
            r.update(contour=[[x, y, z] for x, y in fp], thickness=depth)
        rows.append(r)
    return rows, skipped


def _openings(wall, s, e, z0):
    """Öppningar som (avstånd längs väggen från start, bredd, bröstning, höjd) i meter."""
    out = []
    u = (e - s) / max(np.linalg.norm(e - s), 1e-9)
    for rel in wall.HasOpenings:
        op = rel.RelatedOpeningElement
        solid = _solid(op)
        if solid is None:
            continue
        fp, z, depth = _footprint(op, solid)
        proj = [float(np.dot(np.array(p) - s, u)) for p in fp]
        out.append([min(proj), max(proj) - min(proj), z - z0, depth])
    return out


def to_mm(rows):
    xs = [p[0] for r in rows for p in (r.get('contour') or [r.get('start') or r.get('base')])]
    ys = [p[1] for r in rows for p in (r.get('contour') or [r.get('start') or r.get('base')])]
    ox, oy = math.floor(min(xs)), math.floor(min(ys))

    def P(p):
        return [round((p[0] - ox) * 1000, 1), round((p[1] - oy) * 1000, 1), round(p[2] * 1000, 1)]

    for r in rows:
        for k in ('start', 'end', 'base'):
            if k in r:
                r[k] = P(r[k])
        if 'contour' in r:
            r['contour'] = [P(p) for p in r['contour']]
        for k in ('thickness', 'height', 'width', 'depth'):
            if k in r:
                r[k] = round(r[k] * 1000, 1)
        if 'openings' in r:
            r['openings'] = [[round(v * 1000, 1) for v in o] for o in r['openings']]
    return (ox, oy)


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
    ifc, out = args[0], args[1]
    rows, skipped = convert(ifc, byggnad=opt.get('byggnad'), plan=opt.get('plan'),
                            material=opt.get('material', 'C30/37'))
    origin = to_mm(rows)
    doc = {'format': 'anbud-tekla/1', 'units': 'mm', 'origin_m': origin, 'source': ifc.split('/')[-1],
           'counts': dict(collections.Counter(r['category'] for r in rows)), 'elements': rows}
    with open(out, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, ensure_ascii=False)
    print(json.dumps(doc['counts'], ensure_ascii=False), 'överhoppade:', dict(skipped), '->', out)


if __name__ == '__main__':
    main(sys.argv[1:])

"""IFC anpassad för Teklas IFC object converter (IFC -> riktiga Tekla-delar).

Principer (Tekla Structures "Convert IFC objects into native Tekla Structures objects"):
- en enda Body-representation per objekt (flera representationer stöds inte)
- SweptSolid: väggar/balkar = rektangelprofil extruderad längs elementets axel (blir parametrisk
  profil, t.ex. 200*2770), pelare = profil extruderad vertikalt, plattor = polygon extruderad uppåt
- ingen profilförskjutning: profilen ligger centrerad på placeringens origo
- material (IfcMaterial) och egenskaper i Pset "Anbud_Tekla" + Name/Tag/ObjectType
- lokalt origo (stora SWEREF-koordinater flyttas), förskjutningen står i IfcSite/IfcMapConversion
- IFC4 (Tekla 2026+) eller IFC2X3 (äldre versioner konverterar bara 2x3)
Enheter: millimeter.
"""
import math, re, time
import ifcopenshell, ifcopenshell.guid

MATERIAL = {'prefab': 'C40/50', 'platsgjutet': 'C30/37', 'stal': 'S355J2H'}


def _mm(v):
    return float(round(v * 1000.0, 1))


def material_for(e):
    t = e.typ.lower()
    if 'vkr' in t or 'stål' in t and 'betong' not in t:
        return MATERIAL['stal']
    if e.kategori in ('Pågjutning', 'Bjälklag') or 'platsgjut' in t:
        return MATERIAL['platsgjutet']
    return MATERIAL['prefab']


def column_profile(e):
    """-> (kind, dims_mm, name)"""
    t = e.typ
    m = re.search(r'VKR\s*(\d+)x(\d+)x([\d.]+)', t)
    if m:
        a, b, s = float(m[1]), float(m[2]), float(m[3])
        return 'rhs', (a, b, s), f'VKR{m[1]}X{m[2]}X{m[3]}'
    m = re.search(r'RP\s*(\d+)x(\d+)', t)
    if m:
        a, b = float(m[1]), float(m[2])
        return 'rect', (a, b), f'{int(b)}*{int(a)}'
    m = re.search(r'Pelare\s*(\d+)\s*mm', t)
    if m:
        d = float(m[1])
        return 'circ', (d,), f'D{int(d)}'
    d = round(max(e.bredd, 0.15) * 1000)
    return 'rect', (d, d), f'{d}*{d}'


def dominant_angle(elements):
    """Dominerande väggriktning (mod 90°), längdviktad."""
    acc = {}
    for e in elements:
        if e.kategori in ('Yttervägg', 'Innervägg') and e.geom is not None:
            (x1, y1), (x2, y2) = e.geom.coords[0], e.geom.coords[-1]
            a = round(math.degrees(math.atan2(y2 - y1, x2 - x1)) % 90.0)
            acc[a] = acc.get(a, 0) + e.langd
    return math.radians(max(acc, key=acc.get)) if acc else 0.0


class Writer:
    def __init__(self, schema, projekt, site, building, origin):
        self.f = f = ifcopenshell.file(schema=schema)
        self.schema = schema
        self.ox, self.oy = origin
        person = f.createIfcPerson(None, 'Anbudsmodell', None)
        org = f.createIfcOrganization(None, 'Anbudsmodell', None)
        po = f.createIfcPersonAndOrganization(person, org)
        app = f.createIfcApplication(org, '1.0', 'anbud/tekla_ifc.py', 'anbudsmodell')
        self.oh = f.createIfcOwnerHistory(po, app, None, 'ADDED', None, None, None, int(time.time()))
        self.O = f.createIfcCartesianPoint((0.0, 0.0, 0.0))
        self.Z = f.createIfcDirection((0.0, 0.0, 1.0))
        self.X = f.createIfcDirection((1.0, 0.0, 0.0))
        wcs = f.createIfcAxis2Placement3D(self.O, self.Z, self.X)
        self.ctx = f.createIfcGeometricRepresentationContext(None, 'Model', 3, 1e-5, wcs, None)
        self.body = f.createIfcGeometricRepresentationSubContext('Body', 'Model', None, None, None, None, self.ctx, None, 'MODEL_VIEW', None)
        units = [f.createIfcSIUnit(None, 'LENGTHUNIT', 'MILLI', 'METRE'),
                 f.createIfcSIUnit(None, 'AREAUNIT', None, 'SQUARE_METRE'),
                 f.createIfcSIUnit(None, 'VOLUMEUNIT', None, 'CUBIC_METRE'),
                 f.createIfcSIUnit(None, 'PLANEANGLEUNIT', None, 'RADIAN')]
        self.proj = f.createIfcProject(self.g(), self.oh, projekt, None, None, None, None, [self.ctx], f.createIfcUnitAssignment(units))
        self.site_pl = f.createIfcLocalPlacement(None, wcs)
        self.site = f.createIfcSite(self.g(), self.oh, site, f'Lokalt origo = SWEREF 99 18 00 E {self.ox:.3f} N {self.oy:.3f}',
                                    None, self.site_pl, None, None, 'ELEMENT', None, None, None, None, None)
        self.bld_pl = f.createIfcLocalPlacement(self.site_pl, wcs)
        self.bld = f.createIfcBuilding(self.g(), self.oh, building, None, None, self.bld_pl, None, None, 'ELEMENT', None, None, None)
        self.rel_agg(self.proj, [self.site])
        self.rel_agg(self.site, [self.bld])
        if schema != 'IFC2X3':
            crs = f.createIfcProjectedCRS('EPSG:3011', 'SWEREF 99 18 00', None, None, None, None, None)
            f.createIfcMapConversion(self.ctx, crs, self.ox * 1000.0, self.oy * 1000.0, 0.0, None, None, None)
        self.storeys, self.contained, self.mats = {}, {}, {}
        self.mat_rel = {}

    def g(self):
        return ifcopenshell.guid.new()

    def rel_agg(self, parent, kids):
        self.f.createIfcRelAggregates(self.g(), self.oh, None, None, parent, kids)

    def storey(self, name, z):
        if name not in self.storeys:
            pl = self.f.createIfcLocalPlacement(self.bld_pl, self.f.createIfcAxis2Placement3D(
                self.f.createIfcCartesianPoint((0.0, 0.0, _mm(z))), self.Z, self.X))
            s = self.f.createIfcBuildingStorey(self.g(), self.oh, name, None, None, pl, None, None, 'ELEMENT', _mm(z))
            self.rel_agg(self.bld, [s])
            self.storeys[name] = (s, pl, z)
            self.contained[name] = []
        return self.storeys[name]

    def placement(self, stname, x, y, z, axis, ref):
        s, spl, sz = self.storeys[stname]
        f = self.f
        a3 = f.createIfcAxis2Placement3D(
            f.createIfcCartesianPoint((_mm(x - self.ox), _mm(y - self.oy), _mm(z - sz))),
            f.createIfcDirection(tuple(float(v) for v in axis)), f.createIfcDirection(tuple(float(v) for v in ref)))
        return f.createIfcLocalPlacement(spl, a3)

    def shape(self, solid):
        f = self.f
        rep = f.createIfcShapeRepresentation(self.body, 'Body', 'SweptSolid', [solid])
        return f.createIfcProductDefinitionShape(None, None, [rep])

    def extrude(self, profile, depth):
        f = self.f
        return f.createIfcExtrudedAreaSolid(profile, f.createIfcAxis2Placement3D(self.O, self.Z, self.X), self.Z, float(depth))

    def rect(self, name, xdim, ydim):
        f = self.f
        return f.createIfcRectangleProfileDef('AREA', name, f.createIfcAxis2Placement2D(f.createIfcCartesianPoint((0.0, 0.0)), None),
                                             float(xdim), float(ydim))

    def material(self, el, name):
        if name not in self.mats:
            self.mats[name] = self.f.createIfcMaterial(name) if self.schema == 'IFC2X3' else self.f.createIfcMaterial(name, None, 'Concrete' if name.startswith('C') else 'Steel')
            self.mat_rel[name] = []
        self.mat_rel[name].append(el)

    def props(self, el, d, pset='Anbud_Tekla'):
        f = self.f
        ps = []
        for k, v in d.items():
            if v is None or v == '':
                continue
            if isinstance(v, bool):
                val = f.createIfcBoolean(v)
            elif isinstance(v, (int, float)):
                val = f.createIfcReal(float(round(v, 3)))
            else:
                val = f.createIfcLabel(str(v)[:255])
            ps.append(f.createIfcPropertySingleValue(k, None, val, None))
        p = f.createIfcPropertySet(self.g(), self.oh, pset, None, ps)
        f.createIfcRelDefinesByProperties(self.g(), self.oh, None, None, [el], p)

    def add(self, stname, cls, e, placement, shape, ptype):
        f = self.f
        name = e.typ[:60]
        args = dict(GlobalId=self.g(), OwnerHistory=self.oh, Name=name, Description=e.anm[:120] or None,
                    ObjectType=e.kategori, ObjectPlacement=placement, Representation=shape, Tag=e.id)
        if self.schema != 'IFC2X3' or cls == 'IfcSlab':
            args['PredefinedType'] = ptype
        el = f.create_entity(cls, **args)
        self.contained[stname].append(el)
        return el

    def finish(self, path):
        f = self.f
        for name, (s, _, _) in self.storeys.items():
            if self.contained[name]:
                f.createIfcRelContainedInSpatialStructure(self.g(), self.oh, None, None, self.contained[name], s)
        for name, els in self.mat_rel.items():
            f.createIfcRelAssociatesMaterial(self.g(), self.oh, None, None, els, self.mats[name])
        f.write(path)


def write(model, path, schema='IFC4', byggnad=None, plans=None, origin=None, med_oppningar=True):
    E = [e for e in model.elements if e.geom is not None
         and (byggnad is None or e.byggnad == byggnad) and (plans is None or e.plan in plans)]
    if origin is None:
        xs = [c[0] for e in E for c in (e.geom.exterior.coords if e.geom.geom_type == 'Polygon' else e.geom.coords if e.geom.geom_type != 'MultiPolygon' else [])]
        ys = [c[1] for e in E for c in (e.geom.exterior.coords if e.geom.geom_type == 'Polygon' else e.geom.coords if e.geom.geom_type != 'MultiPolygon' else [])]
        origin = (math.floor(min(xs) / 10) * 10, math.floor(min(ys) / 10) * 10)
    W = Writer(schema, model.cfg['projekt'] + ' – Tekla-test', model.cfg.get('fastighet', ''), byggnad or model.cfg.get('byggnad', ''), origin)
    for p in sorted({e.plan for e in E}):
        W.storey(p, min(e.z for e in E if e.plan == p))
    col_ang = dominant_angle(E)
    stat = {}

    def base_props(e, **extra):
        d = {'Elementtyp': e.typ, 'Littera': e.id, 'Kategori': e.kategori, 'Plan': e.plan, 'Byggnad': e.byggnad,
             'Langd': round(e.langd, 3), 'Bredd': round(e.bredd, 3), 'Hojd': round(e.hojd, 3),
             'AreaBrutto': round(e.area, 2), 'AreaNetto': round(e.area_netto, 2), 'Volym': round(e.volym, 3),
             'Barande': getattr(e, 'barande', '') or '', 'Anm': e.anm, 'Material': material_for(e)}
        d.update(extra)
        return d

    def linear(e, cls, ptype, w, h, z_bottom, line=None):
        """Rektangelprofil (h x w) extruderad längs linjen, profil centrerad (höjdled via placering)."""
        line = line or e.geom
        (x1, y1), (x2, y2) = line.coords[0], line.coords[-1]
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 0.02 or w <= 0 or h <= 0:
            return None
        c, s = (x2 - x1) / L, (y2 - y1) / L
        pl = W.placement(e.plan, x1, y1, z_bottom + h / 2, (c, s, 0.0), (0.0, 0.0, 1.0))
        hm, wm = round(h * 1000), round(w * 1000)
        prof = W.rect(f'{hm}*{wm}', _mm(h), _mm(w))
        el = W.add(e.plan, cls, e, pl, W.shape(W.extrude(prof, _mm(L))), ptype)
        return el, (x1, y1, c, s, L)

    def slab(e, cls, ptype, poly, t, z_bottom, objtype=None):
        poly = poly.simplify(0.005)
        pts = list(poly.exterior.coords)[:-1]
        if len(pts) < 3 or t <= 0:
            return None
        x0, y0 = pts[0]
        pl = W.placement(e.plan, x0, y0, z_bottom, (0, 0, 1), (1, 0, 0))
        f = W.f
        cps = [f.createIfcCartesianPoint((_mm(x - x0), _mm(y - y0))) for x, y in pts]
        prof = f.createIfcArbitraryClosedProfileDef('AREA', f'PL{round(t * 1000)}', f.createIfcPolyline(cps + [cps[0]]))
        el = W.add(e.plan, cls, e, pl, W.shape(W.extrude(prof, _mm(t))), ptype)
        if objtype:
            el.ObjectType = objtype
        return el

    for e in E:
        k = e.kategori
        els = []
        if k in ('Yttervägg', 'Innervägg'):
            r = linear(e, 'IfcWall', 'SOLIDWALL' if k == 'Innervägg' else 'ELEMENTEDWALL', e.bredd, e.hojd, e.z)
            if r:
                el, (x1, y1, c, s, L) = r
                els.append(el)
                if med_oppningar:
                    for off, w, sill, oh in getattr(e, 'openings', []) or []:
                        off, w, sill, oh = float(off), float(w), float(sill), float(oh)
                        if w < 0.05 or oh < 0.05:
                            continue
                        f = W.f
                        T = e.bredd + 0.1
                        # öppningens placering relativt väggens: lokal z längs väggen, lokal x uppåt
                        a3 = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((_mm(sill + oh / 2 - e.hojd / 2), 0.0, _mm(off))), None, None)
                        opl = f.createIfcLocalPlacement(el.ObjectPlacement, a3)
                        prof = W.rect('Öppning', _mm(oh), _mm(T))
                        op = f.create_entity('IfcOpeningElement', GlobalId=W.g(), OwnerHistory=W.oh, Name='Öppning',
                                             ObjectPlacement=opl, Representation=W.shape(W.extrude(prof, _mm(w))),
                                             **({} if W.schema == 'IFC2X3' else {'PredefinedType': 'OPENING'}))
                        f.createIfcRelVoidsElement(W.g(), W.oh, None, None, el, op)
                        stat['Öppningar'] = stat.get('Öppningar', 0) + 1
                W.props(el, {'LoadBearing': getattr(e, 'barande', '') == 'bärande' or k == 'Yttervägg',
                             'IsExternal': k == 'Yttervägg'}, 'Pset_WallCommon')
        elif k == 'Balk':
            r = linear(e, 'IfcBeam', 'BEAM', e.bredd, e.hojd, e.z)
            if r:
                els.append(r[0])
        elif k.startswith('Pelare'):
            kind, dims, pname = column_profile(e)
            f = W.f
            ref = (math.cos(col_ang), math.sin(col_ang), 0.0)
            pl = W.placement(e.plan, e.geom.x, e.geom.y, e.z, (0, 0, 1), ref)
            p2 = f.createIfcAxis2Placement2D(f.createIfcCartesianPoint((0.0, 0.0)), None)
            if kind == 'rect':
                prof = W.rect(pname, dims[0], dims[1])
            elif kind == 'circ':
                prof = f.createIfcCircleProfileDef('AREA', pname, p2, dims[0] / 2)
            else:
                prof = f.createIfcRectangleHollowProfileDef('AREA', pname, p2, dims[0], dims[1], dims[2], None, None)
            el = W.add(e.plan, 'IfcColumn', e, pl, W.shape(W.extrude(prof, _mm(e.hojd))), 'COLUMN')
            els.append(el)
        elif k in ('Plattbärlag', 'HDF', 'RD', 'Balkong', 'Bjälklag', 'Pågjutning'):
            polys = [e.geom] if e.geom.geom_type == 'Polygon' else list(getattr(e.geom, 'geoms', []))
            for pg in polys:
                if k == 'Balkong':
                    el = slab(e, 'IfcSlab', 'USERDEFINED', pg, e.hojd, e.z, 'Balkongplatta')
                elif k == 'Plattbärlag':
                    el = slab(e, 'IfcSlab', 'USERDEFINED', pg, e.hojd, e.z, 'Plattbärlag')
                elif k == 'HDF':
                    el = slab(e, 'IfcSlab', 'USERDEFINED', pg, e.hojd, e.z, 'HDF')
                else:
                    el = slab(e, 'IfcSlab', 'FLOOR', pg, e.hojd, e.z)
                if el is not None:
                    els.append(el)
        for el in els:
            W.material(el, material_for(e))
            extra = {'TotTjocklek': getattr(e, 'tot_tjocklek', None)}
            W.props(el, base_props(e, **{a: b for a, b in extra.items() if b}))
            stat[k] = stat.get(k, 0) + 1
    W.finish(path)
    return stat, origin

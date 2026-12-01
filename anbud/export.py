"""Export av anbudsmodellen: mängdlista (CSV/XLSX/JSON), rapport (Markdown), plan-PNG och IFC."""
import os, json, math, collections
import pandas as pd
from shapely.geometry import LineString, Polygon, Point

from .debugplot import plot


def dataframe(model):
    rows = []
    for e in model.elements:
        r = e.row()
        r['antal'] = 1
        r['plattor_st'] = getattr(e, 'antal_plattor', 0)
        rows.append(r)
    return pd.DataFrame(rows)


def summary(df):
    g = df.groupby(['kategori', 'typ']).agg(antal=('antal', 'sum'), plattor_st=('plattor_st', 'sum'),
                                            langd_m=('langd', 'sum'), area_brutto_m2=('area', 'sum'),
                                            area_netto_m2=('area_netto', 'sum'), betong_m3=('volym', 'sum')).round(1)
    return g.reset_index()


def per_plan(df):
    d = df.copy()
    d['nyckel'] = d['kategori'] + ' | ' + d['typ']
    st = d.pivot_table(index='nyckel', columns='plan', values='antal', aggfunc='sum', fill_value=0)
    ar = d.pivot_table(index='nyckel', columns='plan', values='area_netto', aggfunc='sum', fill_value=0).round(0)
    return st, ar


def write_tables(model, outdir):
    os.makedirs(outdir, exist_ok=True)
    df = dataframe(model)
    df.to_csv(os.path.join(outdir, 'elementlista.csv'), index=False, sep=';', decimal=',')
    sm = summary(df)
    st, ar = per_plan(df)
    with pd.ExcelWriter(os.path.join(outdir, 'mangdlista.xlsx')) as xw:
        sm.to_excel(xw, sheet_name='Sammanställning', index=False)
        st.to_excel(xw, sheet_name='Antal per plan')
        ar.to_excel(xw, sheet_name='Nettoarea per plan')
        df.to_excel(xw, sheet_name='Elementlista', index=False)
        pd.DataFrame(sorted(model.A.items()), columns=['antagande', 'värde']).to_excel(xw, sheet_name='Antaganden', index=False)
    return df, sm, st, ar


def write_report(model, df, sm, st, outdir):
    A = model.A
    L = []
    L.append(f"# Blind anbudsmodell – {model.cfg['projekt']}\n")
    L.append(model.cfg.get('kommentar', '') + '\n')
    L.append('## Stomkoncept (tolkat ur A-handlingar)\n')
    L.append(f"- Bjälklag: {A['bjalklag_typ']}. Bostadsplan {int(A['bjalklag_tjocklek_bostad'] * 1000)} mm, "
             f"podiebjälklag plan 11 {int(A['bjalklag_tjocklek_podium'] * 1000)} mm, plattbredd {A['plattbarlag_bredd']} m.")
    L.append('- Ytterväggar: helsandwich på entréplan (plan 10), halvsandwich plan 11–16 (träpanel/plåt utanpå).')
    L.append('- Bärande innerväggar: betong 200 mm (lägenhetsskiljande, trapphus/hiss) läst från lager A-27B och svarta fyllningar.')
    L.append('- Plan 10 är ett öppet podium (restaurang, gym, cykelrum, underbyggd gård): bostadsplanens väggar saknar stöd '
             'och bärs av överföringsbalkar och pelare under bjälklag plan 11.')
    L.append('- Balkonger: utkragande prefabplattor läses ur planerna; inglasade loggior räknas manuellt (se antaganden).\n')
    L.append('## Sammanställning\n')
    L.append(sm.to_markdown(index=False))
    L.append('\n## Antal element per plan\n')
    L.append(st.to_markdown())
    if getattr(model, 'notes', None):
        L.append('\n## Härlett ur ritningarna\n')
        L += [f'- {n}' for n in model.notes]
    L.append('\n## Antaganden\n')
    for k, v in A.items():
        L.append(f'- `{k}`: {v}')
    L.append('\n## Kända begränsningar\n')
    L.append('- Öppningsarea i ytterväggar = ospärrad fasadlängd i plan × antagen öppningshöjd (ej fasadritning).')
    L.append('- Elementskarvar är schablon (max längd), inte en verklig elementindelning.')
    L.append('- Trapphus-/schaktöppningar är inte avdragna från bjälklagsarean.')
    L.append('- Plattbärlagens antal kommer från en automatisk utläggning i fält mellan bärlinjer; spännriktning väljs per fält.')
    L.append('- Överföringsbalkar/pelare i plan 10 är ett behov ur geometrin, inte en dimensionering.')
    open(os.path.join(outdir, 'rapport.md'), 'w').write('\n'.join(L) + '\n')


def write_plots(model, outdir):
    os.makedirs(os.path.join(outdir, 'bilder'), exist_ok=True)
    paths = []
    for pd_ in model.plans:
        lay = [(pd_.sheet.segments(r'A-(27|42|43)', ('s',)), (215, 215, 215))]
        lay.append(([b['core'].exterior for b in pd_.buildings.values()], 'red'))
        lay.append(([q for b in pd_.buildings.values() for q in b['balk']], (0, 160, 0)))
        lay.append(([r for b in pd_.buildings for c, t, r in pd_.walls_in(b)], 'blue'))
        lay.append(([c for c in pd_.columns], 'magenta'))
        p = os.path.join(outdir, 'bilder', pd_.name.replace(' ', '_') + '.png')
        plot(lay, p, size=1600)
        paths.append(p)
    # överföring
    p10 = [p for p in model.plans if p.p['typ'] == 'entreplan']
    if p10:
        p10 = p10[0]
        lay = [([p10.buildings['Podium']['core'].exterior], (200, 200, 200)),
               ([g for g in p10.ext_solid if g.area > 0.05] + [r for c, t, r in p10.int_walls_raw], (60, 60, 60))]
        p11 = [p for p in model.plans if p.name == 'Plan 11'][0]
        lay.append(([r for b in p11.buildings for c, t, r in p11.walls_in(b)] + [p11.buildings[b]['core'].exterior for b in p11.buildings], (120, 170, 255)))
        lay.append(([e.geom for e in model.elements if e.kategori == 'Balk'], 'red'))
        lay.append(([e.geom.buffer(0.3) for e in model.elements if e.kategori == 'Pelare' and 'ritad' in e.anm], (0, 140, 0)))
        lay.append(([e.geom.buffer(0.35) for e in model.elements if e.kategori == 'Pelare' and 'tillagd' in e.anm], 'magenta'))
        p = os.path.join(outdir, 'bilder', 'overforing_plan10_11.png')
        plot(lay, p, size=1800, width=4)
        paths.append(p)
    return paths


# ------------------------------------------------------------------ IFC

def write_ifc(model, path):
    import numpy as np
    import ifcopenshell, ifcopenshell.api
    from ifcopenshell.api import run
    f = ifcopenshell.api.run('project.create_file', version='IFC4')
    proj = run('root.create_entity', f, ifc_class='IfcProject', name=model.cfg['projekt'] + ' – blind anbudsmodell')
    run('unit.assign_unit', f, length={'is_metric': True, 'raw': 'METERS'})
    ctx = run('context.add_context', f, context_type='Model')
    body = run('context.add_context', f, context_type='Model', context_identifier='Body', target_view='MODEL_VIEW', parent=ctx)
    site = run('root.create_entity', f, ifc_class='IfcSite', name=model.cfg.get('fastighet', 'Täby Park kv 2'))
    bld = run('root.create_entity', f, ifc_class='IfcBuilding', name=model.cfg.get('byggnad', 'Bergkristallen 2'))
    run('aggregate.assign_object', f, relating_object=proj, products=[site])
    run('aggregate.assign_object', f, relating_object=site, products=[bld])

    storeys = {}

    def storey(name, z):
        key = name
        if key not in storeys:
            s = run('root.create_entity', f, ifc_class='IfcBuildingStorey', name=name)
            s.Elevation = z
            run('aggregate.assign_object', f, relating_object=bld, products=[s])
            storeys[key] = s
        return storeys[key]

    for sname, z, h, pd_ in model.storeys():
        storey(sname, z)

    def place(el, x, y, z, ang):
        c, s = math.cos(ang), math.sin(ang)
        m = np.array([[c, -s, 0, x], [s, c, 0, y], [0, 0, 1, z], [0, 0, 0, 1]], dtype=float)
        run('geometry.edit_object_placement', f, product=el, matrix=m, is_si=True)

    def pset(el, e):
        ps = run('pset.add_pset', f, product=el, name='Anbud')
        run('pset.edit_pset', f, pset=ps, properties={'ElementID': e.id, 'Typ': e.typ, 'Plan': e.plan, 'Byggnad': e.byggnad,
                                                      'Langd': round(e.langd, 3), 'Hojd': round(e.hojd, 3),
                                                      'Tjocklek': round(e.bredd, 3), 'AreaBrutto': round(e.area, 2),
                                                      'AreaNetto': round(e.area_netto, 2), 'Volym': round(e.volym, 3),
                                                      'Anm': e.anm})

    def box(cls, e, line, w, h, z, ptype=None):
        el = run('root.create_entity', f, ifc_class=cls, name=f'{e.id} {e.typ}', predefined_type=ptype)
        (x1, y1), (x2, y2) = line.coords[0], line.coords[-1]
        L = math.hypot(x2 - x1, y2 - y1)
        ang = math.atan2(y2 - y1, x2 - x1)
        # lokalt: x längs linjen, y = tjocklek (centrerad)
        rep = run('geometry.add_wall_representation', f, context=body, length=L, height=h, thickness=w)
        run('geometry.assign_representation', f, product=el, representation=rep)
        nx, ny = math.sin(ang) * w / 2, -math.cos(ang) * w / 2
        place(el, x1 + nx, y1 + ny, z, ang)
        return el

    def slab(cls, e, poly, t, z, ptype=None):
        el = run('root.create_entity', f, ifc_class=cls, name=f'{e.id} {e.typ}', predefined_type=ptype)
        pts = [(float(x), float(y)) for x, y in list(poly.exterior.coords)[:-1]]
        rep = run('geometry.add_slab_representation', f, context=body, depth=t, polyline=pts)
        run('geometry.assign_representation', f, product=el, representation=rep)
        place(el, 0, 0, z, 0)
        return el

    for e in model.elements:
        st = storeys.get(e.plan) or storeys.get(e.plan.split(' (')[0]) or storey(e.plan, e.z)
        el = None
        g = e.geom
        if g is None:
            continue
        if e.kategori in ('Yttervägg', 'Innervägg'):
            el = box('IfcWall', e, g, e.bredd, e.hojd, e.z, 'SOLIDWALL' if e.kategori == 'Innervägg' else 'ELEMENTEDWALL')
            (x1, y1), (x2, y2) = g.coords[0], g.coords[-1]
            ang = math.atan2(y2 - y1, x2 - x1)
            for off, w, sill, oh in getattr(e, 'openings', []):
                op = run('root.create_entity', f, ifc_class='IfcOpeningElement', name='Öppning')
                rep = run('geometry.add_wall_representation', f, context=body, length=w, height=oh, thickness=e.bredd + 0.2)
                run('geometry.assign_representation', f, product=op, representation=rep)
                ox, oy = x1 + math.cos(ang) * off, y1 + math.sin(ang) * off
                nx, ny = math.sin(ang) * (e.bredd + 0.2) / 2, -math.cos(ang) * (e.bredd + 0.2) / 2
                place(op, ox + nx, oy + ny, e.z + sill, ang)
                run('feature.add_feature', f, feature=op, element=el)
            xops = list(getattr(e, 'extra_openings', None) or []); xops += [[]] * (len(getattr(e, 'extra_segs', [])) - len(xops))
            for xs, xo in zip(getattr(e, 'extra_segs', []), xops):
                el2 = box('IfcWall', e, xs, e.bredd, e.hojd, e.z, 'ELEMENTEDWALL')
                el2.Name = f'{e.id} {e.typ} (hörnstycke)'
                run('spatial.assign_container', f, relating_structure=st, products=[el2])
                (a1, b1), (a2, b2) = xs.coords[0], xs.coords[-1]
                ag = math.atan2(b2 - b1, a2 - a1)
                for off, w, sill, oh in xo:
                    op = run('root.create_entity', f, ifc_class='IfcOpeningElement', name='Öppning')
                    rep = run('geometry.add_wall_representation', f, context=body, length=w, height=oh, thickness=e.bredd + 0.2)
                    run('geometry.assign_representation', f, product=op, representation=rep)
                    nx, ny = math.sin(ag) * (e.bredd + 0.2) / 2, -math.cos(ag) * (e.bredd + 0.2) / 2
                    place(op, a1 + math.cos(ag) * off + nx, b1 + math.sin(ag) * off + ny, e.z + sill, ag)
                    run('feature.add_feature', f, feature=op, element=el2)
        elif e.kategori == 'Balk':
            el = box('IfcBeam', e, g, e.bredd, e.hojd, e.z, 'BEAM')
        elif e.kategori.startswith('Pelare'):
            d = max(e.bredd, 0.15)
            line = LineString([(g.x - d / 2, g.y), (g.x + d / 2, g.y)])
            el = box('IfcColumn', e, line, d, e.hojd, e.z, 'COLUMN')
        elif e.kategori in ('Plattbärlag', 'HDF'):
            el = slab('IfcSlab' if e.kategori == 'HDF' else 'IfcPlate', e, g.simplify(0.02), e.hojd, e.z,
                      'FLOOR' if e.kategori == 'HDF' else 'USERDEFINED')
            if e.kategori == 'Plattbärlag':
                el.ObjectType = 'Plattbärlag'
        elif e.kategori == 'RD':
            el = slab('IfcSlab', e, g.simplify(0.02), e.hojd, e.z, 'FLOOR')
        elif e.kategori == 'Pågjutning':
            polys = [g] if g.geom_type == 'Polygon' else list(g.geoms)
            for pg in polys:
                el = slab('IfcSlab', e, pg.simplify(0.02), e.hojd, e.z, 'FLOOR')
                pset(el, e)
                run('spatial.assign_container', f, relating_structure=st, products=[el])
            el = None
            continue
        elif e.kategori == 'Bjälklag':
            polys = [g] if g.geom_type == 'Polygon' else list(g.geoms)
            for i, pg in enumerate(polys):
                el = slab('IfcSlab', e, pg.simplify(0.02), e.hojd, e.z, 'FLOOR')
                pset(el, e)
                run('spatial.assign_container', f, relating_structure=st, products=[el])
            el = None
            continue
        elif e.kategori == 'Balkong':
            g = g.minimum_rotated_rectangle if g.geom_type == 'Polygon' else g
            el = slab('IfcSlab', e, g.simplify(0.02), e.hojd, e.z, 'USERDEFINED')
            el.ObjectType = 'Balkongplatta'
        if el is not None:
            pset(el, e)
            run('spatial.assign_container', f, relating_structure=st, products=[el])
    # plattbärlag som egna objekt (för antalskontroll i Tekla/Solibri)
    for plan, z, t, geoms in getattr(model, 'plank_records', []):
        st = storeys.get(plan) or storey(plan, z)
        for i, pg in enumerate(geoms):
            el = run('root.create_entity', f, ifc_class='IfcPlate', name=f'Plattbärlag {plan} #{i + 1}')
            pts = [(float(x), float(y)) for x, y in list(pg.simplify(0.02).exterior.coords)[:-1]]
            if len(pts) < 3:
                continue
            rep = run('geometry.add_slab_representation', f, context=body, depth=0.05, polyline=pts)
            run('geometry.assign_representation', f, product=el, representation=rep)
            place(el, 0, 0, z, 0)
            run('spatial.assign_container', f, relating_structure=st, products=[el])
    f.write(path)
    return path

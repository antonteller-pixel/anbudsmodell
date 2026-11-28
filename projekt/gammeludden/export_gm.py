"""Export av Gammeludden-förslaget: mängdlista, elementlista, bilder, stomritningar (PDF), IFC, rapport."""
import os, sys, os, math, warnings, collections
warnings.filterwarnings('ignore')
sys.path.insert(0, '.')
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from forslag import Forslag, A, D, walls_in, outline, as_polys
import forslag_v2

OUT = sys.argv[1] if len(sys.argv) > 1 else 'ut'
V2 = len(sys.argv) > 2 and sys.argv[2] == 'v2'
os.makedirs(os.path.join(OUT, 'bilder'), exist_ok=True)
m = (forslag_v2.ForslagV2() if V2 else Forslag()).run()
df = pd.DataFrame([e.row() for e in m.elements])
df['antal'] = 1

# ------------------------------------------------------------- tabeller
sm = df.groupby(['kategori', 'typ']).agg(antal=('antal', 'sum'), langd_m=('langd', 'sum'), area_brutto_m2=('area', 'sum'),
                                         area_netto_m2=('area_netto', 'sum'), betong_m3=('volym', 'sum')).round(1).reset_index()
d2 = df.copy()
d2['nyckel'] = d2['kategori'] + ' | ' + d2['typ']
d2['hus_plan'] = d2['byggnad'] + ' plan ' + d2['plan']
st = d2.pivot_table(index='nyckel', columns='hus_plan', values='antal', aggfunc='sum', fill_value=0)
ar = d2.pivot_table(index='nyckel', columns='hus_plan', values='area_netto', aggfunc='sum', fill_value=0).round(0)
ln = d2.pivot_table(index='nyckel', columns='hus_plan', values='langd', aggfunc='sum', fill_value=0).round(1)
an = pd.DataFrame(m.analys)
ant = pd.DataFrame([(k, str(v)) for k, v in A.items() if k != 'z'] + [('z ' + h, str(v)) for h, v in A['z'].items()],
                   columns=['antagande', 'värde'])
df.drop(columns=['antal']).to_csv(os.path.join(OUT, 'elementlista.csv'), index=False, sep=';', decimal=',')
with pd.ExcelWriter(os.path.join(OUT, 'mangdlista.xlsx')) as xw:
    sm.to_excel(xw, sheet_name='Sammanställning', index=False)
    st.to_excel(xw, sheet_name='Antal per hus-plan')
    ar.to_excel(xw, sheet_name='Nettoarea per hus-plan')
    ln.to_excel(xw, sheet_name='Längd per hus-plan')
    an.to_excel(xw, sheet_name='Dagens bärning (K-SH)', index=False)
    if V2:
        pd.DataFrame(m.vaggstat).to_excel(xw, sheet_name='Bärande väggar kvar', index=False)
    df.drop(columns=['antal']).to_excel(xw, sheet_name='Elementlista', index=False)
    ant.to_excel(xw, sheet_name='Antaganden', index=False)

# ------------------------------------------------------------- ritfunktioner
PLANS = ['10', '11', '12']
HUS = ['Hus 1', 'Hus 2', 'Hus 3']


def poly(ax, g, **kw):
    for p in as_polys(g):
        x, y = p.exterior.xy
        ax.fill(x, y, **kw)


def line(ax, g, **kw):
    for l in getattr(g, 'geoms', [g]):
        x, y = l.xy
        ax.plot(x, y, **kw)


def plan_ax(ax, p, mode, labels=True):
    for hus in HUS:
        if p not in A['betongplan'][hus]:
            continue
        o = outline(p, hus)
        poly(ax, o, color='0.95', zorder=0)
        if labels:
            c = o.representative_point()
            ax.text(c.x, c.y, hus, fontsize=9, color='0.4', ha='center', zorder=9, weight='bold')
        if mode == 'idag':
            line(ax, o.exterior, color='0.35', lw=1.2, ls=(0, (4, 2)), zorder=2)
            for cl, t in walls_in(p, hus):
                line(ax, cl, color='#c0392b', lw=2.2, zorder=3)
            for c in D[p]['cols']:
                if c.intersects(o.buffer(0.5)):
                    ax.plot(c.centroid.x, c.centroid.y, 's', color='#2c3e50', ms=3, zorder=4)
    if mode == 'forslag':
        for e in m.elements:
            if e.plan != p:
                continue
            g = e.geom
            if e.kategori == 'RDF massiv':
                col = '#f6e7a8' if e.hojd < 0.26 else ('#f3c26b' if e.hojd < 0.31 else '#e67e22')
                poly(ax, g, color=col, zorder=1)
                for q in as_polys(g):
                    x, y = q.exterior.xy
                    ax.plot(x, y, color='0.55', lw=0.3, zorder=1.5)
            elif e.kategori == 'Yttervägg':
                line(ax, g, color='#1e8449', lw=3.0, zorder=3, solid_capstyle='butt')
            elif e.kategori == 'Innervägg':
                col = '#7d3c98' if 'kärna' in e.typ else ('#d68910' if 'ej lgh' in e.typ else '#c0392b')
                line(ax, g, color=col, lw=2.4, zorder=3)
            elif e.kategori in ('Innervägg ej bärande', 'Innervägg utgår'):
                line(ax, g, color='0.5', lw=1.0, ls=(0, (2, 1.5)), zorder=2)
            elif e.kategori == 'Balk':
                line(ax, g, color='#2e86c1', lw=2.6, zorder=4)
            elif e.kategori == 'Pelare':
                ax.plot(g.x, g.y, 's', color='#1b4f72', ms=5, zorder=5)
    ax.set_aspect('equal')
    ax.axis('off')


LEG_F = [Line2D([], [], color='#1e8449', lw=3, label='SW-fasad (bärande innerskiva)'),
         Line2D([], [], color='#c0392b', lw=2.4, label='Bärande lgh-skiljande vägg' if V2 else 'Bärande innervägg betong (korridor/kärna)'),
         Line2D([], [], color='#7d3c98', lw=2.4, label='Bärande kärnvägg (trapphus/hiss/schakt)'),
         Line2D([], [], color='#d68910', lw=2.4, label='Ej lgh-skiljande, behålls för spannet'),
         Line2D([], [], color='0.5', lw=1, ls=(0, (2, 1.5)), label='Utgår som betongvägg (lätt vägg)' if V2 else 'Ej bärande (fd bärande lgh-skiljande)'),
         Line2D([], [], color='#2e86c1', lw=2.6, label='Balk (överföring / stort fält)'),
         Line2D([], [], color='#1b4f72', marker='s', ls='', label='Pelare'),
         Patch(color='#f6e7a8', label='Massiv RDF 250'), Patch(color='#f3c26b', label='Massiv RDF 300'),
         Patch(color='#e67e22', label='RDF > 8,6 m – kontrollera')]
LEG_I = [Line2D([], [], color='0.35', lw=1.2, ls=(0, (4, 2)), label='Fasad: lätt utfackning + stålpelare'),
         Line2D([], [], color='#c0392b', lw=2.2, label='Bärande betongvägg (A-27B / K-SH)'),
         Line2D([], [], color='#2c3e50', marker='s', ls='', label='Pelare (ritade)'),
         Patch(color='0.95', label='250 plattbärlag spänner mellan väggarna')]


def titel(fig, t, nr):
    fig.text(0.01, 0.985, 'Gammeludden – förslag massiva RDF + SW (anbudsmodell' + (' v2' if V2 else '') + ')', fontsize=10, va='top', color='0.3')
    fig.text(0.01, 0.955, t, fontsize=15, va='top', weight='bold')
    fig.text(0.99, 0.985, f'Blad {nr}   |   underlag: A-/K-systemhandling 2026   |   ej konstruktionshandling',
             fontsize=8, va='top', ha='right', color='0.4')


# bilder: idag vs förslag per plan
for p in PLANS:
    fig, axs = plt.subplots(1, 2, figsize=(24, 10))
    plan_ax(axs[0], p, 'idag')
    axs[0].set_title(f'Plan {p} – dagens bärning (K-systemhandling)', fontsize=13)
    axs[0].legend(handles=LEG_I, loc='lower left', fontsize=8, frameon=False)
    plan_ax(axs[1], p, 'forslag')
    axs[1].set_title(f'Plan {p} – förslag: bärning och bjälklag ovan plan {p}', fontsize=13)
    axs[1].legend(handles=LEG_F, loc='lower left', fontsize=8, frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, 'bilder', f'plan{p}_idag_vs_forslag.png'), dpi=110)
    plt.close()

# stomritningar PDF
with PdfPages(os.path.join(OUT, 'stomritningar_forslag.pdf')) as pdf:
    nr = 1
    for p in PLANS:
        fig = plt.figure(figsize=(16.54, 11.69))
        ax = fig.add_axes([0.02, 0.03, 0.78, 0.88])
        plan_ax(ax, p, 'forslag')
        # spännvidder
        for (pp_, hus, f, span, a, t) in m.fields:
            if pp_ == p and f.area > 6:
                c = f.representative_point()
                ax.text(c.x, c.y, f'{span:.1f}', fontsize=6, color='0.25', ha='center', zorder=8)
        if V2:
            for e in m.elements:
                if e.plan == p and e.kategori == 'RDF massiv' and e.area > 3:
                    c = e.geom.representative_point()
                    ax.text(c.x, c.y - 0.5, e.id, fontsize=3.5, color='0.45', ha='center', zorder=8)
        titel(fig, f'Stomplan plan {p} med bjälklag ovan (massiva RDF)', nr)
        fig.legend(handles=LEG_F, loc='upper right', bbox_to_anchor=(0.995, 0.9), fontsize=8, frameon=False)
        sub = df[df.plan == p]
        txt = []
        for (k, t), g in sub.groupby(['kategori', 'typ']):
            if k in ('RDF massiv', 'Yttervägg'):
                txt.append(f'{t}: {len(g)} st, {g.area_netto.sum():.0f} m²')
            elif k in ('Balk', 'Innervägg', 'Innervägg ej bärande', 'Innervägg utgår'):
                txt.append(f'{t}: {g.langd.sum():.0f} m')
            else:
                txt.append(f'{t}: {len(g)} st')
        fig.text(0.81, 0.45, '\n'.join(txt), fontsize=7, va='top', wrap=True)
        fig.text(0.81, 0.12, 'Siffror i fälten = typiskt spann (m).\nKoordinater ur A-översiktsplan 1:200.', fontsize=7, color='0.4')
        pdf.savefig(fig)
        plt.close(fig)
        nr += 1
    for p in PLANS:
        fig = plt.figure(figsize=(16.54, 11.69))
        ax = fig.add_axes([0.02, 0.03, 0.78, 0.88])
        plan_ax(ax, p, 'idag')
        titel(fig, f'Dagens bärning plan {p} (K-systemhandling: plattbärlag, bärande betongväggar, stålpelare i fasad)', nr)
        fig.legend(handles=LEG_I, loc='upper right', bbox_to_anchor=(0.995, 0.9), fontsize=8, frameon=False)
        pdf.savefig(fig)
        plt.close(fig)
        nr += 1

# ------------------------------------------------------------- IFC
def write_ifc(path):
    import numpy as np
    import ifcopenshell, ifcopenshell.api
    from ifcopenshell.api import run
    f = run('project.create_file', version='IFC4')
    proj = run('root.create_entity', f, ifc_class='IfcProject', name='Gammeludden – förslag massiva RDF + SW')
    run('unit.assign_unit', f, length={'is_metric': True, 'raw': 'METERS'})
    ctx = run('context.add_context', f, context_type='Model')
    body = run('context.add_context', f, context_type='Model', context_identifier='Body', target_view='MODEL_VIEW', parent=ctx)
    site = run('root.create_entity', f, ifc_class='IfcSite', name='Lännersta 11:162')
    run('aggregate.assign_object', f, relating_object=proj, products=[site])
    blds, sts = {}, {}
    for hus in HUS:
        b = run('root.create_entity', f, ifc_class='IfcBuilding', name=hus)
        run('aggregate.assign_object', f, relating_object=site, products=[b])
        blds[hus] = b
        for p, z in A['z'][hus].items():
            s = run('root.create_entity', f, ifc_class='IfcBuildingStorey', name=f'{hus} plan {p}')
            s.Elevation = z
            run('aggregate.assign_object', f, relating_object=b, products=[s])
            sts[(hus, p)] = s

    def place(el, x, y, z, ang):
        c, s = math.cos(ang), math.sin(ang)
        mtx = np.array([[c, -s, 0, x], [s, c, 0, y], [0, 0, 1, z], [0, 0, 0, 1]], dtype=float)
        run('geometry.edit_object_placement', f, product=el, matrix=mtx, is_si=True)

    def pset(el, e):
        ps = run('pset.add_pset', f, product=el, name='Anbud')
        run('pset.edit_pset', f, pset=ps, properties={'ElementID': e.id, 'Typ': e.typ, 'Plan': e.plan, 'Byggnad': e.byggnad,
                                                      'Langd': round(e.langd, 3), 'Hojd': round(e.hojd, 3),
                                                      'Tjocklek': round(e.bredd, 3), 'AreaBrutto': round(e.area, 2),
                                                      'AreaNetto': round(e.area_netto, 2), 'Anm': e.anm})

    def box(cls, e, ln, w, h, z, pt):
        el = run('root.create_entity', f, ifc_class=cls, name=f'{e.id} {e.typ}', predefined_type=pt)
        (x1, y1), (x2, y2) = ln.coords[0], ln.coords[-1]
        L = math.hypot(x2 - x1, y2 - y1)
        a = math.atan2(y2 - y1, x2 - x1)
        rep = run('geometry.add_wall_representation', f, context=body, length=L, height=h, thickness=w)
        run('geometry.assign_representation', f, product=el, representation=rep)
        place(el, x1 + math.sin(a) * w / 2, y1 - math.cos(a) * w / 2, z, a)
        return el

    for e in m.elements:
        g = e.geom
        el = None
        if e.kategori == 'Innervägg utgår':
            continue
        if e.kategori.startswith('Innervägg') or e.kategori == 'Yttervägg':
            if g.length < 0.05:
                continue
            el = box('IfcWall', e, g, max(e.bredd, 0.08), e.hojd, e.z, 'ELEMENTEDWALL' if e.kategori == 'Yttervägg' else
                     ('SOLIDWALL' if e.kategori == 'Innervägg' else 'PARTITIONING'))
        elif e.kategori == 'Balk':
            el = box('IfcBeam', e, g, e.bredd, e.hojd, e.z, 'BEAM')
        elif e.kategori == 'Pelare':
            el = box('IfcColumn', e, LineString_([(g.x - 0.15, g.y), (g.x + 0.15, g.y)]), 0.3, e.hojd, e.z, 'COLUMN')
        elif e.kategori == 'RDF massiv':
            q = as_polys(g)[0].simplify(0.02)
            pts = [(float(x), float(y)) for x, y in list(q.exterior.coords)[:-1]]
            if len(pts) < 3:
                continue
            el = run('root.create_entity', f, ifc_class='IfcSlab', name=f'{e.id} {e.typ}', predefined_type='FLOOR')
            rep = run('geometry.add_slab_representation', f, context=body, depth=e.hojd, polyline=pts)
            run('geometry.assign_representation', f, product=el, representation=rep)
            place(el, 0, 0, e.z, 0)
        if el is not None:
            pset(el, e)
            run('spatial.assign_container', f, relating_structure=sts[(e.byggnad, e.plan)], products=[el])
    f.write(path)


from shapely.geometry import LineString as LineString_
write_ifc(os.path.join(OUT, 'anbudsmodell_rdf_sw' + ('_v2' if V2 else '') + '.ifc'))

# 3D-bild
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
fig = plt.figure(figsize=(16, 10))
ax = fig.add_subplot(111, projection='3d')
cols = {'Yttervägg': '#1e8449', 'Innervägg': '#c0392b', 'Balk': '#2e86c1'}
for e in m.elements:
    if e.kategori in ('Yttervägg', 'Innervägg'):
        (x1, y1), (x2, y2) = e.geom.coords[0], e.geom.coords[-1]
        v = [(x1, y1, e.z), (x2, y2, e.z), (x2, y2, e.z + e.hojd), (x1, y1, e.z + e.hojd)]
        ax.add_collection3d(Poly3DCollection([v], facecolor=cols[e.kategori], alpha=0.35 if e.kategori == 'Yttervägg' else 0.8, edgecolor='none'))
    elif e.kategori == 'RDF massiv':
        for q in as_polys(e.geom):
            v = [(x, y, e.z + e.hojd) for x, y in q.exterior.coords]
            ax.add_collection3d(Poly3DCollection([v], facecolor='#f3d27b', alpha=0.5, edgecolor='0.6', lw=0.2))
ax.set_xlim(30, 130); ax.set_ylim(-100, -15); ax.set_zlim(0, 40)
ax.view_init(32, -60)
ax.axis('off')
plt.savefig(os.path.join(OUT, 'bilder', 'forslag_3d.png'), dpi=110, bbox_inches='tight')
plt.close()

sm.to_csv(os.path.join(OUT, 'sammanstallning.csv'), index=False, sep=';', decimal=',')
an.to_csv(os.path.join(OUT, 'dagens_barning.csv'), index=False, sep=';', decimal=',')
print(sm.to_string())
print(an.to_string())
print('notes', m.notes)
if V2:
    print(pd.DataFrame(m.vaggstat).to_string())
    pd.DataFrame(m.vaggstat).to_csv(os.path.join(OUT, 'barande_vaggar_kvar.csv'), index=False, sep=';', decimal=',')

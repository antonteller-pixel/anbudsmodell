"""Kontrollritningar för IFC-modellen: stomplan och bjälklagsplan per hus och plan (PNG + samlad PDF)."""
import os, re, datetime, collections
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon as MPoly, Patch
from matplotlib.lines import Line2D
from shapely.ops import unary_union

A3 = (16.54, 11.69)
COL = {'Halvsandwich': '#8c7b6b', 'Helsandwich': '#4a3b2c', 'Källarvägg': '#333333', 'V200': '#9e9e9e', 'V300': '#616161',
       'ejbar': '#f2d64b', 'PB': '#cfe2f3', 'PBpass': '#f6d6a8', 'HDF': '#b6d7a8', 'HDFpass': '#e2f0d9', 'RD': '#c9a0dc',
       'IG': '#ff9999', 'Balk': '#d62728', 'Pelare': '#2ca02c', 'Balkong': '#9467bd'}


def _poly(ax, g, **kw):
    for p in ([g] if g.geom_type == 'Polygon' else list(getattr(g, 'geoms', []))):
        if p.geom_type == 'Polygon' and not p.is_empty:
            ax.add_patch(MPoly(list(p.exterior.coords), closed=True, **kw))


def _titel(fig, model, titel):
    fig.text(0.985, 0.02, f"{model.cfg['projekt']}\n{titel}\n{model.cfg.get('stampel', '')} {model.cfg.get('modell', '')} – ej konstruktionshandling\n"
                          f"{datetime.date.today():%Y-%m-%d}", ha='right', va='bottom', fontsize=8, family='monospace',
             bbox=dict(boxstyle='square', fc='white', ec='black'))


def _wall_color(e):
    if e.kategori == 'Innervägg':
        if e.barande == 'ej bärande':
            return COL['ejbar']
        return COL['V300'] if 'V300' in e.typ else COL['V200']
    return next((COL[k] for k in ('Helsandwich', 'Källarvägg', 'Halvsandwich') if k in e.typ), COL['Halvsandwich'])


def stomplan(model, plan, out):
    els = [e for e in model.elements if e.plan == plan and e.geom is not None]
    walls = [e for e in els if e.kategori in ('Yttervägg', 'Innervägg')]
    if not walls:
        return None
    fig, ax = plt.subplots(figsize=A3)
    for e in walls:
        r = e.geom.buffer(e.bredd / 2, cap_style=2)
        _poly(ax, r, fc=_wall_color(e), ec='black', lw=0.3)
        # öppningar
        for off, w, sill, h in getattr(e, 'oppningar', []):
            from shapely.geometry import LineString
            from shapely.ops import substring
            seg = substring(e.geom, off, off + w)
            _poly(ax, seg.buffer(e.bredd / 2 + 0.02, cap_style=2), fc='white', ec='none')
        # skarvar markeras av elementens ändar
        for p in (e.geom.coords[0], e.geom.coords[-1]):
            pass
    for e in els:
        if e.kategori == 'Balk':
            _poly(ax, e.geom.buffer(max(e.bredd, 0.2) / 2, cap_style=2), fc='none', ec=COL['Balk'], lw=0.9, ls='--')
        elif e.kategori == 'Pelare':
            ax.plot(e.geom.x, e.geom.y, 's', ms=4, color=COL['Pelare'])
        elif e.kategori == 'Balkong':
            _poly(ax, e.geom, fc=COL['Balkong'], ec='none', alpha=0.35)
    # elementskarvar: korta tvärstreck
    for e in walls:
        (x1, y1), (x2, y2) = e.geom.coords[0], e.geom.coords[-1]
        L = e.geom.length or 1
        nx, ny = -(y2 - y1) / L, (x2 - x1) / L
        for (x, y) in ((x1, y1), (x2, y2)):
            ax.plot([x - nx * 0.35, x + nx * 0.35], [y - ny * 0.35, y + ny * 0.35], color='black', lw=0.5)
    b = unary_union([e.geom.buffer(1) for e in walls]).bounds
    ax.set_xlim(b[0] - 2, b[2] + 2); ax.set_ylim(b[1] - 2, b[3] + 2); ax.set_aspect('equal'); ax.axis('off')
    n = collections.Counter(e.kategori for e in walls)
    ax.legend(handles=[Patch(fc=COL['Halvsandwich'], label='Halvsandwich'), Patch(fc=COL['Helsandwich'], label='Helsandwich'),
                       Patch(fc=COL['Källarvägg'], label='Källarvägg'), Patch(fc=COL['V200'], label='V200 bärande / ej markerad'),
                       Patch(fc=COL['ejbar'], label='V200 ej bärande (Structor)'), Patch(fc=COL['V300'], label='V300'),
                       Line2D([], [], color=COL['Balk'], ls='--', label='Balk'),
                       Line2D([], [], color=COL['Pelare'], marker='s', ls='', label='Pelare'),
                       Patch(fc=COL['Balkong'], alpha=0.35, label='Balkong')], loc='upper left', fontsize=8)
    ax.set_title(f"STOMPLAN {plan} – {n['Yttervägg']} ytterväggselement, {n['Innervägg']} innerväggselement (streck = elementskarv)", loc='left', fontsize=13)
    _titel(fig, model, f'Stomplan {plan}')
    fig.savefig(out, dpi=110)
    return fig


def bjalklagsplan(model, plan, out):
    els = [e for e in model.elements if e.plan == plan and e.kategori in ('Plattbärlag', 'HDF', 'RD') or
           (e.plan == plan and e.kategori == 'Bjälklag')]
    if not [e for e in els if e.kategori in ('Plattbärlag', 'HDF', 'RD')]:
        return None
    fig, ax = plt.subplots(figsize=A3)
    zb = min(e.z for e in els if e.kategori in ('Plattbärlag', 'HDF', 'RD'))
    zt = max(e.z for e in els if e.kategori in ('Plattbärlag', 'HDF', 'RD'))
    for e in els:
        if e.kategori == 'Plattbärlag':
            key = 'PBpass' if 'passbit' in e.typ else 'PB'
        elif e.kategori == 'HDF':
            key = 'HDFpass' if 'passbit' in e.typ else 'HDF'
        elif e.kategori == 'RD':
            key = 'RD'
        else:
            key = 'IG'
        _poly(ax, e.geom, fc=COL[key], ec='#3d6b99', lw=0.3)
        if e.kategori in ('Plattbärlag', 'HDF'):
            c = e.geom.representative_point()
            ax.text(c.x, c.y, f'{e.langd:.1f}', fontsize=2.6, ha='center', va='center')
    for e in model.elements:
        if e.kategori in ('Yttervägg', 'Innervägg') and zb - 0.5 <= e.z + e.hojd <= zt + 1.2 and e.z < zb - 1.0:
            _poly(ax, e.geom.buffer(e.bredd / 2, cap_style=2), fc='#333333' if e.barande != 'ej bärande' else COL['ejbar'], ec='#333333' if e.barande != 'ej bärande' else COL['ejbar'], lw=0.9, alpha=0.8)
        elif e.kategori == 'Balk' and zb - 0.7 <= e.z + e.hojd <= zt + 0.5:
            _poly(ax, e.geom.buffer(max(e.bredd, 0.2) / 2, cap_style=2), fc='none', ec=COL['Balk'], lw=0.8, ls='--')
    b = unary_union([e.geom for e in els]).bounds
    ax.set_xlim(b[0] - 2, b[2] + 2); ax.set_ylim(b[1] - 2, b[3] + 2); ax.set_aspect('equal'); ax.axis('off')
    c = collections.Counter((e.kategori, 'passbit' in e.typ) for e in els)
    ax.legend(handles=[Patch(fc=COL['PB'], label=f"Plattbärlag 2,4 ({c[('Plattbärlag', False)]} st)"),
                       Patch(fc=COL['PBpass'], label=f"Plattbärlag passbit ({c[('Plattbärlag', True)]} st)"),
                       Patch(fc=COL['HDF'], label=f"HDF 1,2 ({c[('HDF', False)]} st)"),
                       Patch(fc=COL['HDFpass'], label=f"HDF passbit ({c[('HDF', True)]} st)"),
                       Patch(fc=COL['RD'], label=f"RD trapphus/hiss ({c[('RD', False)]} st)"),
                       Patch(fc=COL['IG'], label=f"Platsgjuten igjutning ({c[('Bjälklag', False)]} st)"),
                       Patch(fc='#555555', alpha=0.6, label='Bärande vägg under'), Patch(fc=COL['ejbar'], label='Ej bärande vägg under'),
                       Line2D([], [], color=COL['Balk'], ls='--', label='Balk under')], loc='upper left', fontsize=8)
    ax.set_title(f'BJÄLKLAGSPLAN {plan} (bjälklaget i planets golv; text = spann m)', loc='left', fontsize=13)
    _titel(fig, model, f'Bjälklagsplan {plan}')
    fig.savefig(out, dpi=200)
    return fig


def _key(p):
    m = re.match(r'(\w+) Plan (\d+)', p)
    return (m.group(1), int(m.group(2))) if m else (p, 0)


def write_all(model, outdir, plans=None):
    bd = os.path.join(outdir, 'bilder')
    os.makedirs(bd, exist_ok=True)
    plans = plans or sorted({e.plan for e in model.elements}, key=_key)
    with PdfPages(os.path.join(outdir, 'stomritningar.pdf')) as pdf:
        for p in plans:
            fn = p.replace(' ', '_')
            for fun, pre in ((stomplan, 'stomplan_'), (bjalklagsplan, 'bjalklag_')):
                fig = fun(model, p, os.path.join(bd, pre + fn + '.png'))
                if fig is not None:
                    pdf.savefig(fig)
                    plt.close(fig)

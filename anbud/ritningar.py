"""Stomritningar i PDF ur anbudsmodellen: stomplaner, bjälklagsplaner och sektioner (A3)."""
import math, datetime
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon as MPoly, Rectangle
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

COL = {'Halvsandwich': '#8c7b6b', 'Helsandwich': '#5b4a3a', 'Källar': '#444444', 'Gråvägg': '#b9b9b9',
       'Balk': '#d62728', 'FB': '#ff7f0e', 'RP': '#2ca02c', 'Trä': '#8c564b', 'Balkong': '#9467bd',
       'PB': '#cfe2f3', 'PBpass': '#f6d6a8', 'HDF': '#b6d7a8', 'RD': '#c9a0dc'}
A3 = (16.54, 11.69)


def _poly(ax, g, **kw):
    for p in ([g] if g.geom_type == 'Polygon' else list(getattr(g, 'geoms', []))):
        if p.geom_type == 'Polygon' and not p.is_empty:
            ax.add_patch(MPoly(list(p.exterior.coords), closed=True, **kw))


VERSION = 'v3'
STAMPEL = 'Blind anbudsmodell'


def _titel(fig, projekt, titel, nr, skala='~1:200 (A3)'):
    fig.text(0.985, 0.03, f'{projekt}\n{titel}\n{STAMPEL} {VERSION} – ej konstruktionshandling\n'
                          f'Skala {skala} · {datetime.date.today():%Y-%m-%d} · Ritning {nr}',
             ha='right', va='bottom', fontsize=9, family='monospace',
             bbox=dict(boxstyle='square', fc='white', ec='black'))


def _wall_rect(e):
    g = e.geom
    return g.buffer(e.bredd / 2, cap_style=2)


def _setup(ax, bounds, pad=2):
    x0, y0, x1, y1 = bounds
    ax.set_xlim(x0 - pad, x1 + pad)
    ax.set_ylim(y0 - pad, y1 + pad)
    ax.set_aspect('equal')
    ax.axis('off')


def stomplan(model, plan, pdf, nr, extra_title='', show_ids=True):
    els = [e for e in model.elements if e.plan == plan]
    if not els:
        return
    fig, ax = plt.subplots(figsize=A3)
    allg = []
    for e in els:
        if e.geom is None:
            continue
        if e.kategori in ('Yttervägg', 'Innervägg'):
            r = _wall_rect(e)
            key = 'Gråvägg' if e.kategori == 'Innervägg' else next((k for k in ('Halvsandwich', 'Helsandwich', 'Källar') if k in e.typ), 'Halvsandwich')
            _poly(ax, r, fc=COL[key], ec='black', lw=0.4)
            xops = list(getattr(e, 'extra_openings', None) or []); xops += [[]] * (len(getattr(e, 'extra_segs', [])) - len(xops))
            for xs, xo in zip(getattr(e, 'extra_segs', []), xops):
                _poly(ax, xs.buffer(e.bredd / 2, cap_style=2), fc=COL[key], ec='black', lw=0.4)
                (a1, b1), (a2, b2) = xs.coords[0], xs.coords[-1]
                ag = math.atan2(b2 - b1, a2 - a1)
                for off, w, sill, oh in xo:
                    o = LineString([(a1 + math.cos(ag) * off, b1 + math.sin(ag) * off),
                                    (a1 + math.cos(ag) * (off + w), b1 + math.sin(ag) * (off + w))]).buffer(e.bredd / 2 + 0.02, cap_style=2)
                    _poly(ax, o, fc='white', ec='#1f77b4' if sill > 0 else '#ff7f0e', lw=0.4)
            (x1, y1), (x2, y2) = e.geom.coords[0], e.geom.coords[-1]
            ang = math.atan2(y2 - y1, x2 - x1)
            for off, w, sill, oh in getattr(e, 'openings', []):
                cx, cy = x1 + math.cos(ang) * (off + w / 2), y1 + math.sin(ang) * (off + w / 2)
                o = LineString([(cx - math.cos(ang) * w / 2, cy - math.sin(ang) * w / 2),
                                (cx + math.cos(ang) * w / 2, cy + math.sin(ang) * w / 2)]).buffer(e.bredd / 2 + 0.02, cap_style=2)
                _poly(ax, o, fc='white', ec='#1f77b4' if sill > 0 else '#ff7f0e', lw=0.4)
            if show_ids:
                c = e.geom.interpolate(0.5, normalized=True)
                deg = math.degrees(ang)
                if deg > 90 or deg < -90:
                    deg += 180
                ax.text(c.x, c.y, e.id, fontsize=3.2 if e.kategori == 'Innervägg' else 3.6, rotation=deg,
                        ha='center', va='center', color='black' if e.kategori == 'Innervägg' else 'white')
            allg.append(r)
        elif e.kategori == 'Balkong':
            g = e.geom.minimum_rotated_rectangle
            _poly(ax, g, fc='none', ec=COL['Balkong'], lw=0.8, hatch='////')
            ax.text(g.centroid.x, g.centroid.y, e.id, fontsize=4, ha='center', color=COL['Balkong'])
            allg.append(g)
        elif e.kategori == 'Balk':
            r = e.geom.buffer(e.bredd / 2, cap_style=2)
            _poly(ax, r, fc='none', ec=COL['FB' if e.typ.startswith('FB') else 'Balk'], lw=1.0, ls='--')
            c = e.geom.interpolate(0.5, normalized=True)
            (x1, y1), (x2, y2) = e.geom.coords[0], e.geom.coords[-1]
            deg = math.degrees(math.atan2(y2 - y1, x2 - x1))
            if deg > 90 or deg < -90:
                deg += 180
            ax.text(c.x, c.y, f'{e.id} {e.typ}', fontsize=3.8, rotation=deg, ha='center', va='bottom',
                    color=COL['FB' if e.typ.startswith('FB') else 'Balk'])
            allg.append(r)
        elif e.kategori.startswith('Pelare'):
            d = max(e.bredd, 0.15) * (1 if e.kategori == 'Pelare' else 1)
            g = e.geom.buffer(d / 2, cap_style=3)
            _poly(ax, g, fc=COL['RP'] if e.kategori == 'Pelare' else COL['Trä'], ec='black', lw=0.3)
            ax.text(e.geom.x + 0.35, e.geom.y + 0.35, e.id, fontsize=3.6,
                    color=COL['RP'] if e.kategori == 'Pelare' else COL['Trä'])
            allg.append(g)
    # väggar på planet ovanför (för bärningsplan)
    if 'under' in plan:
        pa, pb_ = model.cfg.get('overforing_planer', ['Plan 11', 'Plan 10'])
        above = [e for e in model.elements if e.plan == pa and e.kategori in ('Yttervägg', 'Innervägg')]
        for e in above:
            _poly(ax, _wall_rect(e), fc='none', ec='#6baed6', lw=0.5)
        below = [e for e in model.elements if e.plan == pb_ and e.kategori in ('Yttervägg', 'Innervägg', 'Pelare', 'Pelare (trä/stål)')]
        for e in below:
            if e.kategori.startswith('Pelare'):
                g = e.geom.buffer(max(e.bredd, 0.15) / 2, cap_style=3)
                _poly(ax, g, fc=COL['RP'] if e.kategori == 'Pelare' else COL['Trä'], ec='black', lw=0.3)
                ax.text(e.geom.x + 0.35, e.geom.y + 0.35, e.id, fontsize=3.6, color='#2ca02c' if e.kategori == 'Pelare' else COL['Trä'])
            else:
                _poly(ax, _wall_rect(e), fc='#555555', ec='none', alpha=0.5)
            allg.append(e.geom.buffer(0.3))
    if not allg:
        plt.close(fig)
        return
    _setup(ax, unary_union(allg).bounds)
    from matplotlib.patches import Patch
    leg = [Patch(fc=COL['Halvsandwich'], label='Halvsandwich'), Patch(fc=COL['Helsandwich'], label='Helsandwich'),
           Patch(fc=COL['Gråvägg'], ec='black', label='Gråvägg'), Patch(fc='white', ec='#1f77b4', label='Fönster'),
           Patch(fc='white', ec='#ff7f0e', label='Dörr/glasparti'), Patch(fc='none', ec=COL['Balkong'], hatch='////', label='Balkong'),
           Patch(fc='none', ec=COL['Balk'], ls='--', label='Balk RB'), Patch(fc='none', ec=COL['FB'], ls='--', label='FB L-balk'),
           Patch(fc=COL['RP'], label='Betongpelare'), Patch(fc=COL['Trä'], label='Trä/stålpelare')]
    if 'under' in plan:
        leg += [Patch(fc='none', ec='#6baed6', label='Väggar plan 11 (ska bäras)'), Patch(fc='#555555', alpha=0.5, label='Väggar plan 10')]
    ax.legend(handles=leg, loc='upper left', fontsize=8, frameon=True)
    ax.set_title(f'STOMPLAN {plan.upper()} {extra_title}', fontsize=14, loc='left')
    _titel(fig, model.cfg['projekt'], f'Stomplan {plan}', nr)
    pdf.savefig(fig)
    plt.close(fig)


def bjalklagsplan(model, plan, pdf, nr):
    els = [e for e in model.elements if e.plan == plan and e.kategori in ('Plattbärlag', 'HDF', 'RD')]
    if not els:
        return
    fig, ax = plt.subplots(figsize=A3)
    walls = [e for e in model.elements if e.kategori in ('Yttervägg', 'Innervägg') and e.plan == plan]
    for e in walls:
        _poly(ax, _wall_rect(e), fc='#777777', ec='none', alpha=0.35)
    for e in model.elements:
        if e.kategori == 'Balk' and e.plan.endswith(f'under bjälklag {plan.split()[-1]})'):
            _poly(ax, e.geom.buffer(e.bredd / 2, cap_style=2), fc='none', ec='#d62728', lw=1.0, ls='--')
    for e in els:
        key = e.kategori if e.kategori in ('HDF', 'RD') else ('PBpass' if 'passbit' in e.typ else 'PB')
        _poly(ax, e.geom, fc=COL[key], ec='#3d6b99', lw=0.4)
        c = e.geom.representative_point()
        ax.text(c.x, c.y, f'{e.id}\n{e.langd:.1f}', fontsize=3.2, ha='center', va='center')
    _setup(ax, unary_union([e.geom for e in els]).bounds)
    from matplotlib.patches import Patch
    npb = sum(1 for e in els if e.kategori == 'Plattbärlag')
    nh = sum(1 for e in els if e.kategori == 'HDF')
    ax.legend(handles=[Patch(fc=COL['PB'], ec='#3d6b99', label=f'Plattbärlag {int(model.A.get("plattbarlag_bredd", 2.4) * 1000)} ({sum(1 for e in els if e.kategori == "Plattbärlag" and "passbit" not in e.typ)} st)'),
                       Patch(fc=COL['PBpass'], ec='#3d6b99', label=f'Plattbärlag passbit ({sum(1 for e in els if "passbit" in e.typ and e.kategori == "Plattbärlag")} st)'),
                       Patch(fc=COL['HDF'], ec='#3d6b99', label=f'HDF {int(model.A.get("hdf_tjocklek", 0.32) * 1000)} ({nh} st)'),
                       Patch(fc=COL['RD'], ec='#3d6b99', label=f'RD massiv, trapphus ({sum(1 for e in els if e.kategori == "RD")} st)'),
                       Patch(fc='#777777', alpha=0.35, label='Väggar på planet')], loc='upper left', fontsize=8)
    ax.set_title(f'BJÄLKLAGSPLAN {plan.upper()} – {npb} plattbärlag, {nh} HDF (text: id / spann m)', fontsize=14, loc='left')
    _titel(fig, model.cfg['projekt'], f'Bjälklagsplan {plan}', nr)
    pdf.savefig(fig)
    plt.close(fig)


def sektion(model, cut, namn, pdf, nr):
    """Sektion längs linjen cut (LineString i plan)."""
    fig, ax = plt.subplots(figsize=A3)
    L = cut.length
    zs = []
    def hit(g, w=None):
        h = g.intersection(cut)
        if h.is_empty:
            return None
        pts = [Point(c) for part in getattr(h, 'geoms', [h]) for c in (part.coords if hasattr(part, 'coords') else [])]
        if not pts:
            return None
        s = [cut.project(p) for p in pts]
        return min(s), max(s)
    for e in model.elements:
        if e.geom is None:
            continue
        if e.kategori in ('Yttervägg', 'Innervägg'):
            g = _wall_rect(e); fc = COL['Gråvägg'] if e.kategori == 'Innervägg' else COL['Halvsandwich' if 'Halv' in e.typ else 'Helsandwich']
        elif e.kategori in ('Plattbärlag', 'HDF', 'Pågjutning', 'Balkong'):
            g = e.geom if e.kategori != 'Balkong' else e.geom.minimum_rotated_rectangle
            fc = {'Plattbärlag': '#3d6b99', 'HDF': '#6aa84f', 'Pågjutning': '#9fc5e8', 'Balkong': COL['Balkong']}[e.kategori]
        elif e.kategori == 'Balk':
            g = e.geom.buffer(e.bredd / 2, cap_style=2); fc = COL['Balk']
        elif e.kategori.startswith('Pelare'):
            g = e.geom.buffer(max(e.bredd, 0.15) / 2, cap_style=3); fc = COL['RP'] if e.kategori == 'Pelare' else COL['Trä']
        else:
            continue
        r = hit(g)
        if not r:
            continue
        s0, s1 = r
        if s1 - s0 < 0.05:
            s1 = s0 + 0.05
        ax.add_patch(Rectangle((s0, e.z), s1 - s0, e.hojd, fc=fc, ec='black', lw=0.2))
        zs += [e.z, e.z + e.hojd]
        if e.kategori == 'Balk':
            ax.text((s0 + s1) / 2, e.z - 0.15, e.typ, fontsize=5, ha='center', va='top', color=COL['Balk'])
    if not zs:
        plt.close(fig)
        return
    for sname, z, h, pd in model.storeys():
        ax.axhline(z, color='#cccccc', lw=0.4, ls=':')
        ax.text(-1.0, z + 0.05, f'{sname} +{z:.2f}', fontsize=7, ha='right')
    ax.set_xlim(-6, L + 2)
    ax.set_ylim(min(zs) - 1, max(zs) + 1)
    ax.set_aspect('equal')
    ax.axis('off')
    ax.set_title(f'SEKTION {namn}', fontsize=14, loc='left')
    # nyckelplan
    kax = fig.add_axes([0.80, 0.70, 0.18, 0.25])
    for e in model.elements:
        if e.plan == model.cfg.get('nyckelplan', ['Plan 12', 'Plan 10'])[0] and e.kategori == 'Yttervägg':
            kax.plot(*zip(*e.geom.coords), color='#888888', lw=0.6)
    for e in model.elements:
        if e.plan == model.cfg.get('nyckelplan', ['Plan 12', 'Plan 10'])[1] and e.kategori == 'Yttervägg':
            kax.plot(*zip(*e.geom.coords), color='#cccccc', lw=0.4)
    kax.plot(*zip(*cut.coords), color='red', lw=1.2)
    kax.set_aspect('equal'); kax.axis('off'); kax.set_title('Nyckelplan', fontsize=8)
    _titel(fig, model.cfg['projekt'], f'Sektion {namn}', nr, skala='~1:150 (A3)')
    pdf.savefig(fig)
    plt.close(fig)


def write_pdf(model, path, sektioner):
    global VERSION, STAMPEL
    STAMPEL = model.cfg.get('stampel', 'Blind anbudsmodell')
    VERSION = model.cfg.get('modell', 'v3')
    with PdfPages(path) as pdf:
        nr = 1
        default = [('Plan 10 (under bjälklag 11)', '– BÄRNING UNDER BJÄLKLAG 11 (balkar, pelare)'), ('Plan 10', ''),
                   ('Plan 11', ''), ('Plan 12', '(typplan 12–14)'), ('Plan 15', ''), ('Plan 16', '')]
        for plan, t in model.cfg.get('stomplaner', default):
            stomplan(model, plan, pdf, f'K-{nr:02d}', t)
            nr += 1
        for plan in model.cfg.get('bjalklagsplaner', ['Plan 11', 'Plan 13', 'Tak Hus 8']):
            bjalklagsplan(model, plan, pdf, f'K-{nr:02d}')
            nr += 1
        for namn, cut in sektioner:
            sektion(model, cut, namn, pdf, f'K-{nr:02d}')
            nr += 1
    return path

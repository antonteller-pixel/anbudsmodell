"""Armeringsmängder ur elementmodellen (snåla anbudsnyckeltal, ingen dimensionering).

Princip: minimiarmering där elementet inte är högt belastat, och tillägg bara där geometrin
kräver det (öppningskanter, väggbalk över öppning, överföringsbalkar). Nyckeltalen ligger i
config['armering'] så att de kan kalibreras mot fabrikens/konstruktörens utfall.

Varje regel: {"kategori": ..., "typ": regex (valfri), "kg_m2": per m² nettoarea,
              "kg_m3": per m³ betong, "kg_lm_oppning": per m öppningskant, "kg_st": per element,
              "anm": ...}
"""
import re
import pandas as pd

STANDARD = [
    # väggar
    {"kategori": "Innervägg", "typ": "Gråvägg 150", "kg_m2": 5.0, "kg_lm_oppning": 2.0, "kg_st": 10,
     "anm": "centriskt nät Ø6 s150 + kantarmering 2Ø10 + byglar; skarvjärn/lyft 10 kg/st"},
    {"kategori": "Innervägg", "typ": "Gråvägg", "kg_m2": 5.5, "kg_lm_oppning": 2.0, "kg_st": 10,
     "anm": "200: centriskt nät Ø6 s150 (3,0 kg/m²) + kantarmering 2Ø10 + U-byglar (~1,8 kg/m kant); skarvjärn mot bjälklag/lyft 10 kg/st"},
    {"kategori": "Yttervägg", "typ": "Halvsandwich", "kg_m2": 5.5, "kg_lm_oppning": 2.0, "kg_st": 10,
     "anm": "bärande innerskiva + kantbalk över fönster"},
    {"kategori": "Yttervägg", "typ": "Helsandwich", "kg_m2": 10.0, "kg_lm_oppning": 4.0, "kg_st": 8,
     "anm": "inner + ytterskiva, väggbalk över öppningar på entréplan"},
    {"kategori": "Yttervägg", "typ": "Källarvägg", "kg_m3": 45, "anm": "jordtryck, platsgjuten"},
    # bjälklag
    {"kategori": "Plattbärlag", "kg_m2": 6.0,
     "anm": "underkantsarmering + gitterbalkar i fabrik (spann ~6 m)"},
    {"kategori": "Pågjutning", "typ": "Pågjutning 2", "kg_m2": 4.0,
     "anm": "stödarmering över väggar + fördelning; bostad 270"},
    {"kategori": "Pågjutning", "typ": "Pågjutning 3", "kg_m2": 9.0,
     "anm": "podiebjälklag 400: stöd över balkar/överföring, gårdslast"},
    {"kategori": "Pågjutning", "typ": "Pågjutning 5", "kg_m2": 2.0, "anm": "HDF-pågjutning 50, nät"},
    {"kategori": "HDF", "kg_m2": 1.5, "anm": "spännarmering ingår i produkt; fogarmering/kantjärn på plats"},
    {"kategori": "RD", "kg_m3": 70, "anm": "massiv platta trapphus, korta spann"},
    {"kategori": "Balkong", "kg_m3": 85, "anm": "utkragande platta, exkl. infästningsdetalj"},
    # balkar och pelare
    {"kategori": "Balk", "typ": "RB 500x1000", "kg_m3": 140, "anm": "överföringsbalk"},
    {"kategori": "Balk", "typ": "RB", "kg_m3": 120},
    {"kategori": "Balk", "typ": "FB", "kg_m3": 150, "anm": "L-balk, konsol"},
    {"kategori": "Pelare", "kg_m3": 130, "anm": "4–8 längsjärn + byglar"},
]


def _rule(rules, kat, typ):
    for r in rules:
        if r['kategori'] == kat and (not r.get('typ') or re.search(r['typ'], typ)):
            return r
    return None


def compute(model):
    rules = model.cfg.get('armering', STANDARD)
    rows = []
    for e in model.elements:
        r = _rule(rules, e.kategori, e.typ)
        if not r:
            continue
        kg = 0.0
        a = e.area_netto or e.area or 0.0
        kg += r.get('kg_m2', 0) * a
        kg += r.get('kg_m3', 0) * (e.volym or 0)
        ops = getattr(e, 'openings', []) or []
        perim = sum(2 * (w + h) for _, w, _, h in ops)
        kg += r.get('kg_lm_oppning', 0) * perim
        kg += r.get('kg_st', 0)
        rows.append(dict(id=e.id, kategori=e.kategori, typ=e.typ, plan=e.plan, betong_m3=e.volym or 0,
                         area_m2=a, oppningskant_m=perim, armering_kg=kg, regel=r.get('anm', '')))
    df = pd.DataFrame(rows)
    sm = df.groupby(['kategori', 'typ']).agg(antal=('id', 'size'), area_m2=('area_m2', 'sum'),
                                             betong_m3=('betong_m3', 'sum'), armering_kg=('armering_kg', 'sum'),
                                             regel=('regel', 'first')).reset_index()
    sm['kg_per_m3'] = (sm.armering_kg / sm.betong_m3.where(sm.betong_m3 > 0)).round(0)
    sm['kg_per_m2'] = (sm.armering_kg / sm.area_m2.where(sm.area_m2 > 0)).round(1)
    sm = sm.round({'area_m2': 0, 'betong_m3': 1, 'armering_kg': 0})
    return df, sm


def write(model, outdir):
    import os
    df, sm = compute(model)
    path = os.path.join(outdir, 'mangdlista.xlsx')
    with pd.ExcelWriter(path, mode='a', engine='openpyxl', if_sheet_exists='replace') as xw:
        sm.to_excel(xw, sheet_name='Armering', index=False)
        df.to_excel(xw, sheet_name='Armering per element', index=False)
    tot = sm.armering_kg.sum()
    btg = sm.betong_m3.sum()
    md = ['\n## Armering (snåla anbudsnyckeltal)\n',
          f'Totalt **{tot / 1000:.1f} ton** armering på {btg:.0f} m³ betong (snitt {tot / btg:.0f} kg/m³). '
          'Minimiarmering där elementen är lågt belastade; tillägg bara vid öppningskanter, väggbalkar, '
          'överföringsbalkar och podiebjälklag. Spännarmering i HDF ingår i produkten.\n',
          sm[['kategori', 'typ', 'antal', 'betong_m3', 'armering_kg', 'kg_per_m3', 'kg_per_m2', 'regel']].to_markdown(index=False)]
    with open(os.path.join(outdir, 'rapport.md'), 'a') as f:
        f.write('\n'.join(md) + '\n')
    return sm

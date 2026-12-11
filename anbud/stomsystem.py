"""Konstruktörens stomsystemsritningar (Bluebeam-markeringar på A-planer) -> IFC-koordinater.

Structor (Bärnstenen 1&2, 2026-09-29) har ritat bärningen som färgade linjer, cirklar och
ytor ovanpå arkitektens planer. Färgerna följer bladets teckenförklaring:
  blå heldragen        bärande hel-/halvsandwich (SW)
  rosa heldragen       bärande betongvägg V200 med öppningar
  grön heldragen       bärande betongvägg V200 utan öppningar (= hög balk)
  gul heldragen        ej bärande betongvägg V200 alt. lättvägg
  lila streckad        bärande vägg i underliggande våning (info)
  magenta streckprick  vägg i ovanliggande våning = hög balk (info)
  blå streckprick      balk integrerad med plattbärlag
  cyan streckprick     flänsbalk
  ljusblå cirkel       pelare i utfackningsvägg;  orange cirkel  pelare min 350 (500 under höghuset)
  ytor                 HDf 38, HDf 27, plattbärlag sänkt del, plattbärlag tjockare del (350)
Bladen passas in mot arkitektens IFC (likformighetstransform: skala, rotation, förskjutning),
se scripts/registrera_stomsystem.py. Transformerna sparas i projektets config.
"""
import math, re
import numpy as np
from shapely.geometry import LineString, Point, Polygon

KL = {((0.5, 0.5, 1.0), False): 'SW', ((1.0, 0.5, 1.0), False): 'V200_opp', ((0.0, 1.0, 0.0), False): 'V200_hogbalk',
      ((1.0, 1.0, 0.0), False): 'ejbar', ((0.5, 0.0, 0.5), True): 'bar_under', ((1.0, 0.0, 0.5), True): 'hogbalk_ovan',
      ((0.0, 0.0, 1.0), True): 'balk_pb', ((0.0, 1.0, 1.0), True): 'flansbalk'}
CI = {(0.0, 0.5, 0.75): 'pelare_utfack', (1.0, 0.5, 0.0): 'pelare', (1.0, 0.0, 0.0): 'anm'}
PO = {(1.0, 1.0, 0.5): 'HDF380', (1.0, 0.71, 0.5): 'HDF270', (0.5, 1.0, 0.5): 'PB_sankt', (1.0, 0.5, 1.0): 'PB_350'}
BARANDE = ('SW', 'V200_opp', 'V200_hogbalk')


def read_annots(pdf_path):
    """Alla markeringar per sida: typ, färg, streckad, hörn, rektangel, text."""
    import fitz
    d = fitz.open(pdf_path)
    pages = []
    for p in d:
        L = []
        for a in p.annots():
            cl = a.colors.get('stroke')
            L.append(dict(t=a.type[1], c=tuple(round(x, 2) for x in cl) if cl else None, dash=bool(a.border.get('dashes')),
                          v=[tuple(v) for v in (a.vertices or [])], r=tuple(a.rect), txt=a.info.get('content', '')))
        ws = p.get_text('words')
        lw = [w for w in ws if w[4] in ('Anmärkning', 'tjockare', 'Flänsbalk', 'Bärande', 'HDf')]
        leg = (min(w[0] for w in lw) - 140, min(w[1] for w in lw) - 20, max(w[2] for w in lw) + 400, max(w[3] for w in lw) + 20) if lw else None
        pages.append(dict(annots=L, legend=leg))
    return pages


def transform(page_tf):
    s, rot, tx, ty = page_tf
    a = math.radians(rot)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    t = np.array([tx, ty])
    return lambda p: tuple(s * (R @ np.array([p[0], -p[1]])) + t), s


def classify(page, page_tf):
    """Markeringar på ett blad -> [(klass, geometri i IFC-koordinater)]."""
    tf, s = transform(page_tf)
    lb = page['legend']
    inleg = (lambda p: lb[0] < p[0] < lb[2] and lb[1] < p[1] < lb[3]) if lb else (lambda p: False)
    items = []
    for a in page['annots']:
        if a['t'] == 'Line' and len(a['v']) == 2 and not inleg(a['v'][0]):
            kl = KL.get((a['c'], a['dash']))
            if kl:
                items.append((kl, LineString([tf(a['v'][0]), tf(a['v'][1])])))
        elif a['t'] == 'Circle':
            x0, y0, x1, y1 = a['r']
            if inleg((x0, y0)):
                continue
            kl = CI.get(a['c'])
            c = Point(tf(((x0 + x1) / 2, (y0 + y1) / 2)))
            if kl == 'anm':
                items.append((kl, c.buffer(s * (x1 - x0) / 2)))
            elif kl:
                items.append((kl, c))
        elif a['t'] in ('Polygon', 'Square'):
            if a['t'] == 'Square':
                x0, y0, x1, y1 = a['r']
                pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            else:
                pts = a['v']
            if not pts or inleg(pts[0]):
                continue
            kl = PO.get(a['c'])
            if kl and len(pts) >= 3:
                items.append((kl, Polygon([tf(p) for p in pts]).buffer(0)))
        elif a['t'] == 'FreeText' and not inleg((a['r'][0], a['r'][1])) and a['txt'] and 'Stomsystem' not in a['txt']:
            x0, y0, x1, y1 = a['r']
            items.append(('text', (Point(tf(((x0 + x1) / 2, (y0 + y1) / 2))), a['txt'].replace('\r', ' ').replace('\n', ' '))))
    return items


def load(cfg_ss, base):
    """cfg_ss: [{'pdf':..., 'hus':..., 'plan_forsta': 9, 'transform': {'1': [s, rot, tx, ty], ...}}]"""
    import os
    out = {}
    for b in cfg_ss:
        pages = read_annots(os.path.join(base, b['pdf']))
        for i, pg in enumerate(pages):
            tf = b['transform'].get(str(i + 1))
            if not tf:
                continue
            out[(b['hus'], b['plan_forsta'] + i)] = classify(pg, tf)
    return out

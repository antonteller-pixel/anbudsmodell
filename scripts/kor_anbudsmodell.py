#!/usr/bin/env python3
"""Kör blind anbudsmodell för ett projekt.

    python3 scripts/kor_anbudsmodell.py projekt/bergkristallen2/config.json

Skriver till <projektmapp>/ut/: mangdlista.xlsx, elementlista.csv, rapport.md,
anbudsmodell.ifc och kontrollbilder i bilder/.
"""
import sys, os, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from anbud.model import Model
from anbud.model_v3 import ModelV3
from anbud.model_v4 import ModelV4
import json
from anbud import export

cfg = sys.argv[1] if len(sys.argv) > 1 else 'projekt/bergkristallen2/config.json'
out = os.path.join(os.path.dirname(cfg), 'ut' + ('_' + os.path.basename(cfg)[7:-5] if os.path.basename(cfg).startswith('config_') else ''))
m = {'v3': ModelV3, 'v4': ModelV4, 'v5': ModelV4}.get(json.load(open(cfg)).get('modell'), Model)(cfg).run()
df, sm, st, ar = export.write_tables(m, out)
export.write_report(m, df, sm, st, out)
from anbud import armering
arm = armering.write(m, out)
export.write_plots(m, out)
export.write_ifc(m, os.path.join(out, 'anbudsmodell.ifc'))
cj = json.load(open(cfg))
if cj.get('sektioner'):
    from anbud import ritningar
    from shapely.geometry import LineString
    ritningar.write_pdf(m, os.path.join(out, 'stomritningar.pdf'),
                        [(n, LineString([(a, b), (c, d)])) for n, a, b, c, d in cj['sektioner']])
print(sm.to_string(index=False))
print(arm[['kategori', 'typ', 'betong_m3', 'armering_kg', 'kg_per_m3', 'kg_per_m2']].to_string(index=False))
print('->', out)

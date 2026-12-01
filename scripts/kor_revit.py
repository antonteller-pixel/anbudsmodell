#!/usr/bin/env python3
"""Kör anbudsmodell för Revit-PDF-projekt (+ ev. arkitekt-IFC):
python3 scripts/kor_revit.py projekt/<p>/config.json [utmapp]
Skriver mängdlista, elementlista, armering, IFC, stomritningar.pdf och bilder/."""
import sys, os, json, warnings, pickle
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from shapely.geometry import LineString
from anbud.model_revit import ModelRevit
from anbud import export, armering, ritningar, bilder3d
cfg = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(cfg), 'ut')
m = ModelRevit(cfg).run()
os.makedirs(out, exist_ok=True)
df, sm, st, ar = export.write_tables(m, out)
arm = armering.write(m, out)
print(sm.to_string(index=False))
pickle.dump(m.elements, open(os.path.join(out, 'elements.pkl'), 'wb'))
sek = [(n, LineString([(a, b), (c, d)])) for n, a, b, c, d in m.cfg.get('sektioner', [])]
ritningar.write_pdf(m, os.path.join(out, 'stomritningar.pdf'), sek)
bilder3d.write_pngs(m, os.path.join(out, 'bilder'), sek)
if '--utan-ifc' not in sys.argv:
    export.write_ifc(m, os.path.join(out, 'anbudsmodell.ifc'))
print('->', out)

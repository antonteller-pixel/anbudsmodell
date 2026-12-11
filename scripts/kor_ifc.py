#!/usr/bin/env python3
"""Kör anbudsmodell ur arkitekt-IFC + konstruktörens stomsystem (Bluebeam-PDF):
python3 scripts/kor_ifc.py projekt/<p>/config.json [utmapp] [--utan-ifc]"""
import sys, os, pickle, warnings, time
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from anbud.model_ifc import ModelIFC
from anbud import export, armering
cfg = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else os.path.join(os.path.dirname(cfg), 'ut')
t = time.time()
m = ModelIFC(cfg).run()
print('modell klar', round(time.time() - t), 's,', len(m.elements), 'element')
os.makedirs(out, exist_ok=True)
pickle.dump(m, open(os.path.join(out, 'modell.pkl'), 'wb'))
df, sm, st, ar = export.write_tables(m, out)
armering.write(m, out)
print(sm.to_string(index=False))
if '--utan-bilder' not in sys.argv:
    from anbud import ritningar_ifc
    ritningar_ifc.write_all(m, out)
if '--utan-ifc' not in sys.argv:
    export.write_ifc(m, os.path.join(out, 'anbudsmodell.ifc'))
print('->', out)

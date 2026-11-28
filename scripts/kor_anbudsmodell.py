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
from anbud import export

cfg = sys.argv[1] if len(sys.argv) > 1 else 'projekt/bergkristallen2/config.json'
out = os.path.join(os.path.dirname(cfg), 'ut' + ('_' + os.path.basename(cfg)[7:-5] if os.path.basename(cfg).startswith('config_') else ''))
m = Model(cfg).run()
df, sm, st, ar = export.write_tables(m, out)
export.write_report(m, df, sm, st, out)
export.write_plots(m, out)
export.write_ifc(m, os.path.join(out, 'anbudsmodell.ifc'))
print(sm.to_string(index=False))
print('->', out)

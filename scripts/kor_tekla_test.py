#!/usr/bin/env python3
"""Tekla-test: converter-anpassad IFC för ett urval hus/plan ur en körd modell.
python3 scripts/kor_tekla_test.py <modell.pkl> <utmapp> [--byggnad "Bärnstenen 1"] [--plan "B1 Plan 10,B1 Plan 11,B1 Plan 12"]"""
import sys, os, pickle, argparse, warnings, json
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from anbud import tekla_ifc
ap = argparse.ArgumentParser()
ap.add_argument('pkl'); ap.add_argument('ut')
ap.add_argument('--byggnad', default='Bärnstenen 1')
ap.add_argument('--plan', default='B1 Plan 10,B1 Plan 11,B1 Plan 12')
ap.add_argument('--namn', default='barnstenen_B1_plan10-12')
a = ap.parse_args()
m = pickle.load(open(a.pkl, 'rb'))
plans = [p.strip() for p in a.plan.split(',')]
os.makedirs(a.ut, exist_ok=True)
for schema, suf in (('IFC4', 'ifc4'), ('IFC2X3', 'ifc2x3')):
    p = os.path.join(a.ut, f'{a.namn}_{suf}.ifc')
    stat, origin = tekla_ifc.write(m, p, schema, a.byggnad, plans)
    print(schema, p, stat, 'origo', origin)
json.dump({'origo_sweref99_1800': origin, 'antal': stat, 'plan': plans, 'byggnad': a.byggnad},
          open(os.path.join(a.ut, 'info.json'), 'w'), ensure_ascii=False, indent=1)

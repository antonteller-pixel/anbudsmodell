# anbud – blind anbudsmodell ur arkitektens PDF

Agentens kärna. Läser A-planer (vektor-PDF från AutoCAD med BSAB-lager) och bygger en
stommodell för anbud – utan konstruktörens underlag.

| Modul | Gör |
|---|---|
| `pdfplan.py` | PDF -> geometri i meter. Lager: `A-27B` bärande innervägg, `A-27C` yttervägg/balkong, `A-27D` pelare, `A-42D` fönster, `A-43C` lättväggar, `A-------H--` svarta fyllningar. Hittar väggar som linjepar, byggnadskonturer, balkonger (utskjutande delar), pelare. |
| `model.py` | Element: ytterväggar (hel/halvsandwich), gråväggar, plattbärlag (automatisk utläggning i fält mellan bärlinjer), balkonger, och **överföringsbalkar/pelare** där bostadsplanets väggar saknar stöd i entréplanet. |
| `export.py` | Mängdlista (xlsx/csv), rapport.md, kontrollbilder, IFC4 (IfcWall/IfcSlab/IfcBeam/IfcColumn/IfcPlate med pset `Anbud`). |

Kör: `python3 scripts/kor_anbudsmodell.py projekt/<projekt>/config.json`

Projektets `config.json` anger vilka PDF-blad som är vilket plan, golvnivåer (ur sektioner),
upprepningar (typplan), byggnadsindelning och alla antaganden (tjocklekar, elementlängder,
öppningshöjder, loggior som räknats manuellt).

Tumregler (från Anton): bostäder -> plattbärlag; entréplan helsandwich, ovan halvsandwich;
första bjälklaget över entréplan är ett överföringsbjälklag med många balkar och pelare.

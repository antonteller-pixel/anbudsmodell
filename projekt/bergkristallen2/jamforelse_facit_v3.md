# Bergkristallen 2: blind anbudsmodell v3 jämförd med facit

**v3** (`config_v3.json`, `anbud/model_v3.py`) är byggd från samma A-bygglovsritningar som v1. Den här gången har även fasadritningarna använts (blad 14–19) för att mäta öppningshöjder. Reglerna är generella och lärda av hur konstruktören har tänkt i facit. Inga mängder är kopierade.

## Totalt: v1, v3 och facit

| Post | v1 | v3 | Facit | v3 mot facit |
|---|---|---|---|---|
| Gråväggar bostadsplan 11–16 | 319 st · 3 610 m² | 272 st · 3 544 m² · 1 284 m | 260 st · 3 692 m² · 1 338 m | antal +5 %, area −4 % |
| Gråväggar plan 10 | 33 st · 609 m² | 32 st · 607 m² | ≈47 st · ≈718 m² | area −15 % |
| Halvsandwich, brutto | 215 st · 3 732 m² | 221 st · 3 751 m² | 203 st · 3 529 m² | +6 % |
| Halvsandwich, netto | 3 232 m² (+25 %) | **2 738 m²** | 2 578 m² | **+6 %** |
| Helsandwich plan 10 | 83 st · 1 025 m² | **33 st** · 1 033 m² brutto · 767 netto | 48 st · 865 brutto · 636 netto | antal −31 %, netto +21 % |
| Plattbärlag | 545 st | 563 st · 6 168 m² (390 hela + 173 passbitar) | 632 st · 6 933 m² | antal −11 %, area −11 % |
| HDF 320 över gården | inte mängdat | 49 st · 429 m² | 65 st · 557 m² | −23 % |
| Balkonger inklusive loggior | 68 st · 318 m² | 68 st · 299 m² | 78 st · 445 m² | antal −13 %, area −33 % |
| Balkar under bjälklag 11 | 89 st · 288 m | **47 st · 242 m** (RB 500×1000 22 st/151 m, RB 400×800 15 st/34 m, FB 10 st/57 m) | 36 st · 201 m (RB 24/140, FB 6/44, D 6/17) | antal +31 %, längd +20 % |
| Betongpelare | 64 st | **29 st** RP 400–500 | 32 st RP | −9 % |
| Trä- och stålpelare | – | 25 trä enligt A + 16 VKR150 | 24 trä + 15 VKR150 | stämmer |

## Per plan (antal)

| | P10 | P11 | P12 | P13 | P14 | P15 | P16 |
|---|---|---|---|---|---|---|---|
| Gråvägg v3 | 32 | 54 | 48 | 48 | 48 | 48 | 26 |
| Gråvägg facit | ≈47 | 55 | 53 | 50 | 50 | 50 | 29 |
| Halvsandwich v3 | – | 44 | 39 | 39 | 39 | 40 | 20 |
| Halvsandwich facit | – | 32 | 32 | 35 | 35 | 35 | 14 |
| Plattbärlag v3 | – | 117 (+49 HDF) | 82 | 79 | 79 | 79 | 40 (+41 tak H7) |
| Plattbärlag facit | – | 97 (+65 HDF) | 98 | 98 | 98 | 98 | 98 |

## Vad som blev bättre i v3
- **Fönsteröppningar:** öppningarna mäts nu per fönster ur lager A-42D. Höjden tas ur fasadritningarna (median 1,67 m, dörrar 2,3 m). Netto/brutto blev 0,73, vilket är exakt facits värde. Halvsandwich netto gick från +25 % till +6 %.
- **Bärning plan 10:** överföringsbalkar läggs nu bara under huvudbärlinjer, alltså väggar som är minst 4,5 m långa och går igenom till plan 12. Balkarna är tunga RB 500×1000 vid spann över 4 m. Helsandwich i podiefasaden bär som väggbalk. Resultatet är 47 balkar på 242 m mot tidigare 89 balkar på 288 m, och 29 betongpelare mot tidigare 64. Facit har 36 balkar och 32 pelare.
- **Pelartyper:** de små 300×300-rutorna i A-planen tolkas nu som trä- eller stålpelare (25 st mot 24 i facit). Hörnloggiorna får VKR150 (16 st mot 15 i facit).
- **Elementlängder:** median gråvägg är 5,5 m (facit 5,75 m) och median halvsandwich 5,75 m (facit 5,44 m). Antalet gråväggar på bostadsplanen ligger nu inom 5 %.
- **HDF** mängdas över gården, och nettoarean räknas utan väggar.
- **Detaljnivå:** IFC:n har nu enskilda plattbärlag och HDF-plattor, öppningar som urtag i väggarna, balk- och pelarsektioner och balkongplattor. Det finns också stomritningar i PDF.

## Kvarvarande avvikelser
1. **Plattbärlag cirka 80 per typplan mot 98:** facit lägger fler plattor på grund av fler passbitar och fler och kortare fält runt trapphus och schakt. Modellen saknar en regel för de ytor som pågjuts på plats och för plattor runt schakt.
2. **HDF −23 %:** HDF-ytan avgränsas av husens kontur. Facit lägger HDF också in under delar av husen kring gården.
3. **Balkonger −13 % i antal och −33 % i area:** loggiorna på plan 11 och 16 saknas fortfarande. Balkongplattorna mäts dessutom bara som det utkragande partiet. Facits plattor är större (cirka 5,7 m²) eftersom de går in över väggliv.
4. **FB-balkar längs de diagonala gårdskanterna:** v3 lägger L-balkar längs HDF-kanter som saknar stöd, även längs de yttre diagonalerna. Där har facit i stället helsandwich eller vägg. Det ger cirka 25 m för mycket.
5. **Helsandwich:** 33 element mot 48, alltså för långa. Netto +21 % eftersom podiets glaspartier, som entréer och lokaler, är större än en schablonhöjd på 2,8 m ger.
6. **Halvsandwich plan 11 och 16:** för många element (44 mot 32 och 20 mot 14). Skarvar läggs vid varje innervägg som möter fasaden, men konstruktören skarvar bara vid lägenhetsskiljande väggar.
7. **Gråväggar plan 10:** −15 %. Väggarna på podiet ritas delvis bara som fyllningar, och vissa kontreforer saknas.

## Nästa steg för agenten
- Lägga plattbärlag runt schakt och trapphus och kalibrera passbitsregeln.
- Låta HDF gå in under husen när fältet saknar mellanstöd.
- Mäta balkongplattan till väggliv, och söka loggior även på första och sista bostadsplanet.
- Lägga FB bara på gårdskanter som saknar vägg under.
- Skarva sandwich vid lägenhetsskiljande väggar: väggar som är minst 200 mm tjocka och går hela djupet.

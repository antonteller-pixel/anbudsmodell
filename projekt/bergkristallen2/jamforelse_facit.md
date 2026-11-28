# Bergkristallen 2: blind anbudsmodell jämförd med konstruktörens facit

**Blind modell:** commit `a2f58fd` (`projekt/bergkristallen2/ut/`). Den byggdes enbart från A-bygglovsritningarna (PDF) och rambeskrivningen, plus Antons förutsättningar: plattbärlag, helsandwich på plan 10, halvsandwich ovanför och överföringsbalkar i första bjälklaget. Facit öppnades först när den modellen var committad.

**Facit:** OOD:s Tekla-listor (V, VI, SW, Plattbärlag, HDF, B, RB, FB, RD, RP, stål- och träpelare) och Tekla-IFC:n. Antal per plan är hämtade från IFC:ns höjdlägen.

## Totalt

| Post | Blind modell | Facit | Avvikelse |
|---|---|---|---|
| Gråväggar bostadsplan 11–16 | 319 st · 3 610 m² · 1 308 m | 260 st · 3 692 m² · 1 338 m (h 2 760) | area −2 %, längd −2 %, antal +23 % |
| Gråväggar plan 10 | 33 st · 609 m² · 154 m | ≈47 st · ≈718 m² (h 3 500–4 330) | area −15 % |
| **Gråväggar totalt** | **352 st · 4 218 m²** | **307 st · 4 410 m²** | **−4 % area, +15 % antal** |
| Halvsandwich plan 11–16 | 215 st · 3 732 m² brutto · 3 232 netto · 1 232 m | 203 st · 3 529 brutto · 2 578 netto · 1 172 m | brutto +6 %, netto +25 %, antal +6 % |
| Helsandwich plan 10 | 83 st · 1 025 m² brutto · 731 netto · 236 m | SW 48 st · 865 brutto · 636 netto · 220 m | brutto +18 %, längd +7 %, antal +73 % |
| Bjälklag, area | 8 656 m² brutto (inklusive väggar) | Plattbärlag 6 933 + HDF 557 = 7 490 m² | +16 % |
| Plattbärlag, antal | 545 st | 632 st (+65 HDF) | −14 % |
| Balkonger | 68 st (48 utkragande + 20 loggior) · 318 m² | 78 st · 445 m² | antal −13 %, area −29 % |
| Balkar plan 10 | 89 st · 288 m (40 överföring 161 m + 49 fasad 127 m) | 36 st · 201 m (RB 24/140 m, FB 6/44 m, RD 6/17 m) | överföringsbalkar 161 m mot RB+RD 157 m stämmer; fasadbalkarna är överskott |
| Pelare plan 10 | 64 st (34 ritade + 30 tillagda) | 32 st RP betong (+24 träpelare, +15 stålpelare VKR150) | dubbelt så många betongpelare |
| HDF | ingen mängd, bara flaggat: 430–720 m² med spann > 8 m i podiet | 65 st · 557 m² i bjälklag plan 11 | rätt identifierat, inte mängdat |
| Källarvägg plan 09 | 10 st · 134 m² | saknas i elementlistorna (troligen platsgjuten) | |

## Per plan (antal)

| | P10 | P11 | P12 | P13 | P14 | P15 | P16 | Tak H8 |
|---|---|---|---|---|---|---|---|---|
| Gråvägg, blind (inkl. 250–340) | 33 | 61 | 57 | 57 | 57 | 58 | 29 | |
| Gråvägg, facit | ≈47 | 55 | 53 | 50 | 50 | 50 | 29 | |
| Halvsandwich, blind | – | 48 | 37 | 37 | 37 | 37 | 19 | |
| Halvsandwich, facit | – | 32 | 32 | 35 | 35 | 35 | 14 | |
| Balkong, blind | – | 4 | 15 | 15 | 15 | 15 | 4 | |
| Balkong, facit | – | 6 | 16 | 16 | 16 | 16 | 8 | |
| Plattbärlag, blind | – | 119 | 75 | 76 | 76 | 76 | 38+40* | 37 |
| Plattbärlag, facit | – | 97 (+65 HDF) | 98 | 98 | 98 | 98 | 98 | 45 |

\* Plan 16 = Hus 8:s golv plus Hus 7:s tak, som ligger på samma nivå. Facit räknar dem ihop.

## Det som stämde bra
- **Gråväggar på bostadsplanen:** area och längd träffar inom 2 %, och vägghöjden 2 760 mm blev exakt rätt (3 030 − 270). Lager A-27B och svarta fyllningar ger pålitliga bärlinjer.
- **Halvsandwich brutto:** +6 % med våningshöjd 3 030 mm (facit 3 010).
- **Överföringsbalkar under innerväggar på plan 11:** 161 m mot 157 m (RB+RD). Behovet av bärning i första bjälklaget går att läsa ut med geometri.
- **Bjälklagsnivåer och antal våningar per hus** (Hus 7 plan 11–15, Hus 8 plan 11–16) stämmer.

## Avvikelser och orsak
1. **Fönsteröppningar underskattade:** netto/brutto för halvsandwich är 0,87 i min modell och 0,73 i facit. Öppningslängden från planen gånger en antagen höjd på 2,0 m räcker inte. Öppningarna behöver mätas på fasadritningarna, alternativt med en schablon på cirka 27 % för bostäder.
2. **Helsandwich bär som väggbalk:** konstruktören löser fasaden på plan 10 med SW-element som spänner över öppningarna och bara 6 FB-balkar. Mina 49 fasadbalkar dubblerar alltså bärningen.
3. **För många pelare:** ändstöd lades där balken inte nådde en ritad vägg. Dessutom är troligen 24 av de 300×300-rutor som ritats i A-planen de träpelare som finns i facit, inte betong. Stålpelarna VKR150 (3 per bostadsplan) missades helt.
4. **Plattbärlag:** facit har cirka 98 plattor per bostadsplan (medel 11 m², spann cirka 5 m, 27 % passbitar). Min utläggning ger cirka 76. Brutto-arean inkluderar dessutom väggarna (+16 %).
5. **Elementindelning:** jag delade efter en schablon på max 7,2 m och efter varje knick i konturen. Det ger för många korta helsandwich-element på plan 10 (83 mot 48) och för många gråväggar (avstånd mellan skarvar cirka 4,1 m mot 5,1 m i facit).
6. **Balkonger:** loggiorna på plan 11 och 16 missades, och den schablonmässiga loggiaarean på 5 m² är för liten (facit har i snitt 5,7 m², profil 1 820 × 180 dominerar).
7. **HDF i podiet:** spannen över 8 m flaggades men mängdades inte. Facit har HDF 320, 557 m².

## Regeljusteringar för agenten (v2, `config_v2.json`)
v2 använder generella regler. Inga mängder är kopierade från facit:
- `fasadbalk_under_ytterväggar: false` ger 40 balkar på 161 m (facit 36 st, 201 m) och 22 tillagda pelare i stället för 30.
- `bjalklag_netto_utan_vaggar: true` ger en nettoarea på 7 730 m² (facit PB + HDF 7 490 m², alltså +3 %).
- `plattbarlag_val: kortast_spann` lägger plattorna så att spannet blir kortast, som konstruktören gjort.

Nästa steg för agenten: mäta öppningar på fasadritningarna, lägga till en regel för passbitar i plattbärlagsutläggningen, ta fram en riktig elementindelning (skarvar vid lägenhetsskiljande väggar) och en HDF-mängd när spannet överstiger 8 m.

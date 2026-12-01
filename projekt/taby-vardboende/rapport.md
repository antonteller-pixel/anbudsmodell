# Täby Vårdboende – anbudsmodell stomme

**Projekt:** Täby Vårdboende (på ritningarna "Bergkristallen 3"), Täby Park kv 1, Hus B. SÄBO med 100 lägenheter, 6 våningar plus en mindre källare, BTA 8 320 m². Beställare Consto AB / Reliwe, anbud 2026-12-18.
**Underlag:** bygglovs-/förfrågningsritningar A (PDF 2026-11-10), rambeskrivning, arkitektmodell A-40-V-B00.ifc (2026-09-24).
**Modell:** byggd enbart ur förfrågningsunderlaget (inget facit finns). Ej konstruktionshandling.

## 1. Valt stomsystem (antaganden)

Rambeskrivningen säger att *"Entreprenören har rätt att välja stomsystem"*. Den kräver betong i lägenhetsskiljande väggar i första hand, hisschakt i betong ≥ 200, fasad av tegel/puts, fri rumshöjd ≥ 2 500 och inga fristående pelare i bostäder. Därför är detta valt:

| Del | Val |
|---|---|
| Bjälklag bostadsplan | Plattbärlag 50 + pågjutning 220 = **270 mm**. A-modellen har också 270 mm. |
| Längre spann (7,8–9 m) | HDF 220 + 50 pågjutning (samma totalhöjd 270) |
| Trapphus och hiss | RD massiva prefabplattor runt schakten |
| Plan 10 (entréplan) | **Helsandwich** (ytterskiva bär tegel/puts) |
| Plan 11–16 | **Halvsandwich** (bärande innerskiva 150) med tegel/puts utanpå |
| Innerväggar | Gråvägg betong 200 (lgh-skiljande och schakt). Gråvägg 250 där planen visar det. |
| Källare plan 09 | Källarväggar betong 250 platsgjutna, grundplatta 600, platta på mark plan 10 300 |
| Överföring plan 10 → 11 | Betongbalkar RB och pelare RP 400x400 där bostadsväggarna saknar stöd i entréplanet |
| Balkonger | Prefab balkongplattor 200 |

Regler som modellen följer:
- Inga snedskurna plattor: plattorna är raka rektanglar.
- Högst en passbit per fält. Plattbärlag har passbit ≥ 1,2 m. HDF har längsgående passbit ≥ 0,6 m.
- Inget bjälklagselement spänner över en vägg i våningen under. Kontrollen ger 0 fel.
- Ytterväggsskarvar hamnar aldrig i en öppning.
- Väggelement är högst 9 m långa.
- Det som inte ryms i hela plattor eller passbitar redovisas som platsgjuten igjutning, totalt 157 m².

## 2. Underlag och tolkning

- Revit-PDF:erna saknar lager. Väggarna tolkades ur linjetjocklek och parallella linjepar. Ytterväggar har tjockleken 0,48. Betongväggar 0,17–0,33 räknas som bärande. Tunnare väggar räknas som lätta.
- **A-modellen (IFC) är äldre än PDF:erna:** 2026-09-24 mot 2026-11-10. Ytterkonturen stämmer (96 %), men planlösningen skiljer sig, särskilt i västra flygeln. **PDF:erna styr därför planlösningen.** IFC:n används för nivåer och fönster-/dörrhöjder.
- **Nivåer:**

| Plan | Golv | Våningshöjd |
|---|---|---|
| 09 | +17,6 | 3,0 |
| 10 | +20,6 | 4,4 |
| 11–14 | +25,0, +28,0, +31,0, +34,0 | 3,0 |
| 15 | +37,0 | 3,6 |
| 16 | +40,6 | 3,0 |
| Tak | +43,6 | |

- **Typfönster plan 11–14:** bröstning 0,55, höjd 1,71. Öppningarna mättes per vägg ur IFC där den stämmer, annars används ritningens schablon.
- Schakt (trapphus, hiss) lades manuellt efter planritningarna, se `config.json`.

## 3. Mängder i sammandrag

Hela mängdlistan finns i `mangdlista.xlsx`. Elementlistan med id, plan, mått, area och volym finns i `elementlista.csv`.

| Element | Antal | Mängd |
|---|---|---|
| Plattbärlag 50 (hela 2,4 m) | 299 st | 3 087 m² |
| Plattbärlag 50 passbit (1,2–2,35 m) | 361 st | 2 710 m² |
| Pågjutning 220 på plattbärlag | | 5 535 m² / 1 218 m³ |
| HDF 220 (+ passbit) | 37 + 41 st | 694 m² |
| RD massiv 270 vid trapphus/hiss | 36 st | 217 m² |
| Platsgjuten igjutning 270 | 77 ytor | 157 m² |
| Halvsandwich plan 11–16 | 167 st | 3 361 m² brutto / 2 453 m² netto |
| Helsandwich plan 10 | 54 st | 1 043 m² brutto / 790 m² netto |
| Gråvägg 200 | 342 st | 4 551 m² |
| Gråvägg 200 källare + 250 | 18 st | 216 m² |
| Källarvägg betong 250 | 23 st | 310 m² |
| Balkar RB 400x500 / RB 500x700 | 46 / 8 st | 238 / 49 m |
| Pelare RP 400x400 | 33 st | 112 m |
| Balkongplattor 200 | 9 st | 189 m² |
| Grundplatta källare 600 / platta på mark 300 | | 446 / 695 m² |
| **Betong totalt** (inkl. pågjutning, exkl. HDF-kanaler) | | **≈ 3 870 m³** |

Bjälklag per plan (m², elementets yta inklusive upplag):

| Bjälklag | Plattbärlag | HDF | RD | Igjutning |
|---|---|---|---|---|
| 10 (över källare) | 179 | 161 | 20 | 2 |
| 11 | 840 | 19 | 47 | 42 |
| 12 | 892 | 93 | 30 | 10 |
| 13 | 849 | 123 | 30 | 21 |
| 14 | 856 | 102 | 30 | 33 |
| 15 | 890 | 93 | 30 | 10 |
| 16 | 889 | 44 | 30 | 20 |
| Tak | 403 | 60 | – | 19 |

Ett typbjälklag har cirka 96 plattbärlag, varav ungefär hälften passbitar. Rummen är cirka 4,6–4,9 m breda, så det blir en hel platta plus en passbit per rum.

## 4. Överföring i bjälklag 11 (entréplan → bostäder)

Plan 10 innehåller entré, verksamhet och LSS/lokaler med annan väggindelning än bostadsplanen. **32 balkar och 27 pelare** krävs under bjälklag 11:
- Balkar RB 400x500, och RB 500x700 över 4 m spann.
- 11 pelare är ritade i A-planen. 16 är tillagda balkstöd.

Se ritning *Plan 10 (under bjälklag 11)* och `bilder/stomplan_Plan_10_under_bjalklag_11.png`.

**Förbättringsförslag:** om LSS- och lokalväggarna på plan 10 samordnas med lägenhetsväggarna på plan 11, så att de står rakt under varandra, försvinner merparten av överföringsbalkarna. Det är värt att lyfta med arkitekten och beställaren tidigt.

## 5. Övriga plan

- **Bjälklagsbalkar på plan 11–16:** i knuten mellan flyglarna (gemensamhetsytor, korridorkorsning vid x≈53–58) och i ett par korridorer sluter väggarna inte fälten. Modellen har lagt 3–5 balkar RB 400x500 per plan där, med 6 tillagda pelare. **Detta behöver ses över:**
  - Rambeskrivningen förbjuder fristående pelare i bostäder.
  - Ett par balkar har långa spann, upp till cirka 11,6 m, som inte bärs ordentligt på alla plan.
  - Alternativen är att placera pelarna i vägglivet, att använda väggskivor eller HDF med längre spann.
- **Bjälklag 16 / takterrass:** plan 16 är indraget. Västra delen av bjälklag 16 är takterrass med vinterträdgård. Bjälklaget räknas som vanligt plattbärlag 270, men terrassen ger högre last (jord/plattor/snö) och kan kräva tätare stöd eller tjockare pågjutning. **Vinterträdgården i trä ingår inte.**
- **Plan 15** har våningshöjd 3,6 m, vilket ger högre väggelement.
- **Balkonger:** norrbalkongen (cirka 11 m) på plan 11–15 och en mindre balkong i NO-hörnet på plan 11–14 modelleras som prefabplattor 200. Infästningarna ingår inte.

## 6. Öppna frågor till beställaren / konstruktören

1. Är A-modellen (2026-09-24) inaktuell? PDF:erna (2026-11-10) har en annan planlösning i västra flygeln.
2. Kan LSS- och lokalväggarna på plan 10 samordnas med bostadsväggarna? Det skulle minska överföringen, se avsnitt 4.
3. Vilka laster och vilken uppbyggnad gäller för takterrassen och vinterträdgården på plan 16?
4. Ska fasadens tegel bäras av sandwichens ytterskiva, eller av konsoler / murad grund? Det påverkar valet mellan halv- och helsandwich.
5. Vilken krankapacitet och elementlängd gäller? Modellen använder högst 9 m.
6. Vilka håltagningar för installationer finns i bjälklag och väggar? De är inte kända och ingår inte.

## 7. Leverans

| Fil | Innehåll |
|---|---|
| `mangdlista.xlsx` | Sammanställning per typ, per plan och elementlista |
| `elementlista.csv` | Alla element med id, plan, mått, area och volym |
| `anbudsmodell.ifc` | IFC4 för Tekla/Solibri: väggar med öppningar, bjälklagselement, balkar, pelare, balkonger, med Pset "Anbud" |
| `stomritningar.pdf` | Stomplaner plan 09–16, överföringsplan, bjälklagsplaner 10/11/12/16/tak och sektioner A–C |
| `bilder/` | PNG av samma ritningar och en 3D-vy |


## Armering (snåla anbudsnyckeltal)

Totalt **139.3 ton** armering på 3355 m³ betong (snitt 42 kg/m³). Minimiarmering där elementen är lågt belastade; tillägg bara vid öppningskanter, väggbalkar, överföringsbalkar och podiebjälklag. Spännarmering i HDF ingår i produkten.

| kategori    | typ                           |   antal |   betong_m3 |   armering_kg |   kg_per_m3 |   kg_per_m2 | regel                                                                                                                        |
|:------------|:------------------------------|--------:|------------:|--------------:|------------:|------------:|:-----------------------------------------------------------------------------------------------------------------------------|
| Balk        | RB 400x500                    |      46 |        47.5 |          5700 |         120 |       nan   |                                                                                                                              |
| Balk        | RB 500x700                    |       8 |        17   |          2040 |         120 |       nan   |                                                                                                                              |
| Balkong     | Balkongplatta 200             |       9 |        37.7 |          3206 |          85 |        17   | utkragande platta, exkl. infästningsdetalj                                                                                   |
| HDF         | HDF 220                       |      37 |        48.5 |           602 |          12 |         1.5 | spännarmering ingår i produkt; fogarmering/kantjärn på plats                                                                 |
| HDF         | HDF 220 passbit               |      41 |        35.4 |           439 |          12 |         1.5 | spännarmering ingår i produkt; fogarmering/kantjärn på plats                                                                 |
| Innervägg   | Gråvägg 200                   |     342 |       889.4 |         28463 |          32 |         6.4 | 200: centriskt nät Ø6 s150 (3,0 kg/m²) + kantarmering 2Ø10 + U-byglar (~1,8 kg/m kant); skarvjärn mot bjälklag/lyft 10 kg/st |
| Innervägg   | Gråvägg 200 (källare)         |      14 |        33.9 |          1139 |          34 |         6.7 | 200: centriskt nät Ø6 s150 (3,0 kg/m²) + kantarmering 2Ø10 + U-byglar (~1,8 kg/m kant); skarvjärn mot bjälklag/lyft 10 kg/st |
| Innervägg   | Gråvägg 250                   |       4 |         8.2 |           221 |          27 |         6.7 | 200: centriskt nät Ø6 s150 (3,0 kg/m²) + kantarmering 2Ø10 + U-byglar (~1,8 kg/m kant); skarvjärn mot bjälklag/lyft 10 kg/st |
| Pelare      | RP 400x400                    |      33 |        17.9 |          2321 |         130 |       nan   | 4–8 längsjärn + byglar                                                                                                       |
| Plattbärlag | Plattbärlag 50                |     299 |       154.4 |         18524 |         120 |         6   | underkantsarmering + gitterbalkar i fabrik (spann ~6 m)                                                                      |
| Plattbärlag | Plattbärlag 50 passbit        |     361 |       135.5 |         16260 |         120 |         6   | underkantsarmering + gitterbalkar i fabrik (spann ~6 m)                                                                      |
| Pågjutning  | Pågjutning 220 på plattbärlag |       8 |      1217.6 |         22139 |          18 |         4   | stödarmering över väggar + fördelning; bostad 270                                                                            |
| Pågjutning  | Pågjutning 50 på HDF          |       8 |        33.9 |          1358 |          40 |         2   | HDF-pågjutning 50, nät                                                                                                       |
| RD          | RD massiv 270                 |      36 |        58.5 |          4093 |          70 |        18.9 | massiv platta trapphus, korta spann                                                                                          |
| Yttervägg   | Halvsandwich                  |     167 |       367.9 |         19422 |          53 |         7.9 | bärande innerskiva + kantbalk över fönster                                                                                   |
| Yttervägg   | Helsandwich                   |      54 |       173.8 |          9880 |          57 |        12.5 | inner + ytterskiva, väggbalk över öppningar på entréplan                                                                     |
| Yttervägg   | Källarvägg betong 250         |      23 |        77.5 |          3489 |          45 |        11.3 | jordtryck, platsgjuten                                                                                                       |

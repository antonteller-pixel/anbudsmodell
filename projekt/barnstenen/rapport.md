# Anbudsmodell – Bärnstenen 1 & 2 (stomentreprenad), v1

Projekt: Täby Park, Bärnstenen 1 & 2. Beställare Reliwe, totalentreprenör Consto AB. Sista anbudsdag 2027-01-08.
Modellen är byggd 2026-12-11 ur kundens underlag. Det är ett mängd- och anbudsunderlag, ingen konstruktionshandling.

## 1. Underlag och bedömning

| Handling | Status | Användning |
|---|---|---|
| A-modell `A-40-V-00.ifc` (Revit, Kaminsky arkitektur, 2026-09-25, 297 MB) | finns | All geometri: väggar med typnamn och öppningar, bjälklag, balkonger, pelare, arkitektens inritade balkar, trappor, nivåer |
| Structors stomsystem B1 (plan 09–18) och B2 (plan 09–22), 2026-09-29 | finns | Bärning: Bluebeam-markeringar lästa maskinellt och inpassade mot IFC:n (medelavvikelse ca 5 cm) |
| Förfrågningsbrev Consto 2026-11-30 | finns | Tilltänkt stomsystem, avgränsningar, optioner |
| K-handlingar ("se även K-handlingar") | **saknas** | Laster, armering, skarvprinciper och HDF-spann blir antaganden |
| Rambeskrivning, AF, tidplan i detalj, mängdförteckning | **saknas** | |
| Fasad-/sektionsritningar som PDF | saknas | Behövs inte: IFC:n har öppningar och höjder |

Underlaget räcker för en anbudsmodell. Det är bättre än för Täby, eftersom väggarna är typade i IFC:n och konstruktören redan har ritat bärningen.

**Tilltänkt stomsystem enligt brevet:** platsgjuten bottenplatta (ingår ej i modellen), prefab källarytterväggar, invändigt prefab betongväggar 200, ytterväggar halvsandwich med kompletterande ytskikt, plattbärlag i lägenhetsbjälklag, HDF i garage och gårdsbjälklag.

## 2. Så är modellen byggd

1. **Väggar** ur IFC-typerna: `IVB 200` → V200, `IVB 300` → V300 (garage/källare), `IVB 300 +150 (ovan mark)` → källarvägg 300, `Yttervägg … (helsandwich)` → helsandwich, `Yttervägg Puts/Klinker` → halvsandwich, `YV 310 FLÄKTRUM` → halvsandwich (fläktrum). Utfackningsväggar och lättväggar ingår inte.
   - Kolinjära segment slås ihop och delas i element på högst 9,0 m. Skarvar läggs helst vid anslutande vägg och aldrig närmare än 0,3 m från en öppning.
   - Öppningarna kommer ur IFC:n, så nettoarean är verklig och inte en schablon.
2. **Bärning ur Structor:** varje vägg får sin klass ur markeringen som täcker den (SW, V200 med eller utan öppningar, gul = ej bärande). Där Structor ritat en bärande V200 på en vägg som är lättvägg i A-modellen blir den betong (**152 element**).
3. **Balkar och pelare:** arkitektens balkar (500x800, 700x950, 700x1200, 500x1200, garagebalkar 600x400, kantbalkar och balkar ovan entré) läses ur IFC:n. Structors flänsbalkar och balkar i plattbärlag läggs till där IFC:n saknar dem, och likaså Structors pelare (**58 pelare** saknades i A-modellen).
4. **Bjälklag:** varje bärande bjälklag i IFC:n blir ett fält, minus de bärande väggar och balkar som står under det. Plattorna läggs som raka rektanglar:
   - plattbärlag 2,4 m för spann upp till 7,8 m, HDF 1,2 m för längre spann;
   - passbit minst 1,2 m, resten igjutning;
   - RD vid trapphus och hiss;
   - ingen platta spänner över en vägg.
   - Typ per område tas ur Structors ytor: HDf 38 (gård), HDf 27 (kontor/lokaler B2), PB 350 (tjockare under pelarlaster) och sänkt PB (terrasser).
5. **Balkonger** (310 st) och **trapplopp** (141 st) räknas direkt ur IFC:n.

## 3. Mängder (sammanställning)

| Kategori | Typ | B1 st | B2 st | Totalt st | Mängd | Betong m³ |
|---|---|--:|--:|--:|---|--:|
| Yttervägg | Halvsandwich | 183 | 452 | 635 | 6 447 m² netto (10 022 brutto), 3 744 m | 967 |
| Yttervägg | Halvsandwich (fläktrum) | 14 | 35 | 49 | 674 m² netto (701 brutto), 257 m | 101 |
| Yttervägg | Halvsandwich (fläktrum) låg (sockel/bröstning) | 13 | 9 | 22 | 52 m² netto (53 brutto), 101 m | 16 |
| Yttervägg | Halvsandwich låg (sockel/bröstning) | 25 | 38 | 63 | 173 m² netto (206 brutto), 428 m | 57 |
| Yttervägg | Helsandwich | 162 | 261 | 423 | 2 457 m² netto (5 049 brutto), 1 913 m | 614 |
| Yttervägg | Helsandwich låg (sockel/bröstning) | 35 | 61 | 96 | 118 m² netto (173 brutto), 371 m | 49 |
| Yttervägg | Källarvägg 300 | 11 | 23 | 34 | 394 m² netto (450 brutto), 168 m | 118 |
| Innervägg | V200 | 1096 | 1339 | 2435 | 25 642 m² netto (27 495 brutto), 10 389 m | 5 129 |
| Innervägg | V300 | 35 | 44 | 79 | 1 342 m² netto (1 347 brutto), 455 m | 403 |
| Balk | Balk 500x1200 (inkl bjlk 250) | 0 | 4 | 4 | 55 m | 13 |
| Balk | Balk 500x800 (inkl bjlk 250) | 21 | 0 | 21 | 123 m | 34 |
| Balk | Balk 700x1200 (inkl bjlk 250) | 2 | 0 | 2 | 37 m | 24 |
| Balk | Balk 700x950 (inkl bjlk 250) | 5 | 0 | 5 | 57 m | 28 |
| Balk | Balk garage 600x400 | 9 | 5 | 14 | 423 m | 101 |
| Balk | Balk i plattbärlag (armerad  platsgjuten) | 29 | 26 | 55 | 569 m | 61 |
| Balk | Balk ovan entré 400x600 | 5 | 4 | 9 | 40 m | 6 |
| Balk | Balk ovan entré 500x1000 | 4 | 0 | 4 | 19 m | 4 |
| Balk | Balk takterrass 300x330–700 | 3 | 2 | 5 | 111 m | 14 |
| Balk | Flänsbalk (HSQ/RB) 500x400 | 2 | 25 | 27 | 286 m | 57 |
| Balk | Kantbalk fasad 450x400 | 10 | 16 | 26 | 277 m | 50 |
| Pelare | Pelare 127 | 0 | 6 | 6 | 11 m | 0 |
| Pelare | Pelare 350mm | 34 | 39 | 73 | 167 m | 16 |
| Pelare | Pelare 500mm | 1 | 21 | 22 | 60 m | 11 |
| Pelare | Pelare i utfackningsvägg (stål/betong 200) | 23 | 8 | 31 | 82 m | 0 |
| Pelare | RP 200x350 | 0 | 12 | 12 | 30 m | 2 |
| Pelare | RP 350x350 | 5 | 22 | 27 | 76 m | 9 |
| Pelare | RP 350x600 | 28 | 91 | 119 | 316 m | 66 |
| Pelare | Stålpelare VKR100x100x6.3 | 26 | 26 | 52 | 118 m | 0 |
| Plattbärlag | Plattbärlag 2 4 (tot 250) | 155 | 143 | 298 | 2 622 m² (varav 167 passbitar) | 131 |
| Plattbärlag | Plattbärlag 2 4 (tot 270) | 1440 | 1411 | 2851 | 23 457 m² (varav 1654 passbitar) | 1 173 |
| Plattbärlag | Plattbärlag 2 4 (tot 350) | 55 | 62 | 117 | 1 291 m² (varav 71 passbitar) | 65 |
| HDF | HDF 270 | 90 | 484 | 574 | 5 187 m² (varav 194 passbitar) | 770 |
| HDF | HDF 320 | 27 | 133 | 160 | 1 408 m² (varav 64 passbitar) | 248 |
| HDF | HDF 380 | 249 | 193 | 442 | 3 355 m² (varav 69 passbitar) | 701 |
| RD | RD massiv 200 | 5 | 9 | 14 | 131 m² | 26 |
| RD | RD massiv 250 | 0 | 3 | 3 | 28 m² | 7 |
| RD | RD massiv 270 | 10 | 47 | 57 | 514 m² | 139 |
| Bjälklag | Platsgjuten igjutning 250 | 16 | 16 | 32 | 84 m² | 21 |
| Bjälklag | Platsgjuten igjutning 270 | 139 | 150 | 289 | 834 m² | 225 |
| Bjälklag | Platsgjuten igjutning 300 | 0 | 2 | 2 | 1 m² | 0 |
| Bjälklag | Platsgjuten igjutning 320 | 0 | 11 | 11 | 24 m² | 8 |
| Bjälklag | Platsgjuten igjutning 350 | 2 | 5 | 7 | 15 m² | 5 |
| Bjälklag | Platsgjuten igjutning 380 | 9 | 3 | 12 | 18 m² | 7 |
| Bjälklag | Platsgjutet 500 | 1 | 0 | 1 | 15 m² | 8 |
| Pågjutning | Pågjutning 200 på plattbärlag | 8 | 7 | 15 | 2 510 m² | 502 |
| Pågjutning | Pågjutning 220 på plattbärlag | 40 | 51 | 91 | 22 440 m² | 4 937 |
| Pågjutning | Pågjutning 300 på plattbärlag | 3 | 3 | 6 | 1 248 m² | 375 |
| Pågjutning | Pågjutning 50 på HDF | 24 | 37 | 61 | 9 711 m² | 486 |
| Balkong | Balkongplatta 200 | 193 | 117 | 310 | 1 736 m² | 347 |
| Trappa | Trapplopp prefab | 53 | 88 | 141 | – | 0 |

Total betongvolym ca **18 130 m³** (HDF räknat med 55 % massiv andel). Armering med snåla nyckeltal: ca **765 ton** (42 kg/m³)  se fliken Armering i mängdlistan.

Bjälklagsyta totalt 38 983 m² (B1 16 833  B2 22 150). Som jämförelse anger brevet 42 807 m² BTA  där bottenplattan ingår i BTA men inte i stomentreprenaden.

Innerväggar efter Structors klassning: 2154 bärande, 354 ej markerade (räknas som bärande stöd), 6 ej bärande.

## 4. Osäkerheter och frågor till Consto/Structor

1. **Tegelfasader:** A-modellen kallar dem "Yttervägg Tegel (helsandwich) 450", men brevet säger halvsandwich med kompletterande ytskikt. Modellen följer A-modellen (helsandwich, ca 5 000 m² brutto). Om tegel ska muras på en halvsandwich flyttas mängden till halvsandwich.
2. **HDF 27 i B2:s kontor och lokaler (plan 10–16):** en del fält får spann på 12,6–13,5 m mellan balkarna, vilket är för långt för HDF 27. De är flaggade med "kontrollera" i elementlistan. Troligen spänner Structor åt andra hållet, mellan flänsbalkarna, eller så finns fler balkar i K-handlingarna.
3. **Ej markerade V200:** 354 innerväggselement i IVB 200 saknar markering i stomsystemet. Det gäller främst schakt- och hissväggar. De räknas som betong och som stöd.
4. **Utfackningsväggar** (arkitektens anmärkning "ändra till puts vägg") ingår inte. Pelarna i dem (31 st) ingår, liksom tornets fasader som Structor markerat som SW.
5. **Stålpelare** VKR100 (52 st) och små runda pelare (Ø127) finns med i listan men ingår troligen inte i prefableveransen.
6. **Bottenplatta, hisstoppar med isolering, tak 480 (lätt tak) och "Bjälklag 500"** (15 m², platsgjutet) ligger utanför eller i gränsen för prefabentreprenaden.
7. **Kranar, stämp och utsättning** ska prissättas separat eller som optioner enligt brevet och påverkar inte mängderna.

## 5. Kända begränsningar i modellen

- **Passbitar:** andelen plattbärlag som är passbitar är hög (ca 58 %), eftersom varje fält mellan bärande väggar får en egen passbit. En verklig utläggning samordnar plattbredder över flera fält och kan använda 1,2 m-halvplattor. Antalet plattbärlag är därför troligen 15–25 % för högt, medan ytan stämmer.
- **Väggelement:** skarvarna är regelstyrda (max 9 m, skarv vid anslutande vägg), inte en verklig elementindelning med lyftvikter. Kranbegränsningen är okänd.
- **Låga fasadpartier** (sockel, bröstning, parapet under 0,8 m höjd) är egna rader. Låga innerväggsbitar (ca 840 m, uppstick och socklar) är bortlämnade.
- **Pelarlaster och överföringar** är inte dimensionerade. Balkar och pelare är de som arkitekten och Structor har ritat.
- **Trappor** räknas per Revit-trappa (lopp + vilplan som en post).

## 6. Förslag till förbättringar (att diskutera)

- **Fler HDF i bostäderna:** där Structors korridorväggar är bärande med fält på 7–8,4 m har modellen lagt HDF på flera ställen (spann över 7,8 m). Det är värt att se om korridoren kan ta plattbärlag med en mellanvägg, eller om man ska välja HDF rakt igenom för färre element.
- **Kontrollera HDF-spannen i B2:s kontor (plan 13–16)** mot Structors flänsbalkar innan priset sätts.

## 7. Filer

- `mangdlista.xlsx`: sammanställning, antal och nettoarea per plan, elementlista, antaganden, armering
- `elementlista.csv`: ett element per rad med id, plan, hus, mått, area, volym och anmärkning (bärande/Structor)
- `anbudsmodell.ifc` (IFC4, SWEREF 99 18 00 / RH2000 som A-modellen): kan läsas in i Tekla ovanpå A-modellen
- `stomritningar.pdf` och `bilder/`: stomplan och bjälklagsplan per hus och plan
- `underlag/`: Structors stomsystemsblad och förfrågningsbrevet

Koden finns på grenen `claude/project-thread-n7jrnt`: `anbud/model_ifc.py`, `anbud/stomsystem.py`, `anbud/ritningar_ifc.py` och `projekt/barnstenen/config.json`. Kör med `python3 scripts/kor_ifc.py projekt/barnstenen/config.json <ut>`.


## Armering (snåla anbudsnyckeltal)

Totalt **764.9 ton** armering på 18130 m³ betong (snitt 42 kg/m³). Minimiarmering där elementen är lågt belastade; tillägg bara vid öppningskanter, väggbalkar, överföringsbalkar och podiebjälklag. Spännarmering i HDF ingår i produkten.

| kategori    | typ                                            |   antal |   betong_m3 |   armering_kg |   kg_per_m3 |   kg_per_m2 | regel                                         |
|:------------|:-----------------------------------------------|--------:|------------:|--------------:|------------:|------------:|:----------------------------------------------|
| Balk        | Balk 500x1200 (inkl bjlk 250)                  |       4 |        12.8 |          1658 |         130 |       nan   |                                               |
| Balk        | Balk 500x800 (inkl bjlk 250)                   |      21 |        33.7 |          4385 |         130 |       nan   |                                               |
| Balk        | Balk 700x1200 (inkl bjlk 250)                  |       2 |        24.4 |          3174 |         130 |       nan   |                                               |
| Balk        | Balk 700x950 (inkl bjlk 250)                   |       5 |        28.1 |          3659 |         130 |       nan   |                                               |
| Balk        | Balk garage 599x400                            |       1 |         2.9 |           374 |         130 |       nan   |                                               |
| Balk        | Balk garage 600x400                            |      13 |        98.6 |         12813 |         130 |       nan   |                                               |
| Balk        | Balk i plattbärlag (armerad, platsgjuten)      |      55 |        61.4 |          9212 |         150 |       nan   | armerad zon i pågjutning                      |
| Balk        | Balk ovan entré 400x600                        |       9 |         6   |           776 |         130 |       nan   |                                               |
| Balk        | Balk ovan entré 500x1000                       |       4 |         3.5 |           461 |         130 |       nan   |                                               |
| Balk        | Balk takterrass 300x330                        |       2 |         4.8 |           625 |         130 |       nan   |                                               |
| Balk        | Balk takterrass 300x370                        |       1 |         2.4 |           314 |         130 |       nan   |                                               |
| Balk        | Balk takterrass 300x520                        |       1 |         4.2 |           544 |         130 |       nan   |                                               |
| Balk        | Balk takterrass 300x700                        |       1 |         3   |           388 |         130 |       nan   |                                               |
| Balk        | Flänsbalk (HSQ/RB) 500x400                     |      27 |        57.3 |          7449 |         130 |       nan   |                                               |
| Balk        | Kantbalk fasad 450x400                         |      25 |        49.2 |          6393 |         130 |       nan   |                                               |
| Balk        | Kantbalk fasad 451x400                         |       1 |         0.6 |            84 |         130 |       nan   |                                               |
| Balkong     | Balkongplatta 200                              |     310 |       347.2 |         29515 |          85 |        17   |                                               |
| Bjälklag    | Platsgjuten igjutning 250                      |      32 |        20.9 |          1254 |          60 |        15   | igjutning/platsgjutet                         |
| Bjälklag    | Platsgjuten igjutning 270                      |     289 |       225.2 |         13513 |          60 |        16.2 | igjutning/platsgjutet                         |
| Bjälklag    | Platsgjuten igjutning 300                      |       2 |         0.2 |            13 |          60 |        18   | igjutning/platsgjutet                         |
| Bjälklag    | Platsgjuten igjutning 320                      |      11 |         7.5 |           453 |          60 |        19.2 | igjutning/platsgjutet                         |
| Bjälklag    | Platsgjuten igjutning 350                      |       7 |         5.3 |           317 |          60 |        21   | igjutning/platsgjutet                         |
| Bjälklag    | Platsgjuten igjutning 380                      |      12 |         6.8 |           405 |          60 |        22.8 | igjutning/platsgjutet                         |
| Bjälklag    | Platsgjutet 500                                |       1 |         7.5 |           452 |          60 |        30   | igjutning/platsgjutet                         |
| HDF         | HDF 270                                        |     380 |       582.5 |          5884 |          10 |         1.5 | fogarmering/kantjärn                          |
| HDF         | HDF 270 passbit                                |     194 |       187.7 |          1896 |          10 |         1.5 | fogarmering/kantjärn                          |
| HDF         | HDF 320                                        |      96 |       184.2 |          1570 |           9 |         1.5 | fogarmering/kantjärn                          |
| HDF         | HDF 320 passbit                                |      64 |        63.7 |           543 |           9 |         1.5 | fogarmering/kantjärn                          |
| HDF         | HDF 380                                        |     373 |       630.5 |          4525 |           7 |         1.5 | fogarmering/kantjärn                          |
| HDF         | HDF 380 passbit                                |      69 |        70.6 |           507 |           7 |         1.5 | fogarmering/kantjärn                          |
| Innervägg   | V200                                           |    2435 |      5128.5 |        175668 |          34 |         6.8 | centriskt nät + kantarmering + skarvjärn/lyft |
| Innervägg   | V300                                           |      79 |       402.7 |         11728 |          29 |         8.7 | garage/källare                                |
| Pelare      | Pelare 127                                     |       6 |         0.1 |            19 |         130 |       nan   |                                               |
| Pelare      | Pelare 350mm                                   |      73 |        16   |          2086 |         130 |       nan   |                                               |
| Pelare      | Pelare 500mm                                   |      22 |        10.5 |          1368 |         130 |       nan   |                                               |
| Pelare      | Pelare i utfackningsvägg (stål/betong 200)     |      31 |         0   |             0 |         nan |       nan   |                                               |
| Pelare      | RP 200x350                                     |      12 |         2.1 |           270 |         130 |       nan   |                                               |
| Pelare      | RP 350x350                                     |      27 |         9.3 |          1205 |         130 |       nan   |                                               |
| Pelare      | RP 350x600                                     |     119 |        65.7 |          8543 |         130 |       nan   |                                               |
| Pelare      | Stålpelare VKR100x100x6.3                      |      52 |         0   |             0 |         nan |       nan   |                                               |
| Plattbärlag | Plattbärlag 50 (tot 250)                       |     131 |        71.4 |          8567 |         120 |         6   | underkant + gitterbalkar                      |
| Plattbärlag | Plattbärlag 50 (tot 250) passbit               |     167 |        59.7 |          7166 |         120 |         6   | underkant + gitterbalkar                      |
| Plattbärlag | Plattbärlag 50 (tot 270)                       |    1197 |       605.5 |         72660 |         120 |         6   | underkant + gitterbalkar                      |
| Plattbärlag | Plattbärlag 50 (tot 270) passbit               |    1654 |       567.4 |         68085 |         120 |         6   | underkant + gitterbalkar                      |
| Plattbärlag | Plattbärlag 50 (tot 350)                       |      46 |        31.6 |          3791 |         120 |         6   | underkant + gitterbalkar                      |
| Plattbärlag | Plattbärlag 50 (tot 350) passbit               |      71 |        32.9 |          3954 |         120 |         6   | underkant + gitterbalkar                      |
| Pågjutning  | Pågjutning 200 på plattbärlag                  |      15 |       502.1 |         11297 |          22 |         4.5 | stödarmering över väggar + fördelning         |
| Pågjutning  | Pågjutning 220 på plattbärlag                  |      91 |      4936.8 |        100980 |          20 |         4.5 | stödarmering över väggar + fördelning         |
| Pågjutning  | Pågjutning 300 på plattbärlag                  |       6 |       374.5 |          5618 |          15 |         4.5 | stödarmering över väggar + fördelning         |
| Pågjutning  | Pågjutning 50 på HDF                           |      61 |       485.5 |         19421 |          40 |         2   | nät                                           |
| RD          | RD massiv 200                                  |      14 |        26.3 |          1839 |          70 |        14   |                                               |
| RD          | RD massiv 250                                  |       3 |         6.9 |           485 |          70 |        17.5 |                                               |
| RD          | RD massiv 270                                  |      57 |       138.8 |          9714 |          70 |        18.9 |                                               |
| Yttervägg   | Halvsandwich                                   |     635 |       967   |         60606 |          63 |         9.2 | bärande innerskiva                            |
| Yttervägg   | Halvsandwich (fläktrum)                        |      49 |       101   |          4365 |          43 |         6.5 | bärande innerskiva                            |
| Yttervägg   | Halvsandwich (fläktrum) låg (sockel/bröstning) |      22 |        16.1 |           513 |          32 |         9.9 | bärande innerskiva                            |
| Yttervägg   | Halvsandwich låg (sockel/bröstning)            |      63 |        57.2 |          1984 |          35 |        10.1 | bärande innerskiva                            |
| Yttervägg   | Helsandwich                                    |     423 |       614.3 |         60178 |          98 |        19.2 | inner + ytterskiva                            |
| Yttervägg   | Helsandwich låg (sockel/bröstning)             |      96 |        49.2 |          4298 |          87 |        24.9 | inner + ytterskiva                            |
| Yttervägg   | Källarvägg 300                                 |      34 |       118.3 |          5324 |          45 |        13.2 | jordtryck                                     |

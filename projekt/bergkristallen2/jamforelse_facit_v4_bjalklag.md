# Bergkristallen 2: bjälklag v4 jämfört med facit

v4 (`config_v4.json`, `anbud/model_v4.py`) är byggd blint från samma A-ritningar. Bara bjälklagsindelningen och bärningen av podiebjälklaget är omgjorda; väggar, balkonger och fasader är som i v3. Reglerna är lärda av hur konstruktören har delat in plattbärlag och HDF i facit. Inga mängder är kopierade.

## Lärdomar ur facit (generella regler)
- **Plattorna ligger i fält mellan bärlinjer.** Varje rum mellan bärande väggar är ett fält. Plattorna läggs raka och parallella med kortast spann. Typiskt spann är 6,1 m (lägenhetsdjup), och längsta platta i facit är 8,0 m.
- **Korridorer** får plattor på 2,4 m som spänner tvärs över korridoren (spann 1,6 m), inte långa plattor längs den.
- **Bredder:** 73 % av plattorna är 2,4 m. Passbitarna ligger i fältets ena kant och är 1,2–2,1 m breda.
- **Podiebjälklaget** följer inom huskropparna samma indelning som bostadsplanen ovanför. Väggarna bärs av balk eller plattan.
- **Gården** har HDF 1,2 m med spann upp till 8,9 m. HDF:en är upplagd på husens fasadlinjer, förlängda över gården, och på podiets fasad och väggar. Där spannen är kortare används plattbärlag.
- **Hiss- och trapphål** lämnas öppna.

## Ändrat i v4
1. **Fält:** fälten bildas av bärande väggar (väggelementen plus A-27B-linjer och svarta fyllningar direkt ur ritningen). Dörrhål sluts. Väggstumpar och små pelare inne i ett fält bryter inte plattorna.
2. **Riktning:** byggnadens huvudriktningar (0°/90° och 27°/117°) tas ur konturen. Varje fält får riktningen från sina egna dominerande kanter, och av dessa väljs kortast spann.
3. **Utläggning:** raka band på 2,4 m (HDF 1,2 m). Sista bandet blir passbit. Är resten mindre än 0,6 m delas de två sista lika. Plattor längre än max spann delas.
4. **Full täckning:** podiets kontur stängs så att hela gården mellan husen täcks. Det var den stora ytan som saknades i v3.
5. **Gårdens bärning:** husens fasadlinjer förlängs över gården som balk. Fält som fortfarande har för långt spann får mellanbalk och pelare. FB längs podiets fasad är borttagna, eftersom helsandwich bär där.

## Resultat

| | v3 | v4 | Facit |
|---|---|---|---|
| Plattbärlag, antal | 563 | 677 | 632 |
| Plattbärlag, area | 6 168 m² | 6 571 m² | 6 933 m² |
| Plattbärlag per typplan | 79 | 105 | 98 |
| Plattbärlag, medianlängd / max | – / 17 m (fel) | 5,9 / 8,3 m | 6,1 / 8,0 m |
| Andel hela 2,4 m-plattor | 69 % | 55 % | 73 % |
| HDF, antal / area | 49 / 429 m² | 82 / 474 m² | 65 / 557 m² |
| HDF, max längd | cirka 20 m (fel) | 7,2 m | 8,9 m |
| Bjälklagsyta plan 11 (PB + HDF) | ≈1 200 m² (gården saknades) | 1 527 m² | 1 605 m² |
| Bjälklagsyta typplan | 1 006 m² | 1 007 m² | 1 067 m² (inklusive upplag på väggar) |
| Balkar under bjälklag 11 | 47 st / 242 m | 51 st / 289 m | 36 st / 201 m |

## Kvar att göra
- **För många passbitar (45 % mot 27 %):** fält som inte är rektangulära ger snedskurna plattor. Konstruktören lägger i stället hela plattor och kapar bara en passbit per fält.
- **Felaktigt sammanslagna fält:** i två lägenheter i västra raden i Hus 7 och i sydvästra hörnet i Hus 8 saknas en skiljevägg. Där slås två rum ihop och plattorna går åt fel håll.
- **HDF något kortare än i facit:** fler mellanbalkar läggs än konstruktören behöver (7,2 m mot 8,9 m). Därför blir det 51 balkar mot 36.
- **Gården mot söder:** podiets kontur tar med en liten kil utanför södra fasaden (trappa eller ramp på marken). Den ska bort.

## Uppdatering: raka plattor (v4.1)
Anton påpekade att facit inte har snedskurna plattor. Två regler är ändrade:
- **Varje platta är en rak rektangel.** Plattans ändar sätts till medianen av fältets kordor över plattans bredd, och plattan ligger upp cirka 0,1 m på stödet. Ojämnheter i väggliven jämnas därmed ut. Sneda kanter, till exempel diagonala fasader och schakt, gjuts på plats.
- **Högst en passbit per fält.** Är resten mindre än 0,6 m delas de två sista plattorna lika.

| | v4 (snedskurna) | v4.1 (raka) | Facit |
|---|---|---|---|
| Plattbärlag, antal | 677 | 638 | 632 |
| Plattbärlag, area | 6 571 m² | 6 921 m² | 6 933 m² |
| Per typplan | 105 | 99 | 98 |
| Area per typplan | 1 007 m² | 1 056 m² | 1 067 m² |
| Passbitar (bredd ≠ 2,4 m) | 25 % plus 132 snedskurna | 21 % | 27 % |
| HDF, antal / area | 82 / 474 m² | 80 / 494 m² | 65 / 557 m² |

## Uppdatering v4.2: Antons önskemål (förbättringar mot facit)
- **Gården är HDF i sin helhet**, inte plattbärlag. Plattbärlag ligger bara inom huskropparna.
- **RD i trapphusen.** En rutnätsorienterad zon på 4,5 × 4,5 m kring trappmarkeringar (A-45C) och hisstext läggs med massiva prefabplattor, högst 3,6 m breda, i stället för små plattbärlag. Det ger 35 RD (270/400) totalt.
- **Längre väggelement och färre skarvar.** Maxlängden är 9 m. Skarvar läggs i första hand vid anslutande innervägg. Annars hamnar skarven mitt i ett väggliv, aldrig i eller inom 0,3 m från ett fönster eller en dörr.

| | v3 | v4.2 | Facit |
|---|---|---|---|
| Halvsandwich, antal / median | 221 / 5,75 m | 184 / 6,9 m | 203 / 5,44 m |
| Helsandwich plan 10 | 33 | 32 | 48 |
| Gråväggar, antal / median | 304 / 5,5 m | 299 / 5,65 m | 307 / 5,75 m |
| Plattbärlag | 563 | 617 | 632 |
| HDF | 49 / 429 m² | 92 / 545 m² | 65 / 557 m² |
| RD | – | 35 | 6 |

Gråväggarna blir inte många färre. De flesta är redan raka väggpartier mellan väggmöten, så det är geometrin och inte maxlängden som styr antalet. Några helsandwich på plan 10 blir över 9 m eftersom små hörnstycken i podiets fasad slås ihop med elementet. Dessa ska kontrolleras.

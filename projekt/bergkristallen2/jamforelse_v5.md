# Bergkristallen 2: v5, ytterväggsskarvar och håldäcksindelning

## 1. Ytterväggar: skarv aldrig i ett fönster
**Orsak i v4:** elementen delades per rak kant i fasadkonturen. Små knäckar, till exempel indragna partier och hörn, blev automatiskt skarvar även när ett fönster satt precis där. Ett hörnfönster delades då mitt itu.

**Ny regel (v5, `fasad_kedjor`):**
- Fasaden behandlas som en sammanhängande kedja. Kedjan bryts bara i ett verkligt hörn (> 20°) där ingen öppning ligger inom 0,3 m från hörnet. Sitter ett fönster i hörnet blir elementet ett hörnelement.
- Skarvarna läggs så att elementen blir så få och långa som möjligt (max 9 m). Skarven läggs i första hand vid en anslutande innervägg. Ett väggliv mellan fönster väljs bara om det ger minst 1,5 m längre element. Skarven hamnar aldrig i eller inom 0,3 m från en öppning.
- **Kontroll:** 0 av 147 skarvar ligger vid en öppning. Ingen kedja slutar i en öppning.

| | v4.2 | v5 | Facit |
|---|---|---|---|
| Halvsandwich, antal / median | 184 / 6,9 m | 172 / 7,5 m | 203 / 5,4 m |
| Helsandwich plan 10 | 32 | 31 | 48 |
| Skarvar i eller vid öppning | 8 element | 0 | – |

## 2. Håldäck: som facit
**Facits princip (studerad):**
- HDF ligger i rader med hela 1,2 m-plattor sida vid sida. Längden är lika inom raden (8,51 / 8,86 / 8,2 / 7,4 / 5,68 m).
- Mot ett diagonalt upplag kapas ändarna snett, vilket är normalt för HD.
- Varje rad har en längsgående passbit (0,53 m) i kanten.
- Raderna går obrutna över korta väggar på plan 10.
- Södra gården spänner N–S från podiets fasad (bärs av helsandwich som väggbalk) till en balklinje, i två rader. Norra gården spänner vinkelrätt mot Hus 8:s fasad.

**Nya regler (v5, `hdf_rader`):**
- Podiets kontur stängs med raka hörn längs pelarna i fasadliv (arkaden). Smala utstick som ramper tas bort.
- Upplag på gården är podiets fasad, husens fasader, förlängda fasadlinjer och mellanbalkar. Korta väggpartier på plan 10 under gården görs icke bärande med mjuk list.
- HDF:en spänner vinkelrätt mot fältets längsta fasadkant. Är spannet över 8,9 m delas fältet i rader med en mellanbalk.
- I varje rad läggs hela 1,2 m-plattor. Ändarna följer upplaget och får sneda kapningar. Det blir högst en passbit per rad.

| | v4.2 | v5 | Facit |
|---|---|---|---|
| HDF, antal / area | 92 / 545 m² | 80 / 520 m² | 65 / 557 m² |
| HDF, medianlängd | – | 6,4 m | 8,2 m |
| Mellanbalkar på gården | 3 / 56 m | 2 / 34 m | – |

**Kvar att göra:**
- Gårdskanten i sydväst får en liten kil.
- Mellan Hus 8:s östspets och Hus 7 ligger ett tredje HDF-fält. Facit har i stället en enda rad som slutar snett mot diagonalen.

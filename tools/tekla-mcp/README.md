# TeklaAnbud: Claude styr Tekla via Tekla Open API

En liten brygga som låter Claude bygga anbudsmodellen direkt som riktiga Tekla-element
(betongpaneler med öppningar, balkar, pelare, plattbärlag, HDF, pågjutning, balkonger)
i stället för att gå via IFC-import. Samma exe fungerar som MCP-server (Claude pratar med den)
och som vanligt kommandoradsverktyg.

```
moln (Claude, Python)                         Antons Windows-dator
──────────────────────                        ─────────────────────────────────────────
anbud/ bygger modellen  ──► anbudsmodell.ifc
python3 -m anbud.tekla_json  ──► modell.json ──► TeklaAnbud.exe ──Tekla Open API──► Tekla Structures
                                               ▲                                     (körs med licens,
                                               └── Claude Desktop / Claude Code        modell öppen)
                                                   (MCP över stdio)
```

## Varför en egen brygga

| Väg | Skapar riktiga Tekla-element | Styrs av Claude | Kostnad | Kommentar |
|---|---|---|---|---|
| IFC som referensmodell | nej | nej | ingår | bara att titta på |
| IFC object converter | ja, men gissar typ/profil | nej | ingår | testas i en annan tråd |
| **Egen MCP-brygga (detta)** | **ja, med våra namn, klasser, material, UDA:er** | **ja** | ingår (Open API är gratis) | kräver körande Tekla på Windows |
| tempalg1n/tekla-mcp-server | ja (120 generella verktyg) | ja | gratis, MIT | bra för granskning och ritningar, saknar import av vår modell |
| teknovizier/tekla_mcp_server | delvis | ja | gratis, GPL-3 | Python, mer urval/egenskaper än modellbygge |
| Speckle (Tekla-connector) | nej | indirekt | gratis | nya connectorn kan bara **skicka från** Tekla, inte ta emot |
| Bonsai (Blender) / FreeCAD BIM | nej (egen IFC-miljö) | ja via Python | gratis | bra för att granska/justera IFC, inte för att få in i Tekla |

Tekla Open API kostar inget extra men körs bara mot en Tekla Structures som är igång med licens
på samma Windows-dator. Därför kan det inte köras i molnet; bryggan ligger hos dig och Claude
anropar den.

## Installera (en gång)

1. Ladda ned zip:en för din Tekla-version (`TeklaAnbud-tekla2025.zip` eller `-tekla2026.zip`)
   och packa upp till t.ex. `C:\TeklaAnbud\`. Versionen måste matcha Tekla (2025 ↔ 2025).
   Annan version: `dotnet build -c Release -p:TeklaVersion=2024.0.4` i `src/`.
2. Starta Tekla Structures och öppna en **testmodell** (inte en skarp modell första gången).
3. Kontrollera kontakten i en terminal: `C:\TeklaAnbud\TeklaAnbud.exe status`

### Koppla till Claude

Claude Desktop (`%APPDATA%\Claude\claude_desktop_config.json`) eller Claude Code (`.mcp.json` i en mapp):

```json
{
  "mcpServers": {
    "tekla": { "command": "C:\\TeklaAnbud\\TeklaAnbud.exe" }
  }
}
```

Claude Code från terminal: `claude mcp add tekla -- C:\TeklaAnbud\TeklaAnbud.exe`

## Verktyg

| Verktyg | Gör |
|---|---|
| `tekla_status` | visar om Tekla körs och vilken modell som är öppen |
| `tekla_build_from_json` | bygger anbudsmodellen ur JSON; torrkörning tills `apply=true`; filter per byggnad, plan, kategori, `limit` |
| `tekla_create_wall/slab/beam/column` | enstaka element (mm, Teklas koordinater) |
| `tekla_quantities` | mängdlista ur Tekla: antal, m³, ton per namn/klass/plan |
| `tekla_list_runs`, `tekla_delete_run` | varje import märks med UDA `ANBUD_RUN` och kan tas bort i ett svep |

Varje element får också UDA:erna `ANBUD_ID`, `ANBUD_PLAN`, `ANBUD_BYGGNAD` och `ANBUD_GUID`
(GUID i vår IFC), så att man kan spåra tillbaka till elementlistan.

Kommandorad (samma sak utan Claude):

```
TeklaAnbud.exe import barnstenen_B1_plan10.json --limit 20                # torrkörning
TeklaAnbud.exe import barnstenen_B1_plan10.json --apply --limit 20 --run test1
TeklaAnbud.exe quantities --group name --run test1
TeklaAnbud.exe delete-run test1 --apply
```

## Skapa JSON ur en anbudsmodell

```
python3 -m anbud.tekla_json <anbudsmodell.ifc> <ut.json> [--byggnad "Bärnstenen 1"] [--plan "B1 Plan 10"] [--material C30/37]
```

Läser IFC:n som `anbud/export.py` skriver (Anbud-pset + extruderade profiler) och skriver
mittlinje/kontur, tjocklek, höjd och öppningar i mm relativt `origin_m` (avrundat minsta x/y i
SWEREF). Klass och prefix per kategori står i `TEKLA_DEFAULTS` i `anbud/tekla_json.py`.

## Självkalibrering

Teklas lägesinställningar (Plane/Depth/Rotation och om profilen skrivs `h*b` eller `b*h`)
beter sig olika för paneler, balkar och plattor. Bryggan provar därför lägen på första elementet
av varje sort tills elementets solid hamnar exakt där JSON:en säger (underkant, överkant,
mittlinje, ±3 mm) och använder sedan det läget för resten. Utfallet skrivs i svaret
("Kalibrerade lägen: …"). Misslyckas det märks elementet med UDA `ANBUD_VARNING`.

## Status och kända begränsningar

- Byggd och kompilerad mot Tekla 2025/2026-NuGet, MCP-handskakning och torrkörning testade.
  **Ännu inte körd mot ett riktigt Tekla.** Första testet: `--limit 20` på ett plan.
- Materialnamnet (`C30/37`) måste finnas i Teklas materialkatalog i din miljö.
- Plattbärlag och HDF skapas som massiva betongplattor med rätt kontur och tjocklek, inte som
  Teklas HD-profiler. Klass + namn skiljer dem åt i mängdlistan.
- Pelare roteras inte (rektangulära pelare i sned vinkel får fel riktning).
- Inga armeringsobjekt, ingen elementindelning av väggar utöver vår modells, inga gjutfogar.
- Stora modeller (Bärnstenen ≈ 13 000 element) tar troligen 10–30 minuter via API:t.

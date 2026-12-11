using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.IO;
using System.Linq;
using System.Text.Json;
using ModelContextProtocol.Server;

namespace TeklaAnbud
{
    /// <summary>MCP-verktyg som Claude ser. Alla koordinater i mm i Teklas modellkoordinater.</summary>
    [McpServerToolType]
    public static class TeklaTools
    {
        static readonly Lazy<TeklaBridge> _bridge = new Lazy<TeklaBridge>(() => new TeklaBridge());
        static TeklaBridge B => _bridge.Value;

        public static AnbudDoc Load(string path) =>
            JsonSerializer.Deserialize<AnbudDoc>(File.ReadAllText(path));

        [McpServerTool(Name = "tekla_status"), Description("Visar om Tekla Structures körs och vilken modell som är öppen.")]
        public static string Status() => B.Status();

        [McpServerTool(Name = "tekla_build_from_json"), Description(
            "Bygger anbudsmodellen i den öppna Tekla-modellen från en JSON-fil i formatet anbud-tekla/1 " +
            "(skapas med python3 -m anbud.tekla_json). Väggar blir betongpaneler med öppningar, balkar och pelare " +
            "blir betongbalkar/pelare, plattbärlag/HDF/pågjutning/balkonger blir betongplattor. " +
            "Utan apply=true görs bara en torrkörning som räknar element. Fråga användaren innan apply=true.")]
        public static string BuildFromJson(
            [Description("Sökväg till JSON-filen på den här datorn")] string path,
            [Description("true = skapa elementen i Tekla, false = torrkörning")] bool apply = false,
            [Description("Bara denna byggnad, t.ex. 'Bärnstenen 1'")] string building = null,
            [Description("Bara detta plan, t.ex. 'B1 Plan 10'")] string plan = null,
            [Description("Kommaseparerade kategorier: wall_inner, wall_outer, beam, column, plank, hdf, slab, balcony")] string categories = null,
            [Description("Max antal element (0 = alla), bra för första testet")] int limit = 0,
            [Description("Körnings-id som sätts som UDA ANBUD_RUN, så att körningen kan tas bort igen")] string runId = null)
        {
            var doc = Load(path);
            var f = new TeklaBridge.Filter
            {
                Building = building, Plan = plan, Limit = limit,
                Categories = string.IsNullOrWhiteSpace(categories) ? null :
                    new HashSet<string>(categories.Split(',').Select(s => s.Trim()))
            };
            return B.Build(doc, f, apply, runId ?? DateTime.Now.ToString("yyyyMMdd-HHmm"));
        }

        [McpServerTool(Name = "tekla_create_wall"), Description("Skapar en betongvägg (panel) från mittlinje i underkant. mm.")]
        public static string CreateWall(double x1, double y1, double x2, double y2, double z,
            double thickness, double height, string name = "VÄGG", string material = null, string cls = "1")
        {
            var p = B.Create(new AnbudElement { Kind = "panel", Start = new[] { x1, y1, z }, End = new[] { x2, y2, z },
                Thickness = thickness, Height = height, Name = name, Material = material, Class = cls }, "manuell");
            return $"Skapade vägg id {p.Identifier.ID}";
        }

        [McpServerTool(Name = "tekla_create_slab"), Description("Skapar en betongplatta från en kontur i underkant. points = [[x,y],[x,y],...] i mm.")]
        public static string CreateSlab(double[][] points, double z, double thickness,
            string name = "PLATTA", string material = null, string cls = "5")
        {
            var p = B.Create(new AnbudElement { Kind = "slab", Contour = points.Select(q => new[] { q[0], q[1], z }).ToList(),
                Thickness = thickness, Name = name, Material = material, Class = cls }, "manuell");
            return $"Skapade platta id {p.Identifier.ID}";
        }

        [McpServerTool(Name = "tekla_create_beam"), Description("Skapar en betongbalk mellan två punkter i balkens underkant. mm.")]
        public static string CreateBeam(double x1, double y1, double x2, double y2, double z,
            double width, double height, string name = "BALK", string material = null, string cls = "3")
        {
            var p = B.Create(new AnbudElement { Kind = "beam", Start = new[] { x1, y1, z }, End = new[] { x2, y2, z },
                Thickness = width, Height = height, Name = name, Material = material, Class = cls }, "manuell");
            return $"Skapade balk id {p.Identifier.ID}";
        }

        [McpServerTool(Name = "tekla_create_column"), Description("Skapar en betongpelare med mittpunkt i underkant. mm.")]
        public static string CreateColumn(double x, double y, double z, double height, double width, double depth = 0,
            string name = "PELARE", string material = null, string cls = "4")
        {
            var p = B.Create(new AnbudElement { Kind = "column", Base = new[] { x, y, z }, Height = height,
                Width = width, Depth = depth, Name = name, Material = material, Class = cls }, "manuell");
            return $"Skapade pelare id {p.Identifier.ID}";
        }

        [McpServerTool(Name = "tekla_quantities"), Description("Mängdlista ur Tekla-modellen: antal, volym (m³) och vikt (ton) per namn, klass, plan eller kategori. Kan begränsas till en körning.")]
        public static string Quantities(string groupBy = "name", string runId = null) => B.Quantities(groupBy, runId);

        [McpServerTool(Name = "tekla_list_runs"), Description("Listar anbudskörningar (UDA ANBUD_RUN) som finns i modellen.")]
        public static string ListRuns() => string.Join("\n", B.Runs());

        [McpServerTool(Name = "tekla_delete_run"), Description("Tar bort alla element från en anbudskörning. Utan apply=true visas bara antalet. Fråga användaren innan apply=true.")]
        public static string DeleteRun(string runId, bool apply = false) => B.DeleteRun(runId, apply);
    }
}

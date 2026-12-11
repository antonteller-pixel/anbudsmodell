using System;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace TeklaAnbud
{
    /// <summary>
    /// Två lägen:
    ///   TeklaAnbud.exe                       -> MCP-server över stdio (för Claude Desktop / Claude Code)
    ///   TeklaAnbud.exe status
    ///   TeklaAnbud.exe import fil.json [--apply] [--building X] [--plan Y] [--categories a,b] [--limit N] [--run ID]
    ///   TeklaAnbud.exe quantities [--group name|class|plan|category] [--run ID]
    /// </summary>
    public static class Program
    {
        public static async Task<int> Main(string[] args)
        {
            if (args.Length > 0) return Cli(args);
            var builder = Host.CreateApplicationBuilder(args);
            // stdout är MCP-kanalen, så all loggning måste gå till stderr
            builder.Logging.ClearProviders();
            builder.Logging.AddConsole(o => o.LogToStandardErrorThreshold = LogLevel.Trace);
            builder.Services.AddMcpServer().WithStdioServerTransport().WithToolsFromAssembly();
            await builder.Build().RunAsync();
            return 0;
        }

        static string Opt(string[] a, string name) { var i = Array.IndexOf(a, name); return i >= 0 && i + 1 < a.Length ? a[i + 1] : null; }

        static int Cli(string[] a)
        {
            try
            {
                switch (a[0])
                {
                    case "status": Console.WriteLine(TeklaTools.Status()); return 0;
                    case "import":
                        Console.WriteLine(TeklaTools.BuildFromJson(a[1], a.Contains("--apply"), Opt(a, "--building"), Opt(a, "--plan"),
                            Opt(a, "--categories"), int.TryParse(Opt(a, "--limit"), out var n) ? n : 0, Opt(a, "--run")));
                        return 0;
                    case "quantities": Console.WriteLine(TeklaTools.Quantities(Opt(a, "--group") ?? "name", Opt(a, "--run"))); return 0;
                    case "delete-run": Console.WriteLine(TeklaTools.DeleteRun(a[1], a.Contains("--apply"))); return 0;
                    default: Console.Error.WriteLine("Okänt kommando. Se README."); return 2;
                }
            }
            catch (Exception ex) { Console.Error.WriteLine(ex.Message); return 1; }
        }
    }
}

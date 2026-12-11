using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Text;
using Tekla.Structures.Geometry3d;
using Tekla.Structures.Model;
using TSM = Tekla.Structures.Model;

namespace TeklaAnbud
{
    /// <summary>
    /// Skapar Tekla-element via Tekla Open API. Tekla Structures måste köras med en modell öppen
    /// på samma dator (API:t pratar med den körande processen).
    ///
    /// Positionering (Plane/Depth/Rotation och profilens h*b-ordning) skiljer sig mellan
    /// paneler, balkar och plattor och mellan Tekla-miljöer. Därför kalibrerar bryggan sig själv:
    /// första elementet av varje sort provas i olika lägen tills solidens bounding box hamnar
    /// där JSON:en säger (underkant, överkant, mittlinje). Det vinnande läget används för resten.
    /// </summary>
    public class TeklaBridge
    {
        public const string UdaId = "ANBUD_ID";
        public const string UdaRun = "ANBUD_RUN";
        public const string UdaPlan = "ANBUD_PLAN";
        public const string UdaBuilding = "ANBUD_BYGGNAD";
        public const string UdaGuid = "ANBUD_GUID";
        const double Tol = 3.0; // mm

        readonly Model _model;
        readonly Dictionary<string, Variant> _calibrated = new Dictionary<string, Variant>();
        public string DefaultMaterial = "C30/37";

        public TeklaBridge()
        {
            _model = new Model();
        }

        public bool Connected => _model.GetConnectionStatus();

        public string Status()
        {
            if (!Connected)
                return "Ingen kontakt med Tekla Structures. Starta Tekla och öppna en modell (samma Tekla-version som bryggan är byggd för).";
            var info = _model.GetInfo();
            return $"Ansluten till Tekla. Modell: {info.ModelName} ({info.ModelPath}).";
        }

        void Require()
        {
            if (!Connected) throw new InvalidOperationException(Status());
        }

        // ---------------------------------------------------------------- import av hela anbudsmodellen

        public class Filter
        {
            public string Building, Plan;
            public HashSet<string> Categories;
            public int Limit;

            public bool Match(AnbudElement e) =>
                (string.IsNullOrEmpty(Building) || e.Building == Building) &&
                (string.IsNullOrEmpty(Plan) || e.Plan == Plan) &&
                (Categories == null || Categories.Count == 0 || Categories.Contains(e.Category));
        }

        public string Build(AnbudDoc doc, Filter filter, bool apply, string runId)
        {
            var sel = doc.Elements.Where(filter.Match).ToList();
            if (filter.Limit > 0) sel = sel.Take(filter.Limit).ToList();
            var sb = new StringBuilder();
            sb.AppendLine($"Källa: {doc.Source}, origo (m): {string.Join(", ", doc.OriginM ?? new double[0])}");
            sb.AppendLine($"Urval: {sel.Count} av {doc.Elements.Count} element.");
            foreach (var g in sel.GroupBy(e => e.Category).OrderBy(g => g.Key))
                sb.AppendLine($"  {g.Key}: {g.Count()} st");
            if (!apply)
            {
                sb.AppendLine("Torrkörning: inget skapat. Kör igen med apply=true för att bygga i Tekla.");
                return sb.ToString();
            }
            Require();
            var sw = Stopwatch.StartNew();
            int ok = 0, openings = 0;
            var errors = new List<string>();
            foreach (var e in sel)
            {
                try
                {
                    var part = Create(e, runId);
                    ok++;
                    if (e.Kind == "panel" && e.Openings != null)
                        foreach (var o in e.Openings) { CutOpening(part, e, o); openings++; }
                }
                catch (Exception ex)
                {
                    if (errors.Count < 25) errors.Add($"{e.Id}: {ex.Message}");
                }
                if (ok % 500 == 0) _model.CommitChanges();
            }
            _model.CommitChanges($"Anbudsmodell {runId}");
            sb.AppendLine($"Skapade {ok} element och {openings} öppningar på {sw.Elapsed.TotalSeconds:F0} s. Körnings-id (UDA {UdaRun}): {runId}");
            sb.AppendLine("Kalibrerade lägen: " + string.Join("; ", _calibrated.Select(kv => $"{kv.Key}={kv.Value}")));
            if (errors.Count > 0) sb.AppendLine("Fel (max 25):\n  " + string.Join("\n  ", errors));
            return sb.ToString();
        }

        // ---------------------------------------------------------------- enskilda element

        public Part Create(AnbudElement e, string runId)
        {
            Require();
            Part part;
            switch (e.Kind)
            {
                case "panel": part = Calibrated("panel", e, PanelCandidates(), (v, x) => MakeLinear(Beam.BeamTypeEnum.PANEL, v, x), CheckLinear); break;
                case "beam": part = Calibrated("beam", e, BeamCandidates(), (v, x) => MakeLinear(Beam.BeamTypeEnum.BEAM, v, x), CheckLinear); break;
                case "column": part = Calibrated("column", e, ColumnCandidates(), MakeColumn, CheckColumn); break;
                case "slab": part = Calibrated("slab", e, SlabCandidates(), MakeSlab, CheckSlab); break;
                default: throw new ArgumentException($"okänd kind '{e.Kind}'");
            }
            Tag(part, e, runId);
            return part;
        }

        void Tag(Part p, AnbudElement e, string runId)
        {
            if (!string.IsNullOrEmpty(e.Id)) p.SetUserProperty(UdaId, e.Id);
            if (!string.IsNullOrEmpty(runId)) p.SetUserProperty(UdaRun, runId);
            if (!string.IsNullOrEmpty(e.Plan)) p.SetUserProperty(UdaPlan, e.Plan);
            if (!string.IsNullOrEmpty(e.Building)) p.SetUserProperty(UdaBuilding, e.Building);
            if (!string.IsNullOrEmpty(e.Guid)) p.SetUserProperty(UdaGuid, e.Guid);
        }

        void Common(Part p, AnbudElement e)
        {
            p.Name = Trunc(e.Name, 60);
            p.Class = string.IsNullOrEmpty(e.Class) ? "1" : e.Class;
            p.Material.MaterialString = string.IsNullOrEmpty(e.Material) ? DefaultMaterial : e.Material;
            if (!string.IsNullOrEmpty(e.Prefix))
            {
                p.PartNumber.Prefix = e.Prefix;
                p.AssemblyNumber.Prefix = e.Prefix;
            }
        }

        static string Trunc(string s, int n) => s == null ? "" : (s.Length <= n ? s : s.Substring(0, n));

        // ---------------------------------------------------------------- kalibrering

        public class Variant
        {
            public Position.PlaneEnum Plane;
            public Position.DepthEnum Depth;
            public Position.RotationEnum Rotation;
            public bool HeightFirst; // profil "h*t" (true) eller "t*h"
            public override string ToString() => $"{Plane}/{Depth}/{Rotation}/{(HeightFirst ? "h*t" : "t*h")}";
        }

        Part Calibrated(string key, AnbudElement e, IEnumerable<Variant> candidates,
                        Func<Variant, AnbudElement, Part> make, Func<Part, AnbudElement, bool> check)
        {
            if (_calibrated.TryGetValue(key, out var known))
                return make(known, e);
            Part first = null;
            Variant firstV = null;
            foreach (var v in candidates)
            {
                var p = make(v, e);
                if (check(p, e)) { _calibrated[key] = v; if (first != null) first.Delete(); return p; }
                if (first == null) { first = p; firstV = v; } else p.Delete();
            }
            // inget läge stämde: behåll första försöket och flagga
            _calibrated[key] = firstV;
            first?.SetUserProperty("ANBUD_VARNING", "kalibrering misslyckades");
            return first;
        }

        static IEnumerable<Variant> Grid(Position.RotationEnum[] rots, bool[] hf)
        {
            foreach (var h in hf)
                foreach (var r in rots)
                    foreach (Position.PlaneEnum pl in new[] { Position.PlaneEnum.MIDDLE, Position.PlaneEnum.LEFT, Position.PlaneEnum.RIGHT })
                        foreach (Position.DepthEnum d in new[] { Position.DepthEnum.FRONT, Position.DepthEnum.MIDDLE, Position.DepthEnum.BEHIND })
                            yield return new Variant { Plane = pl, Depth = d, Rotation = r, HeightFirst = h };
        }

        static IEnumerable<Variant> PanelCandidates() => Grid(new[] { Position.RotationEnum.FRONT, Position.RotationEnum.TOP }, new[] { true, false });
        static IEnumerable<Variant> BeamCandidates() => Grid(new[] { Position.RotationEnum.FRONT, Position.RotationEnum.TOP }, new[] { true, false });
        static IEnumerable<Variant> ColumnCandidates() => Grid(new[] { Position.RotationEnum.FRONT }, new[] { true });
        static IEnumerable<Variant> SlabCandidates() =>
            new[] { Position.DepthEnum.FRONT, Position.DepthEnum.BEHIND, Position.DepthEnum.MIDDLE }
                .Select(d => new Variant { Plane = Position.PlaneEnum.MIDDLE, Depth = d, Rotation = Position.RotationEnum.TOP, HeightFirst = true });

        static Point P(double[] a) => new Point(a[0], a[1], a[2]);

        static bool Near(double a, double b) => Math.Abs(a - b) <= Tol;

        static void Box(Part p, out Point min, out Point max)
        {
            var s = p.GetSolid();
            min = s.MinimumPoint; max = s.MaximumPoint;
        }

        // ---------------------------------------------------------------- panel / balk

        Part MakeLinear(Beam.BeamTypeEnum type, Variant v, AnbudElement e)
        {
            var b = new Beam(type) { StartPoint = P(e.Start), EndPoint = P(e.End) };
            Common(b, e);
            b.Profile.ProfileString = v.HeightFirst ? $"{e.Height:0.#}*{e.Thickness:0.#}" : $"{e.Thickness:0.#}*{e.Height:0.#}";
            b.Position.Plane = v.Plane; b.Position.Depth = v.Depth; b.Position.Rotation = v.Rotation;
            if (!b.Insert()) throw new Exception("Insert misslyckades (profil/material finns i katalogen?)");
            return b;
        }

        bool CheckLinear(Part p, AnbudElement e)
        {
            Box(p, out var min, out var max);
            double z = e.Start[2];
            double cx = (e.Start[0] + e.End[0]) / 2, cy = (e.Start[1] + e.End[1]) / 2;
            return Near(min.Z, z) && Near(max.Z, z + e.Height) &&
                   Near((min.X + max.X) / 2, cx) && Near((min.Y + max.Y) / 2, cy);
        }

        void CutOpening(Part wall, AnbudElement e, double[] o)
        {
            double off = o[0], w = o[1], sill = o[2], h = o[3];
            var s = P(e.Start); var t = P(e.End);
            var u = new Vector(t.X - s.X, t.Y - s.Y, 0); u.Normalize();
            var a = new Point(s.X + u.X * off, s.Y + u.Y * off, s.Z + sill);
            var b = new Point(s.X + u.X * (off + w), s.Y + u.Y * (off + w), s.Z + sill);
            var cutEl = new AnbudElement { Start = new[] { a.X, a.Y, a.Z }, End = new[] { b.X, b.Y, b.Z },
                Thickness = e.Thickness + 200, Height = h, Name = "OPENING", Class = BooleanPart.BooleanOperativeClassName };
            var v = _calibrated.TryGetValue("beam", out var bv) ? bv : new Variant
                { Plane = Position.PlaneEnum.MIDDLE, Depth = Position.DepthEnum.FRONT, Rotation = Position.RotationEnum.FRONT, HeightFirst = true };
            var cut = MakeLinear(Beam.BeamTypeEnum.BEAM, v, cutEl);
            cut.Class = BooleanPart.BooleanOperativeClassName; cut.Modify();
            var bp = new BooleanPart { Father = wall };
            bp.SetOperativePart(cut);
            if (!bp.Insert()) throw new Exception("kunde inte skära öppning");
            cut.Delete();
        }

        // ---------------------------------------------------------------- pelare

        Part MakeColumn(Variant v, AnbudElement e)
        {
            var c = new Beam(Beam.BeamTypeEnum.COLUMN)
            {
                StartPoint = P(e.Base),
                EndPoint = new Point(e.Base[0], e.Base[1], e.Base[2] + e.Height)
            };
            Common(c, e);
            double w = e.Width > 0 ? e.Width : 300, d = e.Depth > 0 ? e.Depth : w;
            c.Profile.ProfileString = $"{w:0.#}*{d:0.#}";
            c.Position.Plane = v.Plane; c.Position.Depth = v.Depth; c.Position.Rotation = v.Rotation;
            if (!c.Insert()) throw new Exception("Insert misslyckades");
            return c;
        }

        bool CheckColumn(Part p, AnbudElement e)
        {
            Box(p, out var min, out var max);
            return Near(min.Z, e.Base[2]) && Near((min.X + max.X) / 2, e.Base[0]) && Near((min.Y + max.Y) / 2, e.Base[1]);
        }

        // ---------------------------------------------------------------- platta (plattbärlag, HDF, pågjutning, balkong)

        Part MakeSlab(Variant v, AnbudElement e)
        {
            var cp = new ContourPlate();
            // Type (SLAB/PLATE) är skrivskyddad: Tekla gör plattan till betongplatta när materialet är betong.
            foreach (var pt in e.Contour) cp.AddContourPoint(new ContourPoint(P(pt), null));
            Common(cp, e);
            cp.Profile.ProfileString = $"{e.Thickness:0.#}";
            cp.Position.Depth = v.Depth;
            if (!cp.Insert()) throw new Exception("Insert misslyckades");
            return cp;
        }

        bool CheckSlab(Part p, AnbudElement e)
        {
            Box(p, out var min, out var max);
            double z = e.Contour[0][2];
            return Near(min.Z, z) && Near(max.Z, z + e.Thickness);
        }

        // ---------------------------------------------------------------- mängder och städning

        IEnumerable<Part> AllParts()
        {
            var en = _model.GetModelObjectSelector().GetAllObjectsWithType(new[] { typeof(Beam), typeof(ContourPlate) });
            while (en.MoveNext())
                if (en.Current is Part p) yield return p;
        }

        static string Uda(ModelObject o, string name)
        {
            string v = "";
            o.GetUserProperty(name, ref v);
            return v ?? "";
        }

        /// <summary>Antal och volym per grupp. groupBy: name | class | plan | category(=klass+namn).</summary>
        public string Quantities(string groupBy, string runId)
        {
            Require();
            var rows = new Dictionary<string, (int n, double vol, double w)>();
            foreach (var p in AllParts())
            {
                if (!string.IsNullOrEmpty(runId) && Uda(p, UdaRun) != runId) continue;
                string key = groupBy == "class" ? p.Class : groupBy == "plan" ? Uda(p, UdaPlan) :
                             groupBy == "category" ? $"{p.Class} {p.Name}" : p.Name;
                double vol = 0, w = 0;
                p.GetReportProperty("VOLUME", ref vol);
                p.GetReportProperty("WEIGHT", ref w);
                rows.TryGetValue(key ?? "", out var r);
                rows[key ?? ""] = (r.n + 1, r.vol + vol / 1e9, r.w + w);
            }
            var sb = new StringBuilder($"grupp;antal;volym_m3;vikt_ton\n");
            foreach (var kv in rows.OrderBy(k => k.Key))
                sb.AppendLine($"{kv.Key};{kv.Value.n};{kv.Value.vol:F2};{kv.Value.w / 1000:F1}");
            sb.AppendLine($"SUMMA;{rows.Values.Sum(r => r.n)};{rows.Values.Sum(r => r.vol):F2};{rows.Values.Sum(r => r.w) / 1000:F1}");
            return sb.ToString();
        }

        public string DeleteRun(string runId, bool apply)
        {
            Require();
            if (string.IsNullOrEmpty(runId)) throw new ArgumentException("runId krävs");
            var hits = AllParts().Where(p => Uda(p, UdaRun) == runId).ToList();
            if (!apply) return $"{hits.Count} element har {UdaRun}={runId}. Kör med apply=true för att ta bort dem.";
            int n = hits.Count(p => p.Delete());
            _model.CommitChanges($"Ta bort anbudskörning {runId}");
            return $"Tog bort {n} element ({UdaRun}={runId}).";
        }

        public List<string> Runs()
        {
            Require();
            return AllParts().Select(p => Uda(p, UdaRun)).Where(s => s != "").GroupBy(s => s)
                .Select(g => $"{g.Key}: {g.Count()} element").ToList();
        }
    }
}

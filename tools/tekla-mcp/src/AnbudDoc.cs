using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace TeklaAnbud
{
    /// <summary>Formatet "anbud-tekla/1" som anbud/tekla_json.py skriver. Alla mått i mm.</summary>
    public class AnbudDoc
    {
        [JsonPropertyName("format")] public string Format { get; set; }
        [JsonPropertyName("units")] public string Units { get; set; }
        [JsonPropertyName("origin_m")] public double[] OriginM { get; set; }
        [JsonPropertyName("source")] public string Source { get; set; }
        [JsonPropertyName("elements")] public List<AnbudElement> Elements { get; set; } = new List<AnbudElement>();
    }

    public class AnbudElement
    {
        [JsonPropertyName("id")] public string Id { get; set; }
        /// <summary>panel | beam | column | slab</summary>
        [JsonPropertyName("kind")] public string Kind { get; set; }
        [JsonPropertyName("category")] public string Category { get; set; }
        [JsonPropertyName("name")] public string Name { get; set; }
        [JsonPropertyName("class")] public string Class { get; set; }
        [JsonPropertyName("prefix")] public string Prefix { get; set; }
        [JsonPropertyName("material")] public string Material { get; set; }
        [JsonPropertyName("plan")] public string Plan { get; set; }
        [JsonPropertyName("building")] public string Building { get; set; }
        [JsonPropertyName("guid")] public string Guid { get; set; }

        // panel/beam: mittlinje i underkant (panel) resp. underkant (balk)
        [JsonPropertyName("start")] public double[] Start { get; set; }
        [JsonPropertyName("end")] public double[] End { get; set; }
        // column: mittpunkt i underkant
        [JsonPropertyName("base")] public double[] Base { get; set; }
        [JsonPropertyName("width")] public double Width { get; set; }
        [JsonPropertyName("depth")] public double Depth { get; set; }
        // slab: kontur i underkant
        [JsonPropertyName("contour")] public List<double[]> Contour { get; set; }

        [JsonPropertyName("thickness")] public double Thickness { get; set; }
        [JsonPropertyName("height")] public double Height { get; set; }
        /// <summary>[avstånd från start, bredd, bröstning, höjd]</summary>
        [JsonPropertyName("openings")] public List<double[]> Openings { get; set; }
    }
}

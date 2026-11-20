using Godot;
using System;
using System.IO;

[Tool]
public partial class ExportCustomizationFactory : Node
{
    public const string Sentinel = "ExportCustomizationFactory:v1";

    public ExportCustomizationFactory()
    {
        string path = System.Environment.GetEnvironmentVariable("GODOT_KOTLIN_PIPELINE_LOG");
        if (!string.IsNullOrEmpty(path))
            File.AppendAllText(path, "customize:factory:constructed:v1\n");
    }

    public string ManagedSentinel() => Sentinel;

    public EditorExportPlugin CreateExporter()
    {
        var exporter = new ExportCustomizationReference();
        exporter.SetMeta("managed_factory", Sentinel);
        return exporter;
    }

    public string ManagedExporterName(EditorExportPlugin exporter)
    {
        return exporter is ExportCustomizationReference managed
            ? managed._GetName()
            : "unexpected-managed-type";
    }
}

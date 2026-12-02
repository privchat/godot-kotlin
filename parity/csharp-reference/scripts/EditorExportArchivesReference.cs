using Godot;
using System;
using System.Collections.Generic;

[Tool]
public partial class EditorExportArchivesReference : Node
{
    private record SharedEntry(string Path, string[] Tags, string Target);
    private record Archive(SharedEntry[] Shared, (long Start, long Size)? Range);
    private Archive _latest;
    private Archive _retained;

    public long save_round(EditorExportPlatform platform, EditorExportPreset preset, string path, string mode)
    {
        _latest = null;
        var value = mode switch
        {
            "zip" or "empty" => platform.SaveZip(preset, true, path),
            "embedded" => platform.SavePack(preset, true, path, true),
            "pack_patch" => platform.SavePackPatch(preset, true, path),
            "zip_patch" => platform.SaveZipPatch(preset, true, path),
            _ => platform.SavePack(preset, true, path),
        };
        if (!value.TryGetValue("result", out Variant code) || code.VariantType != Variant.Type.Int ||
            code.AsInt64() < (long)Error.Ok || code.AsInt64() > (long)Error.PrinterOnFire)
            return (long)Error.InvalidData;
        if (code.AsInt64() != (long)Error.Ok)
            return value.Count == 1 ? code.AsInt64() : (long)Error.InvalidData;

        bool embedded = mode == "embedded";
        if (value.Count != (embedded ? 4 : 2) || !value.TryGetValue("so_files", out Variant rows) ||
            rows.VariantType != Variant.Type.Array)
            return (long)Error.InvalidData;
        List<SharedEntry> objects = new();
        foreach (Variant item in rows.AsGodotArray())
        {
            if (item.VariantType != Variant.Type.Dictionary)
                return (long)Error.InvalidData;
            var row = item.AsGodotDictionary();
            if (row.Count != 3 || !row.TryGetValue("path", out Variant lib) ||
                lib.VariantType != Variant.Type.String || lib.AsString().Length == 0 ||
                !row.TryGetValue("tags", out Variant tags) || tags.VariantType != Variant.Type.PackedStringArray ||
                !row.TryGetValue("target_folder", out Variant target) || target.VariantType != Variant.Type.String)
                return (long)Error.InvalidData;
            objects.Add(new(lib.AsString(), tags.AsStringArray(), target.AsString()));
        }
        (long, long)? range = null;
        if (embedded)
        {
            Variant start = value["embedded_start"];
            Variant size = value["embedded_size"];
            if (start.VariantType != Variant.Type.Int || size.VariantType != Variant.Type.Int ||
                start.AsInt64() < 0 || size.AsInt64() <= 0 || start.AsInt64() > long.MaxValue - size.AsInt64())
                return (long)Error.InvalidData;
            range = (start.AsInt64(), size.AsInt64());
        }
        _latest = new(objects.ToArray(), range);
        if (mode == "pack")
            _retained = _latest;
        return (long)Error.Ok;
    }

    public bool has_result() => _latest != null;
    public bool has_embedded() => _latest?.Range != null;
    public long embedded_start() => _latest?.Range?.Start ?? -1L;
    public long embedded_size() => _latest?.Range?.Size ?? -1L;
    public bool empty_objects() => _latest?.Shared.Length == 0;
    public bool objects_match() => Matches(_latest);
    public bool retained_match() => Matches(_retained);

    private static bool Matches(Archive archive) => archive?.Shared.Length == 2 &&
        archive.Shared[0].Path == "res://fixture/libalpha.dylib" &&
        archive.Shared[0].Tags.AsSpan().SequenceEqual(new[] { "arm64", "tooling" }) &&
        archive.Shared[0].Target == "bin/r149" && archive.Shared[1].Path == "res://fixture/libbeta.dylib" &&
        archive.Shared[1].Tags.Length == 0 && archive.Shared[1].Target.Length == 0;
}

using Godot;
using System;

[Tool]
public partial class EditorExportFilesReference : Node
{
    private static readonly byte[] Payload = [0, 127, 128, 255];
    private static readonly byte[] Extra = [255, 0, 128, 127];
    private byte[] _original;
    private bool _active;

    public bool run_round(EditorExportPlatform platform, EditorExportPreset preset, string mode)
    {
        int visits = 0;
        int sharedVisits = 0;
        bool payloadOkay = false;
        bool emptyOkay = false;
        bool extraOkay = false;
        bool projectOkay = false;
        bool sharedOkay = false;
        bool nestedOkay = false;
        var maxBytes = mode == "budget" ? 0 : mode == "parameter" ? -1 : 64 * 1024 * 1024;
        Error result = Stream(platform, preset, maxBytes,
            (info, bytes) =>
            {
                visits++;
                if (mode == "cancel")
                    return Error.Skip;
                if (mode == "unknown")
                    return (Error)int.MaxValue;
                if (mode == "success" && visits == 1)
                    nestedOkay = Stream(platform, preset, maxBytes, (_, _) => Error.Failed, null) == Error.Busy;
                switch (info["path"].AsString())
                {
                    case "res://fixture/payload.probe":
                        payloadOkay = bytes.AsSpan().SequenceEqual(Payload) &&
                            info["source_path"].AsString() == "res://fixture/payload.probe" &&
                            info["file_index"].AsInt32() >= 0 && info["file_count"].AsInt32() > 0;
                        if (mode == "success")
                            _original = bytes;
                        break;
                    case "res://fixture/empty.probe":
                        emptyOkay = bytes.Length == 0;
                        break;
                    case "res://fixture/sidecar.bin":
                        extraOkay = bytes.AsSpan().SequenceEqual(Extra);
                        break;
                    case "res://project.binary":
                        projectOkay = bytes.Length > 4 && info["source_path"].AsString() == "res://project.godot";
                        break;
                }
                return Error.Ok;
            },
            mode == "optional" ? null : (path, tags, target) =>
            {
                sharedVisits++;
                if (path == "res://fixture/libsample.dylib" && tags.AsSpan().SequenceEqual(new[] { "arm64", "macos" }) &&
                    target == "tooling/r148")
                    sharedOkay = true;
                return mode == "shared" ? Error.CantCreate : Error.Ok;
            });
        return mode switch
        {
            "cancel" => result == Error.Skip && visits == 1,
            "unknown" => result == Error.Failed && visits == 1,
            "budget" => result == Error.InvalidData && visits <= 1 && !projectOkay,
            "parameter" => result == Error.InvalidParameter && visits == 0 && sharedVisits == 0,
            "shared" => result == Error.CantCreate && sharedOkay && sharedVisits == 1 && !projectOkay,
            "optional" => result == Error.Ok && sharedVisits == 0 && payloadOkay && emptyOkay && extraOkay && projectOkay &&
                _original?.AsSpan().SequenceEqual(Payload) == true,
            _ => result == Error.Ok && sharedOkay && sharedVisits == 1 && payloadOkay && emptyOkay && extraOkay &&
                projectOkay && nestedOkay,
        };
    }

    private Error Stream(EditorExportPlatform platform, EditorExportPreset preset, int maxBytes,
        Func<Godot.Collections.Dictionary, byte[], Error> save, Func<string, string[], string, Error> shared)
    {
        if (maxBytes < 0)
            return Error.InvalidParameter;
        if (_active)
            return Error.Busy;
        _active = true;
        try
        {
            var saveCallback = Callable.From<Godot.Collections.Dictionary, byte[], int>((info, bytes) =>
                (int)(bytes.Length <= maxBytes ? Validate(save(info, bytes)) : Error.InvalidData));
            var sharedCallback = shared == null ? default : Callable.From<string, string[], string, int>(
                (path, tags, target) => (int)Validate(shared(path, tags, target)));
            return platform.ExportProjectFiles(preset, true, saveCallback, sharedCallback);
        }
        finally
        {
            _active = false;
        }
    }

    private static Error Validate(Error error) => error is >= Error.Ok and <= Error.PrinterOnFire ? error : Error.Failed;
}

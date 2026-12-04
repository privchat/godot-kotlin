using Godot;
using System.Collections.Generic;

public partial class ResourceLoadHandoffReference : ResourceFormatLoader
{
    private int _count;
    private readonly List<Resource> _pending = new();
    private readonly List<Variant> _pendingVariants = new();

    public override string[] _GetRecognizedExtensions() => ["kres"];
    public override bool _HandlesType(StringName type) => type == "Resource";
    public override string _GetResourceType(string path) => "Resource";

    public bool valid_error_control() => true;

    public override Variant _Load(string path, string originalPath, bool useSubThreads, int cacheMode)
    {
        if (path == "res://valid_error_probe.kres")
            return (int)Error.InvalidData;
        var resource = new Resource { ResourceName = $"kotlin-loaded-{++_count}" };
        _pending.Add(resource);
        CallDeferred(nameof(ReleaseAuthorResources));
        Variant result = resource;
        _pendingVariants.Add(result);
        return result;
    }

    private void ReleaseAuthorResources()
    {
        foreach (var result in _pendingVariants)
            result.Dispose();
        _pendingVariants.Clear();
        foreach (var resource in _pending)
            resource.Dispose();
        _pending.Clear();
    }
}

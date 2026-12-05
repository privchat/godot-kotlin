using Godot;
using Godot.Collections;
using System;

public partial class OwnedMetadataReference : Node
{
    private Resource _resource;
    private Callable _action;
    private Dictionary _typed;
    private Resource _typedResource;

    public bool retain_metadata(GodotObject source)
    {
        _resource = source.GetMeta("resource").AsGodotObject() as Resource;
        _action = source.GetMeta("action").AsCallable();
        bool fallback = source.GetMeta("unknown", 17L).AsInt64() == 17L;
        bool empty = source.GetMeta("empty").AsCallable().Target == null;
        var node = source.GetMeta("target").AsGodotObject();
        return _resource != null && _action.Target != null && fallback && empty && node is Node;
    }

    public bool invoke_metadata()
    {
        if (!IsInstanceValid(_resource) || _action.Target == null)
            return false;
        _action.Call("MetadataInvoked");
        return true;
    }

    public bool capture_typed(GodotObject source)
    {
        release_typed();
        using Variant value = source.GetMeta("typed");
        using var map = value.AsGodotDictionary();
        _typed = map.Duplicate(true);
        using var resourceKey = new StringName("resource");
        using var childrenKey = new StringName("children");
        using var bytesKey = new StringName("bytes");
        using var countKey = new StringName("count");
        using var fallbackKey = new StringName("fallback");
        using var fallbackMap = new Dictionary { [fallbackKey] = 19 };
        using Variant fallbackArg = fallbackMap;
        using Variant fallbackValue = source.GetMeta("missing", fallbackArg);
        using var fallback = fallbackValue.AsGodotDictionary();
        using Variant fallbackNumber = fallback[fallbackKey];
        using Variant mesh = _typed[resourceKey];
        using Variant childrenValue = _typed[childrenKey];
        using var children = childrenValue.AsGodotArray();
        if (children.Count != 1)
            return false;
        using Variant childValue = children[0];
        using var child = childValue.AsGodotDictionary();
        using Variant alias = child[resourceKey];
        using Variant bytes = child[bytesKey];
        using Variant count = _typed[countKey];
        _typedResource = mesh.AsGodotObject() as Resource;
        return _typedResource != null && alias.AsGodotObject() == _typedResource &&
            bytes.VariantType == Variant.Type.PackedByteArray && bytes.AsByteArray().AsSpan().SequenceEqual(new byte[] { 0, 128, 255 }) &&
            count.VariantType == Variant.Type.Int && count.AsInt64() == 9007199254740993L && fallbackNumber.AsInt64() == 19;
    }

    public bool replay_typed(GodotObject target)
    {
        if (_typed == null)
            return false;
        using Variant value = _typed;
        target.SetMeta("typed", value);
        return true;
    }

    public void clear_typed(GodotObject target) => target.SetMeta("typed", default);

    public void release_typed()
    {
        _typed?.Dispose();
        _typed = null;
        _typedResource?.Dispose();
        _typedResource = null;
    }

    public override void _ExitTree() => release_typed();

    public bool release_metadata()
    {
        if (_resource == null || _action.Target == null)
            return false;
        _resource.Dispose();
        _resource = null;
        _action = default;
        return true;
    }
}

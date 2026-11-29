using Godot;

public partial class CallableResultReference : Node
{
    private Resource _resource;
    private Callable _action;

    public bool read_results(Callable compute, Callable nil, Callable resourceFactory, Callable actionFactory)
    {
        var result = compute.Call(7L).AsGodotDictionary();
        var packed = result["packed"];
        var typed = result["typed"].AsGodotDictionary();
        _resource = resourceFactory.Call().AsGodotObject() as Resource;
        _action = actionFactory.Call().AsCallable();
        byte[] bytes = packed.AsByteArray();
        return result["computed"].AsInt64() == 21L && packed.VariantType == Variant.Type.PackedByteArray &&
            bytes.Length == 2 && bytes[0] == 0 && bytes[1] == 255 && typed[-7L].AsString() == "payload" &&
            nil.Call().VariantType == Variant.Type.Nil && _resource != null;
    }

    public long resource_id() => _resource == null ? 0L : (long)_resource.GetInstanceId();

    public bool invoke_returned() => _action.Call("ReturnedAction").AsInt64() == 37L;

    public bool release_results()
    {
        if (_resource == null)
            return false;
        _resource.Dispose();
        _resource = null;
        _action = default;
        return true;
    }
}

using Godot;

public partial class OwnedMetadataReference : Node
{
    private Resource _resource;
    private Callable _action;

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

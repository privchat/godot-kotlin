using Godot;
using Godot.Collections;
using System;
using System.Linq;

[Tool]
public partial class EditorObjectMenusReference : EditorContextMenuPlugin
{
    private string _listing = "";
    private string _received = "";
    private Vector2 _position;
    private bool _samePosition;
    private long _calls;

    public override void _GetMenuOptions(Dictionary<StringName, Variant> data)
    {
        if (ReadCanvas(data, out var items, out var position))
        {
            _position = position;
            _listing = "canvas:" + Names(items);
            if (items.Length == 0) return;
        }
        else
        {
            var row = ReadInspector(data, out var target, out var name);
            if (row == null) return;
            _listing = $"property:{name}:{(target as Node)?.Name.ToString()}";
        }
        ulong id = GetInstanceId();
        AddContextMenuItem("Apply object menu action", Callable.From<Dictionary<StringName, Variant>>(payload =>
        {
            if (IsInstanceIdValid(id) && InstanceFromId(id) is EditorObjectMenusReference owner)
                owner.Activate(payload);
        }));
    }

    private void Activate(Dictionary<StringName, Variant> data)
    {
        if (ReadCanvas(data, out var items, out var position))
        {
            if (items.Length == 0) return;
            _calls++;
            _samePosition = position == _position;
            _received = "canvas:" + Names(items);
            foreach (var item in items) item.SetMeta("object_menu_marks", _calls);
            return;
        }
        var row = ReadInspector(data, out var target, out var name);
        if (row == null) return;
        _calls++;
        _received = $"property:{name}:{(target as Node)?.Name.ToString()}";
        if (!row.ReadOnly) row.EmitChanged(name, 4.5);
    }

    private static bool ReadCanvas(Dictionary<StringName, Variant> data, out CanvasItem[] items, out Vector2 position)
    {
        position = default;
        items = System.Array.Empty<CanvasItem>();
        if (data.Count != 2 || !data.TryGetValue(new StringName("hovered_nodes"), out var nodes) ||
            nodes.VariantType != Variant.Type.Array || !data.TryGetValue(new StringName("mouse_position"), out var point) ||
            point.VariantType != Variant.Type.Vector2) return false;
        position = point.AsVector2();
        if (!float.IsFinite(position.X) || !float.IsFinite(position.Y)) return false;
        items = nodes.AsGodotArray<CanvasItem>().ToArray();
        if (items.Length == 0) return true;
        var root = EditorInterface.Singleton.GetEditedSceneRoot();
        return root != null && items.All(item => IsInstanceValid(item) && item.IsInsideTree() && !item.IsQueuedForDeletion() &&
            (item == root || root.IsAncestorOf(item)));
    }

    private static EditorProperty ReadInspector(Dictionary<StringName, Variant> data, out GodotObject target, out StringName name)
    {
        name = null;
        target = null;
        if (data.Count != 3 || !data.TryGetValue(new StringName("property"), out var property) ||
            property.AsGodotObject() is not EditorProperty row || !IsInstanceValid(row) || !row.IsInsideTree() || row.IsQueuedForDeletion() ||
            !data.TryGetValue(new StringName("object"), out var instance) || !IsInstanceValid(instance.AsGodotObject()) ||
            !data.TryGetValue(new StringName("property_name"), out var field) || field.VariantType != Variant.Type.StringName)
            return null;
        target = instance.AsGodotObject();
        name = field.AsStringName();
        if (row.GetEditedObject() != target || row.GetEditedProperty() != name) return null;
        Node parent = row.GetParent();
        while (parent != null && parent is not EditorInspector) parent = parent.GetParent();
        return parent is EditorInspector inspector && inspector.GetEditedObject() == target ? row : null;
    }

    private static string Names(CanvasItem[] items) => string.Join(',', items.Select(item => item.Name.ToString()));

    public string listed_context() => _listing;
    public string activated_context() => _received;
    public bool position_matches() => _samePosition;
    public long action_calls() => _calls;
}

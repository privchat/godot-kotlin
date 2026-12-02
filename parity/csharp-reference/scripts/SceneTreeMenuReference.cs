using Godot;
using Godot.Collections;
using System.Linq;

[Tool]
public partial class SceneTreeMenuReference : EditorContextMenuPlugin
{
    private ulong[] _saved;
    private ulong _savedRoot;
    private string _listed = "";
    private string _activated = "";
    private long _visits;

    public override void _GetMenuOptions(Dictionary<StringName, Variant> data)
    {
        if (!Read(data, out var ids, out var root)) return;
        var nodes = Resolve(ids, root);
        if (nodes == null) return;
        _saved = ids;
        _savedRoot = root;
        _listed = Names(nodes);
        if (nodes.Length == 0) return;
        ulong ownerId = GetInstanceId();
        AddContextMenuItem("Mark selected nodes", Callable.From<Dictionary<StringName, Variant>>(selection =>
        {
            if (IsInstanceIdValid(ownerId) && InstanceFromId(ownerId) is SceneTreeMenuReference owner)
                owner.Activate(selection);
        }));
    }

    private void Activate(Dictionary<StringName, Variant> data)
    {
        if (!Read(data, out var ids, out var root)) return;
        var nodes = Resolve(ids, root);
        if (nodes == null) return;
        _visits++;
        _activated = Names(nodes);
        foreach (var node in nodes) node.Name = node.Name.ToString() + "_Marked";
    }

    private static bool Read(Dictionary<StringName, Variant> data, out ulong[] ids, out ulong root)
    {
        root = EditorInterface.Singleton.GetEditedSceneRoot()?.GetInstanceId() ?? 0;
        ids = null;
        if (root == 0 || data.Count != 1 || !data.TryGetValue(new StringName("selected_nodes"), out var value) ||
            value.VariantType != Variant.Type.Array) return false;
        ids = value.AsGodotArray<Node>().Select(node => IsInstanceValid(node) ? node.GetInstanceId() : 0UL).ToArray();
        return true;
    }

    private static Node[] Resolve(ulong[] ids, ulong rootId)
    {
        var root = EditorInterface.Singleton.GetEditedSceneRoot();
        if (root == null || root.GetInstanceId() != rootId) return null;
        var nodes = new Node[ids.Length];
        for (var i = 0; i < ids.Length; i++)
        {
            if (!IsInstanceIdValid(ids[i]) || InstanceFromId(ids[i]) is not Node node || !node.IsInsideTree() ||
                node.IsQueuedForDeletion() || (node != root && !root.IsAncestorOf(node))) return null;
            nodes[i] = node;
        }
        return nodes;
    }

    private static string Names(Node[] nodes) => string.Join(',', nodes.Select(node => node.Name.ToString()).Order());

    public string listed_selection() => _listed;
    public string activated_selection() => _activated;
    public long activation_count() => _visits;
    public bool saved_context_stale() => _saved != null && Resolve(_saved, _savedRoot) == null;
}

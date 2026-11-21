using Godot;

public partial class GraphPortsReference : GraphEdit
{
    private Vector2 start;
    private Vector2 finish;
    private ulong sourceId;
    private ulong targetId;
    private bool input;
    private bool output;
    private bool accepted;
    private bool rejected;
    private bool allow;

    public void kotlin_set_port_anchors(Vector2 from, Vector2 to, long source, long target)
    {
        start = from;
        finish = to;
        sourceId = unchecked((ulong)source);
        targetId = unchecked((ulong)target);
    }

    public void kotlin_set_hover_allowed(bool enabled) => allow = enabled;

    public string kotlin_port_state() =>
        $"input={input.ToString().ToLowerInvariant()} output={output.ToString().ToLowerInvariant()} " +
        $"accepted={accepted.ToString().ToLowerInvariant()} rejected={rejected.ToString().ToLowerInvariant()}";

    private static bool NearPort(GodotObject node, int port, Vector2 position, ulong expected, Vector2 anchor) =>
        port == 0 && expected != 0 && node?.GetInstanceId() == expected &&
        Mathf.Abs(position.X - anchor.X) < 4 && Mathf.Abs(position.Y - anchor.Y) < 4;

    public override bool _IsInInputHotzone(GodotObject node, int port, Vector2 position)
    {
        bool hit = NearPort(node, port, position, targetId, finish);
        input |= hit;
        return hit;
    }

    public override bool _IsInOutputHotzone(GodotObject node, int port, Vector2 position)
    {
        bool hit = NearPort(node, port, position, sourceId, start);
        output |= hit;
        return hit;
    }

    public override bool _IsNodeHoverValid(StringName from, int fromPort, StringName to, int toPort)
    {
        if (from.ToString() != "Source" || to.ToString() != "Target" || fromPort != 0 || toPort != 0)
            return false;
        accepted |= allow;
        rejected |= !allow;
        return allow;
    }
}

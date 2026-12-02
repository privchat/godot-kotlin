using Godot;
using System.Collections.Generic;

public partial class GraphConnectionSnapshotsReference : Resource
{
    private readonly record struct Edge(string From, long FromPort, string To, long ToPort, bool KeepAlive);
    private readonly Edge _newEdge = new("输出", 0, "备选", 0, true);
    private List<Edge> _selected = new();

    private static Edge Decode(Godot.Collections.Dictionary value)
    {
        if (value.Count != 5 || value["from_node"].VariantType != Variant.Type.StringName ||
            value["to_node"].VariantType != Variant.Type.StringName ||
            value["from_port"].VariantType != Variant.Type.Int || value["to_port"].VariantType != Variant.Type.Int ||
            value["keep_alive"].VariantType != Variant.Type.Bool)
            throw new System.InvalidOperationException("Invalid native GraphEdit connection");
        return new Edge(value["from_node"].AsStringName().ToString(), value["from_port"].AsInt64(),
            value["to_node"].AsStringName().ToString(), value["to_port"].AsInt64(), value["keep_alive"].AsBool());
    }

    private static List<Edge> Read(Godot.Collections.Array<Godot.Collections.Dictionary> rows)
    {
        var edges = new List<Edge>(rows.Count);
        foreach (var value in rows)
            edges.Add(Decode(value));
        return edges;
    }

    private static GraphEdit Graph(long id) => InstanceFromId((ulong)id) as GraphEdit;

    private static string Format(Edge edge) =>
        $"{edge.From}:{edge.FromPort}→{edge.To}:{edge.ToPort}:{(edge.KeepAlive ? "true" : "false")}";

    private static Godot.Collections.Array<string> FormatRows(List<Edge> edges)
    {
        var result = new Godot.Collections.Array<string>();
        foreach (var edge in edges)
            result.Add(Format(edge));
        return result;
    }

    public Godot.Collections.Array<string> all_rows(long id) => FormatRows(Read(Graph(id).GetConnectionList()));

    public Godot.Collections.Array<string> incident_rows(long id, StringName name)
    {
        var graph = Graph(id);
        return Read(graph.GetConnectionList()).Exists(edge => edge.From == name.ToString() || edge.To == name.ToString())
            ? FormatRows(Read(graph.GetConnectionListFromNode(name)))
            : new();
    }

    public string nearest(long id, Vector2 point, double distance)
    {
        if (!point.IsFinite() || distance < 0 || !float.IsFinite((float)distance))
            return "rejected";
        var value = Graph(id).GetClosestConnectionAtPoint(point, (float)distance);
        return value.Count == 0 ? "" : Format(Decode(value));
    }

    public bool capture_rect(long id, Rect2 rect)
    {
        if (!rect.Position.IsFinite() || !rect.Size.IsFinite() || !rect.End.IsFinite() ||
            rect.Size.X < 0 || rect.Size.Y < 0)
            return false;
        _selected = rect.Size.X == 0 || rect.Size.Y == 0
            ? new() : Read(Graph(id).GetConnectionsIntersectingWithRect(rect));
        return true;
    }

    public Godot.Collections.Array<string> saved_rows() => FormatRows(_selected);

    public bool legacy_rows(long id) => Read(Graph(id).GetConnectionList()).Count == Graph(id).Connections.Count;

    public bool replace_case(long id, string scenario)
    {
        if (OS.GetThreadCallerId() != OS.GetMainThreadId())
            return false;
        var graph = Graph(id);
        if (graph == null)
            return false;
        List<Edge> edges;
        switch (scenario)
        {
            case "captured": edges = _selected; break;
            case "clear": edges = new(); break;
            case "switch": edges = new() { _newEdge }; break;
            case "wrong_type": edges = new() { _newEdge, _newEdge with { To = "异型" } }; break;
            case "missing": edges = new() { _newEdge, _newEdge with { To = "Missing" } }; break;
            case "plain_node": edges = new() { _newEdge, _newEdge with { To = "Plain" } }; break;
            case "nested": edges = new() { _newEdge, _newEdge with { To = "Plain/Nested" } }; break;
            case "disabled": edges = new() { _newEdge, _newEdge with { To = "Disabled" } }; break;
            case "invalid_port": edges = new() { _newEdge, _newEdge with { ToPort = 1 } }; break;
            case "negative_port": edges = new() { _newEdge, _newEdge with { FromPort = -1 } }; break;
            case "wrong_width": edges = new() { _newEdge, _newEdge with { FromPort = 1L << 32 } }; break;
            case "duplicate": edges = new() { _newEdge, _newEdge with { KeepAlive = false } }; break;
            case "budget": edges = new(System.Linq.Enumerable.Repeat(_newEdge, 4097)); break;
            default: return false;
        }
        if (edges.Count > 4096)
            return false;
        var result = new Godot.Collections.Array<Godot.Collections.Dictionary>();
        var keys = new HashSet<Edge>();
        foreach (var edge in edges)
        {
            if (edge.From.Contains('/') || edge.To.Contains('/') || !keys.Add(edge with { KeepAlive = false }))
                return false;
            var from = graph.GetNodeOrNull<GraphNode>(new NodePath(edge.From));
            var to = graph.GetNodeOrNull<GraphNode>(new NodePath(edge.To));
            if (from == null || to == null || edge.FromPort < 0 || edge.FromPort >= from.GetOutputPortCount() ||
                edge.ToPort < 0 || edge.ToPort >= to.GetInputPortCount())
                return false;
            var fromType = from.GetOutputPortType((int)edge.FromPort);
            var toType = to.GetInputPortType((int)edge.ToPort);
            if (fromType != toType && !graph.IsValidConnectionType(fromType, toType))
                return false;
            result.Add(new Godot.Collections.Dictionary
            {
                ["from_node"] = new StringName(edge.From), ["from_port"] = edge.FromPort,
                ["to_node"] = new StringName(edge.To), ["to_port"] = edge.ToPort, ["keep_alive"] = edge.KeepAlive,
            });
        }
        graph.Connections = result;
        return true;
    }
}

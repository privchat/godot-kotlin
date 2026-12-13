using Godot;

public partial class GraphDragTargetsReference : Node
{
    private readonly System.Collections.Generic.List<string> trace = new();

    public void watch_drag(GraphEdit graph)
    {
        graph.ConnectionDragStarted += (node, port, output) =>
            trace.Add($"start:{node}:{port}:{(output ? "true" : "false")}");
        graph.ConnectionRequest += (source, output, target, input) =>
            trace.Add($"connect:{source}:{output}→{target}:{input}");
        graph.ConnectionToEmpty += (node, port, position) => trace.Add($"empty:from:{node}:{port}");
        graph.ConnectionFromEmpty += (node, port, position) => trace.Add($"empty:to:{node}:{port}");
        graph.ConnectionDragEnded += () => trace.Add("end");
    }

    public string[] events() => trace.ToArray();

    public void reset_events() => trace.Clear();
}

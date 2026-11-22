using Godot;

public partial class AStar2DReference : AStar2D
{
    private const long StartId = 1L << 40;
    private bool estimated;
    private bool penalized;
    private bool rejected;

    public string kotlin_astar_state() =>
        $"estimated={Flag(estimated)} penalized={Flag(penalized)} rejected={Flag(rejected)}";

    public override float _EstimateCost(long fromId, long endId)
    {
        if (fromId == StartId && endId == StartId + 3)
            estimated = true;
        return 0f;
    }

    public override float _ComputeCost(long fromId, long toId)
    {
        if (fromId == StartId && toId == StartId + 1)
        {
            penalized = true;
            return 100f;
        }
        return 1f;
    }

    public override bool _FilterNeighbor(long fromId, long neighborId)
    {
        bool blocked = fromId == StartId && neighborId == StartId + 2;
        if (blocked)
            rejected = true;
        return blocked;
    }

    public void dispose_detached_routes(WeakRef graph, WeakRef grid)
    {
        using Variant graphRef = graph.GetRef();
        using Variant gridRef = grid.GetRef();
        graphRef.AsGodotObject()?.Dispose();
        gridRef.AsGodotObject()?.Dispose();
    }

    private static string Flag(bool value) => value ? "true" : "false";
}

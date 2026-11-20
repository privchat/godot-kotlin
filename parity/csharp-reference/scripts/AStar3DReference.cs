using System.Linq;
using Godot;

public partial class AStar3DReference : AStar3D
{
    private const long StartId = 9007199254740993L;
    private bool estimated;
    private bool penalized;
    private bool rejected;

    public string kotlin_astar_observations() =>
        $"estimated={Flag(estimated)} penalized={Flag(penalized)} rejected={Flag(rejected)}";

    public override float _EstimateCost(long fromId, long endId)
    {
        if (fromId == StartId && endId == StartId + 3)
            estimated = true;
        return fromId == endId ? 0.0f : fromId == StartId ? 2.0f : 1.0f;
    }

    public override float _ComputeCost(long fromId, long toId)
    {
        if (fromId == StartId && toId == StartId + 1)
        {
            penalized = true;
            return 100.0f;
        }
        return 1.0f;
    }

    public override bool _FilterNeighbor(long fromId, long neighborId)
    {
        bool blocked = fromId == StartId && neighborId == StartId + 2;
        if (blocked)
            rejected = true;
        return blocked;
    }

    public bool kotlin_astar_query_paths(
        long fromId, long toId, bool allowPartial, Godot.Collections.Array<long> ids,
        Godot.Collections.Array<Vector3> positions)
    {
        return GetIdPath(fromId, toId, allowPartial).SequenceEqual(ids)
            && GetPointPath(fromId, toId, allowPartial).SequenceEqual(positions);
    }

    private static string Flag(bool value) => value ? "true" : "false";
}

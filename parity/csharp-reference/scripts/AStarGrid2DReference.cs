using Godot;

public partial class AStarGrid2DReference : AStarGrid2D
{
    private static readonly Vector2I Start = new(-2, 0);
    private static readonly Vector2I PenalizedPoint = new(-1, 0);
    private bool estimated;
    private bool penalized;

    public string kotlin_astar_state() =>
        $"estimated={Flag(estimated)} penalized={Flag(penalized)}";

    public override float _EstimateCost(Vector2I fromId, Vector2I endId)
    {
        if (fromId == Start && endId == Vector2I.Zero)
            estimated = true;
        return 0f;
    }

    public override float _ComputeCost(Vector2I fromId, Vector2I toId)
    {
        if (fromId == Start && toId == PenalizedPoint)
            penalized = true;
        return toId == PenalizedPoint ? 100f : 1f;
    }

    private static string Flag(bool value) => value ? "true" : "false";
}

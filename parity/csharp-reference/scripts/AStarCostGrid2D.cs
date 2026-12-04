using Godot;
using System;

public partial class AStarCostGrid2D : AStarGrid2D
{
    private bool _estimate;
    private float _cost;
    private bool _alternate;
    private int _calls;
    private int _targets;

    public void configure(bool estimate, double value, bool alternate)
    {
        _estimate = estimate;
        _cost = (float)value;
        _alternate = alternate;
        _calls = 0;
        _targets = 0;
    }

    public int cost_calls() => _calls;
    public int target_calls() => _targets;

    private float Distance(Vector2I from, Vector2I to) =>
        Math.Abs(from.X - to.X) + Math.Abs(from.Y - to.Y);

    public override float _EstimateCost(Vector2I fromId, Vector2I endId)
    {
        _calls++;
        if (_estimate && fromId == new Vector2I(-1, 0))
        {
            _targets++;
            return _cost;
        }
        return Distance(fromId, endId);
    }

    public override float _ComputeCost(Vector2I fromId, Vector2I toId)
    {
        _calls++;
        Vector2I edge = _alternate ? new Vector2I(-2, -1) : new Vector2I(-1, 0);
        if (!_estimate && fromId == new Vector2I(-2, 0) && toId == edge)
        {
            _targets++;
            return _cost;
        }
        return Distance(fromId, toId);
    }
}

using Godot;
using System;

public partial class AStarCost2D : AStar2D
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

    private float Distance(long from, long to) =>
        GetPointPosition(from).DistanceTo(GetPointPosition(to));

    public override float _EstimateCost(long fromId, long endId)
    {
        _calls++;
        if (_estimate && fromId == 1099511627777L)
        {
            _targets++;
            return _cost;
        }
        return Distance(fromId, endId);
    }

    public override float _ComputeCost(long fromId, long toId)
    {
        _calls++;
        long edge = _alternate ? 1099511627778L : 1099511627777L;
        if (!_estimate && fromId == 1099511627776L && toId == edge)
        {
            _targets++;
            return _cost;
        }
        return Distance(fromId, toId);
    }
}

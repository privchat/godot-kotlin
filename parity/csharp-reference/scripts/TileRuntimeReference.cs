#nullable enable

using Godot;
using System.Collections.Generic;
using System.Linq;

public partial class TileRuntimeReference : TileMapLayer
{
    private static readonly Vector2I Accepted = new(0, 0);
    private static readonly Vector2I Rejected = new(1, 0);
    private readonly HashSet<Vector2I> _queried = new();
    private readonly HashSet<Vector2I> _updated = new();
    private readonly HashSet<Vector2I> _reported = new();
    private TileData? _lastTile;
    private bool _cleanupSeen;
    private bool _mutationSeen;
    private bool _accepts;

    public string kotlin_state() => "script=KotlinTileRuntime";

    public void kotlin_accept_tile(bool accept)
    {
        _accepts = accept;
        _queried.Clear();
        _updated.Clear();
        _reported.Clear();
        _lastTile = null;
        _mutationSeen = false;
        _cleanupSeen = false;
    }

    public string kotlin_tile_trace() => string.Join(",", new[] {
        _queried.SetEquals(new[] { Accepted, Rejected }),
        _updated.SetEquals(new[] { Accepted }),
        _reported.SetEquals(new[] { Accepted, Rejected }),
        _mutationSeen,
        _lastTile is not null && !GodotObject.IsInstanceValid(_lastTile),
        _cleanupSeen,
    }.Select(value => value ? "true" : "false"));

    public override bool _UseTileDataRuntimeUpdate(Vector2I coords)
    {
        _queried.Add(coords);
        return _accepts && coords == Accepted;
    }

    public override void _TileDataRuntimeUpdate(Vector2I coords, TileData tileData)
    {
        _updated.Add(coords);
        _lastTile = tileData;
        if (GodotObject.IsInstanceValid(tileData) && tileData.GetCollisionPolygonsCount(0) == 1)
        {
            tileData.SetCollisionPolygonsCount(0, 0);
            _mutationSeen = tileData.GetCollisionPolygonsCount(0) == 0;
        }
    }

    public override void _UpdateCells(Godot.Collections.Array<Vector2I> coords, bool forcedCleanup)
    {
        _reported.UnionWith(coords);
        if (forcedCleanup)
            _cleanupSeen = true;
    }
}

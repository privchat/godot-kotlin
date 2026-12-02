using Godot;
using System.Collections.Generic;

public partial class TileMapRegionSnapshotsReference : Resource
{
    private enum SourceKind { ATLAS, SCENES }
    private readonly record struct Cell(Vector2I Offset, int SourceId, SourceKind Kind, Vector2I Atlas, int Alternative);
    private sealed record Region(Vector2I Size, List<Cell> Cells);
    private Region _saved;

    private static bool MainThread() => OS.GetThreadCallerId() == OS.GetMainThreadId();

    private static bool Bounded(Vector2I position, Vector2I size) =>
        size.X >= 0 && size.Y >= 0 && (long)size.X * size.Y <= 4096 &&
        position.X is >= short.MinValue and <= short.MaxValue && position.Y is >= short.MinValue and <= short.MaxValue &&
        (long)position.X + size.X <= (long)short.MaxValue + 1 &&
        (long)position.Y + size.Y <= (long)short.MaxValue + 1;

    private static SourceKind? Kind(TileSetSource source) => source switch
    {
        TileSetAtlasSource => SourceKind.ATLAS,
        TileSetScenesCollectionSource => SourceKind.SCENES,
        _ => null,
    };

    private static TileSetSource Find(TileSet tiles, int sourceId) =>
        sourceId is >= 0 and <= short.MaxValue && tiles.HasSource(sourceId) ? tiles.GetSource(sourceId) : null;

    private static bool Contains(TileSetSource source, Vector2I atlas, int alternative) =>
        atlas.X is >= 0 and <= short.MaxValue && atlas.Y is >= 0 and <= short.MaxValue &&
        alternative is >= 0 and <= short.MaxValue && source.HasTile(atlas) && source.HasAlternativeTile(atlas, alternative);

    private static Region Read(long id, Rect2I area)
    {
        if (!MainThread() || !Bounded(area.Position, area.Size) ||
            InstanceFromId((ulong)id) is not TileMapLayer layer || layer.TileSet is not TileSet tiles)
            return null;
        var cells = new List<Cell>();
        for (var y = 0; y < area.Size.Y; y++)
        for (var x = 0; x < area.Size.X; x++)
        {
            var offset = new Vector2I(x, y);
            var position = area.Position + offset;
            var sourceId = layer.GetCellSourceId(position);
            if (sourceId == -1)
                continue;
            var source = Find(tiles, sourceId);
            var kind = Kind(source);
            var atlas = layer.GetCellAtlasCoords(position);
            var alternative = layer.GetCellAlternativeTile(position);
            if (kind == null || !Contains(source, atlas, alternative))
                return null;
            cells.Add(new Cell(offset, sourceId, kind.Value, atlas, alternative));
        }
        return new Region(area.Size, cells);
    }

    private static bool Paste(long id, Vector2I at, Region region)
    {
        if (!MainThread() || !Bounded(at, region.Size) || region.Cells.Count > (long)region.Size.X * region.Size.Y ||
            InstanceFromId((ulong)id) is not TileMapLayer layer || layer.TileSet is not TileSet tiles)
            return false;
        var placements = new Dictionary<Vector2I, Cell>();
        foreach (var cell in region.Cells)
        {
            if (cell.Offset.X < 0 || cell.Offset.X >= region.Size.X ||
                cell.Offset.Y < 0 || cell.Offset.Y >= region.Size.Y ||
                !placements.TryAdd(cell.Offset, cell))
                return false;
            var source = Find(tiles, cell.SourceId);
            if (Kind(source) != cell.Kind || !Contains(source, cell.Atlas, cell.Alternative))
                return false;
        }
        for (var y = 0; y < region.Size.Y; y++)
        for (var x = 0; x < region.Size.X; x++)
        {
            var offset = new Vector2I(x, y);
            if (placements.TryGetValue(offset, out var cell))
                layer.SetCell(at + offset, cell.SourceId, cell.Atlas, cell.Alternative);
            else
                layer.EraseCell(at + offset);
        }
        return true;
    }

    public bool capture(long id, Rect2I area)
    {
        var capture = Read(id, area);
        if (capture == null)
            return false;
        _saved = capture;
        return true;
    }

    public long query_size(long id, Rect2I area) => Read(id, area)?.Size.X ?? -1;

    public Godot.Collections.Array<string> rows()
    {
        var rows = new Godot.Collections.Array<string>();
        if (_saved == null)
            return rows;
        foreach (var cell in _saved.Cells)
            rows.Add($"{cell.Offset.X},{cell.Offset.Y}:{cell.SourceId}:{cell.Kind}:{cell.Atlas.X},{cell.Atlas.Y}:{cell.Alternative}");
        return rows;
    }

    public bool paste(long id, Vector2I position, string scenario)
    {
        if (_saved == null)
            return false;
        var cells = new List<Cell>(_saved.Cells);
        var size = _saved.Size;
        var tail = cells[^1];
        switch (scenario)
        {
            case "captured": break;
            case "empty": cells.Clear(); break;
            case "duplicate": cells.Add(tail); break;
            case "offset": cells[^1] = tail with { Offset = size }; break;
            case "wide_source": cells[^1] = tail with { SourceId = tail.SourceId + 65536 }; break;
            case "wide_atlas": cells[^1] = tail with { Atlas = new Vector2I(65536, 0) }; break;
            case "wide_alternative": cells[^1] = tail with { Alternative = tail.Alternative + 65536 }; break;
            case "missing_source": cells[^1] = tail with { SourceId = 19 }; break;
            case "missing_tile": cells[^1] = tail with { Alternative = 29 }; break;
            case "budget": size = new Vector2I(4097, 1); break;
            default: return false;
        }
        return Paste(id, position, new Region(size, cells));
    }
}

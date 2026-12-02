package godot.scripting

import godot.api.Thread
import godot.api.TileMapLayer
import godot.api.TileSet
import godot.api.TileSetSource

private const val MAX_TILE_REGION_CELLS = 4096
private const val MIN_CELL_WORD = -32768
private const val MAX_CELL_WORD = 32767

/** The native TileSet source class a cell was captured from. */
enum class TileMapSourceKind { ATLAS, SCENES }

/** A nonempty cell. [offset] is relative to the snapshot's top-left cell. */
data class TileMapCellSnapshot(
    val offset: Vector2i,
    val sourceId: Int,
    val sourceKind: TileMapSourceKind,
    val atlasCoords: Vector2i,
    val alternativeTile: Int,
)

/** A rectangular grid footprint with sparse, row-major cell records. Missing offsets denote empty cells. */
data class TileMapRegionSnapshot(val size: Vector2i, val cells: List<TileMapCellSnapshot>)

/**
 * Capture tile IDs and source kinds with no resource references in the result. Call on the main thread.
 * A region that exceeds 4,096 cells or signed 16-bit cell coordinates is refused, as is a dangling tile ID.
 */
fun TileMapLayer.captureTileRegion(owner: GodotScript, region: Rect2i): TileMapRegionSnapshot? {
    if (!boundedTileRegion(region.position, region.size)) return null
    return withTileSources(owner) { sources ->
        if (region.size.x == 0 || region.size.y == 0) return@withTileSources TileMapRegionSnapshot(region.size, emptyList())
        val cells = ArrayList<TileMapCellSnapshot>()
        for (y in 0 until region.size.y) {
            for (x in 0 until region.size.x) {
                val coordinates = Vector2i(region.position.x + x, region.position.y + y)
                val sourceId = getCellSourceId(coordinates).toInt()
                if (sourceId == -1) continue
                val source = sources.find(sourceId) ?: return@withTileSources null
                val atlas = getCellAtlasCoords(coordinates)
                val alternative = getCellAlternativeTile(coordinates).toInt()
                if (!source.resource.containsTile(atlas, alternative)) return@withTileSources null
                cells.add(TileMapCellSnapshot(Vector2i(x, y), sourceId, source.kind, atlas, alternative))
            }
        }
        TileMapRegionSnapshot(region.size, cells)
    }
}

/**
 * Paste a rectangle at [position], using the destination's grid coordinates and TileSet.
 * The entire footprint and each tile are validated before changing a cell. Matching tile IDs must
 * refer to the same source kind in the target. Empty positions clear the corresponding destination cells.
 */
fun TileMapLayer.replaceTileRegion(
    owner: GodotScript, position: Vector2i, snapshot: TileMapRegionSnapshot,
): Boolean {
    if (!boundedTileRegion(position, snapshot.size) ||
        snapshot.cells.size.toLong() > snapshot.size.x.toLong() * snapshot.size.y
    ) return false
    return withTileSources(owner) { sources ->
        val placements = HashMap<Vector2i, TileMapCellSnapshot>()
        for (cell in snapshot.cells) {
            val offset = cell.offset
            if (offset.x !in 0 until snapshot.size.x || offset.y !in 0 until snapshot.size.y ||
                placements.put(offset, cell) != null
            ) return@withTileSources false
            val source = sources.find(cell.sourceId) ?: return@withTileSources false
            if (source.kind != cell.sourceKind || !source.resource.containsTile(cell.atlasCoords, cell.alternativeTile))
                return@withTileSources false
        }
        if (snapshot.size.x == 0 || snapshot.size.y == 0) return@withTileSources true
        for (y in 0 until snapshot.size.y) {
            for (x in 0 until snapshot.size.x) {
                val coordinates = Vector2i(position.x + x, position.y + y)
                val cell = placements[Vector2i(x, y)]
                if (cell == null) eraseCell(coordinates)
                else setCell(coordinates, cell.sourceId.toLong(), cell.atlasCoords, cell.alternativeTile.toLong())
            }
        }
        true
    } ?: false
}

private fun boundedTileRegion(position: Vector2i, size: Vector2i): Boolean =
    size.x >= 0 && size.y >= 0 && size.x.toLong() * size.y <= MAX_TILE_REGION_CELLS &&
        position.x in MIN_CELL_WORD..MAX_CELL_WORD && position.y in MIN_CELL_WORD..MAX_CELL_WORD &&
        position.x.toLong() + size.x <= MAX_CELL_WORD + 1L && position.y.toLong() + size.y <= MAX_CELL_WORD + 1L

private inline fun <T> TileMapLayer.withTileSources(
    owner: GodotScript, action: (TileSources) -> T?,
): T? {
    if (!Thread.isMainThread() || !isAlive) return null
    val tileSet = getTileSet(owner) ?: return null
    val sources = TileSources(owner, tileSet)
    return try {
        action(sources)
    } finally {
        sources.release()
        tileSet.release()
    }
}

private class TileSource(val resource: TileSetSource, val kind: TileMapSourceKind)

private class TileSources(private val owner: GodotScript, private val tileSet: TileSet) {
    private val retained = mutableMapOf<Int, TileSource>()

    fun find(id: Int): TileSource? {
        if (id !in 0..MAX_CELL_WORD) return null
        retained[id]?.let { return it }
        if (!tileSet.hasSource(id.toLong())) return null
        val resource = tileSet.getSource(owner, id.toLong()) ?: return null
        val kind = resource.kind()
        if (kind == null) {
            resource.release()
            return null
        }
        return TileSource(resource, kind).also { retained[id] = it }
    }

    fun release() {
        retained.values.forEach { it.resource.release() }
    }
}

private fun TileSetSource.kind(): TileMapSourceKind? = when (className) {
    "TileSetAtlasSource" -> TileMapSourceKind.ATLAS
    "TileSetScenesCollectionSource" -> TileMapSourceKind.SCENES
    else -> null
}

private fun TileSetSource.containsTile(atlas: Vector2i, alternative: Int): Boolean =
    atlas.x in 0..MAX_CELL_WORD && atlas.y in 0..MAX_CELL_WORD && alternative in 0..MAX_CELL_WORD &&
        hasTile(atlas) && hasAlternativeTile(atlas, alternative.toLong())

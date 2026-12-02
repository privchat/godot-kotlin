package test.project

import godot.api.Resource
import godot.api.TileMapLayer
import godot.scripting.Rect2i
import godot.scripting.TileMapRegionSnapshot
import godot.scripting.Vector2i
import godot.scripting.captureTileRegion
import godot.scripting.replaceTileRegion

class KotlinTileMapRegionSnapshots : Resource() {
    private var saved: TileMapRegionSnapshot? = null

    fun capture(id: Long, region: Rect2i): Boolean {
        val captured = TileMapLayer.wrap(id).captureTileRegion(this, region) ?: return false
        saved = captured
        return true
    }

    fun query_size(id: Long, region: Rect2i): Long =
        TileMapLayer.wrap(id).captureTileRegion(this, region)?.size?.x?.toLong() ?: -1L

    fun rows(): List<String> = saved?.cells.orEmpty().map { cell ->
        "${cell.offset.x},${cell.offset.y}:${cell.sourceId}:${cell.sourceKind}:" +
            "${cell.atlasCoords.x},${cell.atlasCoords.y}:${cell.alternativeTile}"
    }

    fun paste(id: Long, position: Vector2i, scenario: String): Boolean {
        val snapshot = saved ?: return false
        val tail = snapshot.cells.last()
        val malformed = when (scenario) {
            "captured" -> snapshot
            "empty" -> snapshot.copy(cells = emptyList())
            "duplicate" -> snapshot.copy(cells = snapshot.cells + tail)
            "offset" -> snapshot.copy(cells = snapshot.cells.dropLast(1) + tail.copy(offset = snapshot.size))
            "wide_source" -> snapshot.copy(cells = snapshot.cells.dropLast(1) + tail.copy(sourceId = tail.sourceId + 65536))
            "wide_atlas" -> snapshot.copy(cells = snapshot.cells.dropLast(1) + tail.copy(atlasCoords = Vector2i(65536, 0)))
            "wide_alternative" -> snapshot.copy(cells = snapshot.cells.dropLast(1) + tail.copy(alternativeTile = tail.alternativeTile + 65536))
            "missing_source" -> snapshot.copy(cells = snapshot.cells.dropLast(1) + tail.copy(sourceId = 19))
            "missing_tile" -> snapshot.copy(cells = snapshot.cells.dropLast(1) + tail.copy(alternativeTile = 29))
            "budget" -> snapshot.copy(size = Vector2i(4097, 1))
            else -> return false
        }
        return TileMapLayer.wrap(id).replaceTileRegion(this, position, malformed)
    }
}

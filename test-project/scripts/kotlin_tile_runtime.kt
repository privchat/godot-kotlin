package test.project

import godot.api.TileData
import godot.api.TileMapLayer
import godot.api.TileSet
import godot.api.TileSetAtlasSource
import godot.api.TileSetScenesCollectionSource
import godot.scripting.Vector2i

class KotlinTileRuntime : TileMapLayer() {
    private val queried = mutableSetOf<Vector2i>()
    private val updated = mutableSetOf<Vector2i>()
    private val reported = mutableSetOf<Vector2i>()
    private var lastTile: TileData? = null
    private var cleanupSeen = false
    private var mutationSeen = false
    private var accepts = false

    fun kotlin_state(): String = "script=KotlinTileRuntime"

    fun kotlin_accept_tile(accept: Boolean) {
        accepts = accept
        queried.clear()
        updated.clear()
        reported.clear()
        lastTile = null
        mutationSeen = false
        cleanupSeen = false
    }

    fun kotlin_tile_trace(): String = listOf(
        queried == setOf(Vector2i(0, 0), Vector2i(1, 0)),
        updated == setOf(Vector2i(0, 0)),
        reported == setOf(Vector2i(0, 0), Vector2i(1, 0)),
        mutationSeen,
        lastTile?.isAlive == false,
        cleanupSeen,
    ).joinToString(",")

    fun kotlin_tile_integer_widths(
        tiles: TileSet,
        atlas: TileSetAtlasSource,
        scenes: TileSetScenesCollectionSource,
        tile: TileData,
    ): Boolean {
        val cell = Vector2i(5, 3)
        val origin = Vector2i(0, 0)
        val outsideInt32 = 0x1_0000_0000L
        val uint32Max = 0xffff_ffffL

        setCell(cell, 0, origin)
        ySortOrigin = -3
        tile.zIndex = 2
        tiles.setPhysicsLayerCollisionMask(0, uint32Max)
        scenes.setSceneTileDisplayPlaceholder(0, true)
        val valid = getCellSourceId(cell) == 0L && ySortOrigin == -3L && tile.zIndex == 2L &&
            tiles.getPhysicsLayerCollisionMask(0) == uint32Max &&
            atlas.getTileId(0) == origin && atlas.getTileAnimationFramesCount(origin) == 1L &&
            scenes.getSceneTileDisplayPlaceholder(0)
        val checked = listOf<() -> Any?>(
            { setCell(cell, outsideInt32 - 1, origin) },
            { setCell(cell, 0, origin, -outsideInt32) },
            { ySortOrigin = outsideInt32 },
            { tile.zIndex = -outsideInt32 + 1 },
            { tiles.setPhysicsLayerCollisionMask(0, outsideInt32) },
            { tiles.setPhysicsLayerCollisionMask(0, -1) },
            { tiles.getPhysicsLayerCollisionMask(outsideInt32) },
            { atlas.getTileId(outsideInt32) },
            { atlas.setTileAnimationFramesCount(origin, outsideInt32 + 1) },
            { scenes.setSceneTileDisplayPlaceholder(outsideInt32, false) },
        ).map { operation ->
            try {
                operation()
                false
            } catch (_: IllegalArgumentException) {
                true
            }
        }.all { it }
        val intact = getCellSourceId(cell) == 0L && ySortOrigin == -3L && tile.zIndex == 2L &&
            tiles.getPhysicsLayerCollisionMask(0) == uint32Max && atlas.getTileAnimationFramesCount(origin) == 1L &&
            scenes.getSceneTileDisplayPlaceholder(0)
        eraseCell(cell)
        ySortOrigin = 0
        tile.zIndex = 0
        tiles.setPhysicsLayerCollisionMask(0, 1)
        return valid && checked && intact
    }

    fun _use_tile_data_runtime_update(coords: Vector2i): Boolean {
        queried.add(coords)
        return accepts && coords == Vector2i(0, 0)
    }

    fun _tile_data_runtime_update(coords: Vector2i, tileData: TileData) {
        updated.add(coords)
        lastTile = tileData
        if (tileData.isAlive && tileData.getCollisionPolygonsCount(0) == 1L) {
            tileData.setCollisionPolygonsCount(0, 0)
            mutationSeen = tileData.getCollisionPolygonsCount(0) == 0L
        }
    }

    fun _update_cells(coords: List<Vector2i>, forcedCleanup: Boolean) {
        reported.addAll(coords)
        if (forcedCleanup) cleanupSeen = true
    }
}

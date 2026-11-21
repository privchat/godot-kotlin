package test.project

import godot.api.TileData
import godot.api.TileMapLayer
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

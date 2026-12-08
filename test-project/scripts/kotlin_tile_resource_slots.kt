package test.project

import godot.api.NavigationPolygon
import godot.api.OccluderPolygon2D
import godot.api.PhysicsMaterial
import godot.api.TileData
import godot.api.TileSet
import godot.scripting.Node

class KotlinTileResourceSlots : Node() {
    fun assign_physics(tiles: TileSet, value: PhysicsMaterial?) =
        tiles.setPhysicsLayerPhysicsMaterial(0, value)

    fun assign_tile(tile: TileData, nav: NavigationPolygon?, occluder: OccluderPolygon2D?) {
        tile.setNavigationPolygon(0, nav)
        tile.setOccluderPolygon(0, 1, occluder)
        tile.setOccluder(0, occluder)
    }

    fun reject_overwide(tiles: TileSet, tile: TileData): Boolean {
        val wrappedLayer = 1L shl 32
        val wrappedPolygon = wrappedLayer + 1
        return listOf(
            runCatching { tiles.setPhysicsLayerPhysicsMaterial(wrappedLayer, null) },
            runCatching { tile.setNavigationPolygon(wrappedLayer, null) },
            runCatching { tile.setOccluder(wrappedLayer, null) },
            runCatching { tile.setOccluderPolygon(wrappedLayer, 1, null) },
            runCatching { tile.setOccluderPolygon(0, wrappedPolygon, null) },
        ).all { it.exceptionOrNull() is IllegalArgumentException }
    }
}

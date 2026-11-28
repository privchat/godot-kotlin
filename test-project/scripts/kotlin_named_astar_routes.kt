package test.project

import godot.api.AStar2D
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedInt64Array

class KotlinNamedAStarRoutes : Resource() {
    @Export var namedRoutes: Map<String, PackedInt64Array> = mapOf()

    fun echo_routes(input: Map<String, PackedInt64Array>): Map<String, PackedInt64Array> = input

    fun connect_route(graph: AStar2D, name: String): Boolean {
        val ids = namedRoutes[name]?.values ?: return false
        if (ids.size < 2 || ids.toSet().size != ids.size ||
            ids.any { it < 0L || !graph.hasPoint(it) || graph.isPointDisabled(it) }
        ) return false
        for (index in 1 until ids.size) graph.connectPoints(ids[index - 1], ids[index], bidirectional = false)
        return true
    }

    fun oversized_routes(): Map<String, PackedInt64Array> =
        mapOf("too-many" to PackedInt64Array(List(8193) { it.toLong() }))
}

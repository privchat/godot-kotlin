package test.project

import godot.api.GraphEdit
import godot.api.Resource
import godot.scripting.GraphConnection
import godot.scripting.Rect2
import godot.scripting.StringName
import godot.scripting.Vector2
import godot.scripting.getClosestConnectionSnapshot
import godot.scripting.getConnectionSnapshots
import godot.scripting.getConnectionSnapshotsFromNode
import godot.scripting.getConnectionSnapshotsIntersectingRect
import godot.scripting.replaceConnectionSnapshots

class KotlinGraphConnectionSnapshots : Resource() {
    private val newEdge = GraphConnection(StringName("输出"), 0L, StringName("备选"), 0L, true)
    private var selected = emptyList<GraphConnection>()

    fun all_rows(graphId: Long): List<String> =
        GraphEdit.wrap(graphId).getConnectionSnapshots().map(::format)

    fun incident_rows(graphId: Long, name: StringName): List<String> =
        GraphEdit.wrap(graphId).getConnectionSnapshotsFromNode(name).map(::format)

    fun nearest(graphId: Long, point: Vector2, distance: Double): String =
        runCatching { GraphEdit.wrap(graphId).getClosestConnectionSnapshot(point, distance)?.let(::format).orEmpty() }
            .getOrDefault("rejected")

    fun capture_rect(graphId: Long, rect: Rect2): Boolean {
        val edges = runCatching { GraphEdit.wrap(graphId).getConnectionSnapshotsIntersectingRect(rect) }
            .getOrNull() ?: return false
        selected = edges
        return true
    }

    fun saved_rows(): List<String> = selected.map(::format)

    fun legacy_rows(graphId: Long): Boolean {
        val graph = GraphEdit.wrap(graphId)
        val legacy: List<Map<String, Any?>> = graph.getConnectionList()
        return legacy.size == graph.connections.size && legacy.all { row ->
            row["from_node"] is String && row["to_node"] is String &&
                row["from_port"] is Long && row["to_port"] is Long && row["keep_alive"] is Boolean
        }
    }

    fun replace_case(graphId: Long, scenario: String): Boolean {
        val edges = when (scenario) {
            "captured" -> selected
            "clear" -> emptyList()
            "switch" -> listOf(newEdge)
            "wrong_type" -> listOf(newEdge, newEdge.copy(toNode = StringName("异型")))
            "missing" -> listOf(newEdge, newEdge.copy(toNode = StringName("Missing")))
            "plain_node" -> listOf(newEdge, newEdge.copy(toNode = StringName("Plain")))
            "nested" -> listOf(newEdge, newEdge.copy(toNode = StringName("Plain/Nested")))
            "disabled" -> listOf(newEdge, newEdge.copy(toNode = StringName("Disabled")))
            "invalid_port" -> listOf(newEdge, newEdge.copy(toPort = 1L))
            "negative_port" -> listOf(newEdge, newEdge.copy(fromPort = -1L))
            "wrong_width" -> listOf(newEdge, newEdge.copy(fromPort = 1L shl 32))
            "duplicate" -> listOf(newEdge, newEdge.copy(keepAlive = false))
            "budget" -> List(4097) { newEdge }
            else -> return false
        }
        return GraphEdit.wrap(graphId).replaceConnectionSnapshots(edges)
    }

    private fun format(edge: GraphConnection): String =
        "${edge.fromNode.text}:${edge.fromPort}→${edge.toNode.text}:${edge.toPort}:${edge.keepAlive}"
}

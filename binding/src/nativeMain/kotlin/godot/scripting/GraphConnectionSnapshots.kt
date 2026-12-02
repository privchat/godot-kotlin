@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.scripting

import godot.api.GraphEdit
import godot.api.GraphNode
import godot.api.Thread
import godot.binding.NodeAccess
import godot.binding.SArg
import godot.binding.mathSArg
import godot.binding.readGraphConnectionHit
import godot.binding.readGraphConnections

private const val MAX_GRAPH_REPLACEMENT_CONNECTIONS = 4096

/** Read the whole graph in its native connection order. Call on the main thread. */
fun GraphEdit.getConnectionSnapshots(): List<GraphConnection> {
    check(Thread.isMainThread()) { "GraphEdit connections must be read on the main thread" }
    var answer: List<GraphConnection>? = null
    NodeAccess.callGenerated(instanceId, "GraphEdit", "get_connection_list", 3995934104L, 0, emptyList(),
        consumeRaw = { answer = readGraphConnections(it) })
    return checkNotNull(answer) { "GraphEdit returned invalid connections" }
}

/** Read incoming and outgoing connections. Unknown or disconnected nodes return an empty list. */
fun GraphEdit.getConnectionSnapshotsFromNode(node: StringName): List<GraphConnection> {
    require(validGraphNodeName(node)) { "GraphEdit requires a node name" }
    if (getConnectionSnapshots().none { it.fromNode == node || it.toNode == node }) return emptyList()
    var answer: List<GraphConnection>? = null
    NodeAccess.callGenerated(instanceId, "GraphEdit", "get_connection_list_from_node", 3147814860L, 1,
        listOf(SArg.Name(node.text)), consumeRaw = { answer = readGraphConnections(it) })
    return checkNotNull(answer) { "GraphEdit returned invalid node connections" }
}

/** Return laid-out connection curves that intersect a rectangle in GraphEdit coordinates. */
fun GraphEdit.getConnectionSnapshotsIntersectingRect(rect: Rect2): List<GraphConnection> {
    check(Thread.isMainThread()) { "GraphEdit connections must be read on the main thread" }
    require(finiteGraphPoint(rect.position) && finiteGraphPoint(rect.size) &&
        rect.size.x >= 0 && rect.size.y >= 0 &&
        (rect.position.x.toFloat() + rect.size.x.toFloat()).isFinite() &&
        (rect.position.y.toFloat() + rect.size.y.toFloat()).isFinite()) {
        "GraphEdit requires a finite rectangle with nonnegative dimensions"
    }
    if (rect.size.x == 0.0 || rect.size.y == 0.0) return emptyList()
    var answer: List<GraphConnection>? = null
    NodeAccess.callGenerated(instanceId, "GraphEdit", "get_connections_intersecting_with_rect", 2709748719L, 1,
        listOf(mathSArg(rect)), consumeRaw = { answer = readGraphConnections(it) })
    return checkNotNull(answer) { "GraphEdit returned invalid intersecting connections" }
}

/** Read the nearest laid-out connection in GraphEdit coordinates, or null on a miss. */
fun GraphEdit.getClosestConnectionSnapshot(point: Vector2, maxDistance: Double = 4.0): GraphConnection? {
    check(Thread.isMainThread()) { "GraphEdit connections must be read on the main thread" }
    require(finiteGraphPoint(point) && maxDistance >= 0.0 && maxDistance.toFloat().isFinite()) {
        "GraphEdit requires a finite position and nonnegative finite hit distance"
    }
    if (maxDistance == 0.0) return null
    var answer: List<GraphConnection>? = null
    NodeAccess.callGenerated(instanceId, "GraphEdit", "get_closest_connection_at_point", 453879819L, 2,
        listOf(mathSArg(point), SArg.Decimal(maxDistance)), consumeRaw = {
            answer = readGraphConnectionHit(it)
        })
    return checkNotNull(answer) { "GraphEdit returned an invalid nearest connection" }.singleOrNull()
}

/**
 * Validate up to 4,096 edges and replace the graph's connection list on the main thread.
 * Endpoints must be direct GraphNode children with enabled compatible ports. Repeated edges,
 * unavailable graphs, and invalid endpoints leave the current connections intact. An empty list clears.
 */
fun GraphEdit.replaceConnectionSnapshots(connections: List<GraphConnection>): Boolean {
    if (!Thread.isMainThread() || !NodeAccess.isClassOf(instanceId, "GraphEdit") ||
        connections.size > MAX_GRAPH_REPLACEMENT_CONNECTIONS
    ) return false
    val candidate = connections.toList()
    val seen = HashSet<GraphConnection>()
    val nodes = mutableMapOf<StringName, GraphNode>()
    fun endpoint(name: StringName): GraphNode? {
        if (!validGraphNodeName(name)) return null
        nodes[name]?.let { return it }
        val child = getNodeOrNull(name.text) ?: return null
        if (child.name != name.text || child.parent?.instanceId != instanceId ||
            !NodeAccess.isClassOf(child.instanceId, "GraphNode")
        ) return null
        return GraphNode.wrap(child.instanceId).also { nodes[name] = it }
    }
    for (edge in candidate) {
        if (!seen.add(edge.copy(keepAlive = false))) return false
        val source = endpoint(edge.fromNode) ?: return false
        val target = endpoint(edge.toNode) ?: return false
        if (edge.fromPort !in 0L until source.getOutputPortCount() ||
            edge.toPort !in 0L until target.getInputPortCount()
        ) return false
        val fromType = source.getOutputPortType(edge.fromPort)
        val toType = target.getInputPortType(edge.toPort)
        if (fromType != toType && !isValidConnectionType(fromType, toType)) return false
    }
    this.connections = candidate
    return true
}

private fun validGraphNodeName(name: StringName): Boolean =
    name.text.isNotEmpty() && name.text.none { it == '\u0000' || it == ':' || it == '/' } &&
        name.text != "." && name.text != ".."

private fun finiteGraphPoint(point: Vector2): Boolean =
    point.x.toFloat().isFinite() && point.y.toFloat().isFinite()

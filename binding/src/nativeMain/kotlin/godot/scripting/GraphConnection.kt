package godot.scripting

/** A value snapshot of one GraphEdit connection. Names identify the graph nodes. */
data class GraphConnection(
    val fromNode: StringName,
    val fromPort: Long,
    val toNode: StringName,
    val toPort: Long,
    val keepAlive: Boolean = false,
)

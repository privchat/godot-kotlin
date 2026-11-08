package godot.binding

import godot.gdext.GDEXTENSION_VARIANT_TYPE_DICTIONARY
import godot.scripting.GraphConnection
import godot.scripting.StringName

internal fun graphConnections(values: List<Any?>): List<GraphConnection> = values.map { value ->
    val row = value as? Map<*, *> ?: error("GraphEdit returned a connection that is not a Dictionary")
    GraphConnection(
        fromNode = StringName(row["from_node"] as? String ?: error("GraphEdit connection is missing its source")),
        fromPort = row["from_port"] as? Long ?: error("GraphEdit connection is missing its source port"),
        toNode = StringName(row["to_node"] as? String ?: error("GraphEdit connection is missing its target")),
        toPort = row["to_port"] as? Long ?: error("GraphEdit connection is missing its target port"),
        keepAlive = row["keep_alive"] as? Boolean ?: error("GraphEdit connection is missing its keep-alive flag"),
    )
}

internal fun graphConnectionsSArg(values: List<GraphConnection>): SArg = SArg.Items(
    values.map { connection ->
        require(connection.fromPort in 0L..Int.MAX_VALUE.toLong() && connection.toPort in 0L..Int.MAX_VALUE.toLong()) {
            "GraphEdit connection ports must fit a nonnegative 32-bit integer"
        }
        require(connection.fromNode.text.isNotEmpty() && connection.toNode.text.isNotEmpty() &&
            '\u0000' !in connection.fromNode.text && '\u0000' !in connection.toNode.text) {
            "GraphEdit connections require nonempty node names without NUL characters"
        }
        CValue.Entries(listOf(
            "from_node" to CValue.Name(connection.fromNode.text),
            "from_port" to CValue.Number(connection.fromPort),
            "to_node" to CValue.Name(connection.toNode.text),
            "to_port" to CValue.Number(connection.toPort),
            "keep_alive" to CValue.Flag(connection.keepAlive),
        ))
    },
    elementBuiltin = GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong(),
)

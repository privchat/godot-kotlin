package godot.scripting

import godot.binding.NodeAccess
import kotlin.reflect.KFunction1

@Target(AnnotationTarget.FUNCTION)
annotation class Signal

/** A borrowed engine object. The ID is resolved on each access; this wrapper never owns the node. */
open class Node : GodotScript() {
    open fun _ready() {}
    open fun _enter_tree() {}
    open fun _exit_tree() {}
    open fun _process(delta: Double) {}

    fun setProcess(enabled: Boolean) = NodeAccess.setProcess(instanceId, enabled)
    fun emitSignal(signal: KFunction1<Long, Unit>, value: Long) = NodeAccess.emitSignal(instanceId, signal.name, value)
    fun getChild(index: Long): Node = Node().also { it.instanceId = NodeAccess.child(instanceId, index) }
    fun getChild2D(index: Long): Node2D = Node2D().also {
        it.instanceId = NodeAccess.child(instanceId, index)
        NodeAccess.require2D(it.instanceId)
    }

    fun getNodeOrNull(path: String): Node? = NodeAccess.nodeAtPath(instanceId, path)?.let { id ->
        Node().also { it.instanceId = id }
    }

    fun getNode(path: String): Node = getNodeOrNull(path) ?: error("Node path does not exist: $path")

    /** Returns null for a missing path or a node whose native type is not Node2D. */
    fun getNode2DOrNull(path: String): Node2D? = NodeAccess.nodeAtPath(instanceId, path)?.let { id ->
        if (NodeAccess.is2D(id)) Node2D().also { it.instanceId = id } else null
    }

    fun getNode2D(path: String): Node2D = getNode2DOrNull(path) ?: error("Node2D path does not exist or has wrong type: $path")
}

data class Vector2(val x: Double, val y: Double) {
    operator fun plus(other: Vector2) = Vector2(x + other.x, y + other.y)
    operator fun times(scale: Double) = Vector2(x * scale, y * scale)
}

open class Node2D : Node() {
    var position: Vector2
        get() = NodeAccess.position(instanceId)
        set(value) = NodeAccess.setPosition(instanceId, value)
}

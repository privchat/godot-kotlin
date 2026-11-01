// User script compiled by Kotlin/Native and read by the build-time table generator.
// Edit this source, not its deployed copy under test-project/scripts.
// Lifecycle overrides, exported scalar properties and @Signal metadata all come from this file.
package test.project

import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.asNode2DOrNull
import godot.scripting.Vector2
import godot.scripting.Signal
import godot.binding.asEnemy

class Player : Node2D() {
    @Export(range = "0.0,20.0,0.1") var speed: Double = 1.0

    @Export var lives: Long = 3

    @Export var title: String = "Player"

    @Export var active: Boolean = true

    var readyTag = "none"
    var bumps = 0L
    var readyCount = 0
    var enterCount = 0
    var exitCount = 0
    var warningAsks = 0
    var lastWarning = "none"

    var borrowedChild: Node2D? = null

    override fun _ready() {
        readyCount++
        readyTag = "player-ready"
        setProcess(false)
    }

    override fun _enter_tree() {
        enterCount++
    }

    override fun _exit_tree() {
        exitCount++
    }

    fun kotlin_ping(): String = "pong"

    @Signal fun kotlin_damaged(amount: Long) {
        emitSignal(::kotlin_damaged, amount)
    }

    override fun _process(delta: Double) {
        position = position + Vector2(speed * delta, 0.0)
    }

    fun kotlin_move(amount: Double): Double {
        position = position + Vector2(amount, 0.0)
        return position.x
    }

    fun kotlin_move_child(amount: Double): Double {
        val child = getChild2D(0)
        child.position = child.position + Vector2(amount, 0.0)
        return child.position.x
    }

    fun kotlin_attack_child(): String {
        val target = getChild(1).asEnemy() ?: return "missing"
        return target.kotlin_attack()
    }

    fun kotlin_wrong_child_type(): Boolean {
        return getChild(0).asEnemy() == null
    }

    fun kotlin_find_enemy(path: String): String {
        return getNodeOrNull(path)?.asEnemy()?.kotlin_attack() ?: "missing"
    }

    fun kotlin_move_path(path: String, amount: Double): Double {
        val target = getNode2D(path)
        target.position = target.position + Vector2(amount, 0.0)
        return target.position.x
    }

    fun kotlin_has_2d_path(path: String): Boolean {
        return getNode2DOrNull(path) != null
    }

    fun kotlin_capture_child() {
        borrowedChild = getChild2D(0)
    }

    fun kotlin_use_captured(): Double {
        return borrowedChild!!.position.x
    }

    fun kotlin_motion(enabled: Boolean) {
        setProcess(enabled)
    }

    fun kotlin_start() {
        setProcess(true)
    }

    fun kotlin_pause() {
        setProcess(false)
    }

    fun kotlin_reset() {
        setProcess(false)
        position = Vector2(100.0, 200.0)
    }

    fun kotlin_bump(amount: Long): String {
        bumps += amount
        return "bumps=$bumps"
    }

    fun kotlin_spawn(count: Long): String {
        var index = 0L
        while (index < count) {
            val child = Godot.instantiate2D("Node2D")
            child.name = "spawn$index"
            child.position = Vector2(index.toDouble() * 8.0, 0.0)
            addChild(child)
            index++
        }
        if (childCount == 0L) return "children=0"
        return "children=$childCount first=${getChild(0).name}"
    }

    fun kotlin_orphans(times: Long): String {
        var index = 0L
        var stale = 0L
        while (index < times) {
            val orphan = Godot.instantiate2D("Node2D")
            orphan.free()
            if (!orphan.isAlive) stale++
            index++
        }
        return "orphans=$index stale=$stale children=$childCount"
    }

    fun kotlin_double_free(): String {
        val orphan = Godot.instantiate2D("Node2D")
        orphan.free()
        var message = "succeeded"
        try {
            orphan.free()
        }
        catch (failure: RuntimeException) {
            message = failure.message ?: "no message"
        }
        return "second=$message alive=${orphan.isAlive}"
    }

    fun kotlin_spawn_refused(className: String): String {
        var message = "created"
        try {
            val created = Godot.instantiate(className)
            val wrapped = created is Node2D
            created.free()
            message = "created node2d=$wrapped"
        }
        catch (failure: RuntimeException) {
            message = failure.message ?: "no message"
        }
        return message
    }

    fun kotlin_spawn2d_refused(className: String): String {
        var message = "created"
        try {
            val spawned = Godot.instantiate2D(className)
            spawned.free()
            message = "created as Node2D"
        }
        catch (failure: RuntimeException) {
            message = failure.message ?: "no message"
        }
        return message
    }

    fun kotlin_child_info(index: Long): String {
        val child = getChild(index)
        return "name=${child.name} parent=${child.parent != null} inside=${child.isInsideTree} path=${child.path}"
    }

    fun kotlin_remove_child(index: Long): String {
        val child = getChild2D(index)
        removeChild(child)
        return "children=$childCount detached=${child.parent == null} inside=${child.isInsideTree}"
    }

    fun kotlin_free_child(index: Long): String {
        val child = getChild2D(index)
        child.free()
        return "children=$childCount alive=${child.isAlive}"
    }

    fun kotlin_transform(): String {
        rotation = 0.5
        scale = Vector2(2.0, 3.0)
        visible = false
        globalPosition = Vector2(10.0, 20.0)
        return "rotation=${rotation} scale_x=${scale.x} visible=$visible global_x=${globalPosition.x}"
    }

    fun kotlin_queue_free_last(): String {
        val last = getChild2D(childCount - 1)
        last.queueFree()
        return "pending=${last.isInsideTree} children=$childCount"
    }

    fun kotlin_take_node(target: Node2D): String {
        target.position = target.position + Vector2(1.0, 2.0)
        return "name=${target.name} self=${target.instanceId == instanceId} x=${target.position.x} alive=${target.isAlive}"
    }

    fun kotlin_take_any(target: Node): String {
        val as2D = target.asNode2DOrNull()
        return "name=${target.name} children=${target.childCount} two_d=${as2D != null}"
    }

    fun kotlin_make_child(childName: String): Node2D {
        val child = Godot.instantiate2D("Node2D")
        child.name = childName
        addChild(child)
        return child
    }

    fun kotlin_free_and_return(): Node2D {
        val orphan = Godot.instantiate2D("Node2D")
        orphan.free()
        return orphan
    }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName ready=$readyCount bumps=$bumps tag=$readyTag " +
            "enter=$enterCount exit=$exitCount warns=$warningAsks last_warn=$lastWarning " +
            "speed=$speed lives=$lives"
    }

    fun _get_property_warning(property: String): String {
        warningAsks++
        lastWarning = property
        return if (property == "lives") "kotlin: lives is managed by the script" else ""
    }

    fun _is_read_only(): Boolean = false
}

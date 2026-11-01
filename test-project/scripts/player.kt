// User script compiled by Kotlin/Native and read by the build-time table generator.
// Edit this source, not its deployed copy under test-project/scripts.
// Lifecycle overrides, exported scalar properties and @Signal metadata all come from this file.
package test.project

import godot.scripting.Export
import godot.scripting.Node2D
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

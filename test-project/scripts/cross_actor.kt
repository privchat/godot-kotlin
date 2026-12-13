// The same live script instance is available through its base and leaf types.
package test.project

import godot.binding.asCrossActor
import godot.binding.asCrossHeir
import godot.binding.asCrossTarget
import godot.scripting.Export
import godot.scripting.Node2D

class CrossActor : Node2D() {
    @Export var label: String = "actor"

    fun kotlin_attack_child(): String = getChild(1).asCrossTarget()?.kotlin_attack() ?: "missing"

    fun kotlin_wrong_child_type(): Boolean = getChild(0).asCrossTarget() == null

    fun kotlin_find_target(path: String): String = getNodeOrNull(path)?.asCrossTarget()?.kotlin_attack() ?: "missing"

    fun kotlin_has_2d_path(path: String): Boolean = getNode2DOrNull(path) != null

    fun kotlin_buff(amount: Long): String {
        val target = getNodeOrNull("Foe")?.asCrossTarget() ?: return "missing"
        val power = target.kotlin_buff(amount)
        return "power=$power attack=${target.kotlin_attack()} hits=${target.kotlin_hits()}"
    }

    fun kotlin_identity(): String {
        val first = getNodeOrNull("Foe")?.asCrossTarget() ?: return "missing"
        val second = getNodeOrNull("Foe")?.asCrossTarget() ?: return "missing"
        first.tag = "borrowed"
        return "same=${first === second} tag=${second.tag}"
    }

    fun kotlin_self(): String {
        val me = getNodeOrNull(".")
        return "actor=${me?.asCrossActor() != null} target=${me?.asCrossTarget() != null}"
    }

    fun kotlin_typed_get(path: String): String = if (getNodeOrNull(path)?.asCrossTarget() != null) "ok" else "null"

    fun kotlin_hard_cast(path: String): String = try {
        getScriptNode<CrossTarget>(path)
        "ok"
    } catch (_: ClassCastException) {
        "wrong-type"
    }

    fun kotlin_heir_cast(): String {
        val node = getNodeOrNull("Heir")
        val base = node?.asCrossTarget()
        val leaf = node?.asCrossHeir()
        val same = base != null && base === leaf && base === getScriptNodeOrNull<CrossTarget>("Heir") &&
            base === getScriptNode<CrossTarget>(godot.scripting.NodePath("Heir")) &&
            base === getScriptChild<CrossTarget>(-1) && base === getScriptChildOrNull<CrossHeir>(-1)
        val refused = getScriptChildOrNull<CrossTarget>(childCount) == null &&
            getScriptChildOrNull<CrossTarget>(-childCount - 1) == null &&
            getScriptNodeOrNull<CrossHeir>("Foe") == null && getScriptNodeOrNull<CrossTarget>("Missing") == null
        return "base=${base != null} leaf=${leaf != null} same=$same refused=$refused"
    }

    fun kotlin_plain(x: Long): Long = x * 2

    fun kotlin_state(): String = "script=CrossActor label=$label"
}
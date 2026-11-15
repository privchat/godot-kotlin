// P5-323 — matrix 2.11 (cross-script calls): the caller half of the shared cell, paired with CrossActor.cs. Every
// method here borrows a typed script off a live node and calls it, which is the row's trigger (`other as Enemy` /
// `GetNode<T>`); the GDScript driver asserts the answers from outside, over Object.call and Object.get.
//
// The borrow is the generated `as<Class>()` extension (script-tables.gradle.kts:7824-7828): a liveness guard
// (NodeAccess.isAlive, NodeAccess.kt:30) then `KotlinScriptType.instanceState(instanceId) as? holder` (KotlinScript.kt:742)
// and the holder's `user`. A node with no script, a node with a DIFFERENT script class and a freed node all answer
// null, so the caller's `?:` branch is the refusal. C# reaches the same answers by CLR type identity on the managed
// object the engine hands back (InteropUtils.cs:11-48, ScriptManagerBridge.cs:145/:158/:160).
//
// The typed node getters differ in spelling, not in the shared answers: Kotlin's `getNodeOrNull` / `getNode2DOrNull`
// (Node.kt:146-155) resolve through Node.get_node_or_null (NodeAccess.kt:419-425, silent on a missing path) and filter
// the native class with an object cast (:412-416); C#'s `GetNodeOrNull<T>` / `GetChildOrNull<T>` are
// `GetNodeOrNull(path) as T` (NodeExtensions.cs:80-83) and a bounds-checked `GetChild(idx) as T` (:126-130).
//
// `kotlin_hard_cast` is the data face: C# spells the throwing `GetNode<T>` there, Kotlin has only the null-returning
// cast, so the two answers differ by design and the driver prints them without asserting equality.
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

    /** Kotlin's only typed node getter is null-returning; there is no `getNode<T>` that throws on a wrong script. */
    fun kotlin_hard_cast(path: String): String = if (getNodeOrNull(path)?.asCrossTarget() != null) "ok" else "null"

    fun kotlin_heir_cast(): String {
        val node = getNodeOrNull("Heir")
        return "base=${node?.asCrossTarget() != null} leaf=${node?.asCrossHeir() != null}"
    }

    fun kotlin_plain(x: Long): Long = x * 2

    fun kotlin_state(): String = "script=CrossActor label=$label"
}
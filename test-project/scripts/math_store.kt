// P2-1 acceptance for the engine's small value structs on every script boundary channel: method parameters and
// returns, exported properties (constructor-literal defaults, Inspector-path writes, revert), a `@Signal` that emits
// them, and a connected closure that receives them. `scene/math_probe.gd` drives it on every target in dev.PROBES.
package test.project

import godot.scripting.Color
import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.Rect2
import godot.scripting.Signal
import godot.scripting.Vector2
import godot.scripting.Vector2i
import godot.scripting.Vector3

class MathStore : GodotScript() {
    @Export var offset: Vector2 = Vector2(1.5, -2.0)
    @Export var cell: Vector2i = Vector2i(3, 4)
    @Export var up: Vector3 = Vector3(0.0, 1.0, 0.0)
    @Export var bounds: Rect2 = Rect2(0.0, 0.0, 8.0, 4.0)
    @Export var tint: Color = Color(1.0, 0.5, 0.25)

    var heard = "none"

    fun kotlin_add(a: Vector2, b: Vector2): Vector2 = a + b

    fun kotlin_step(c: Vector2i, n: Long): Vector2i = c + Vector2i(n.toInt(), n.toInt())

    fun kotlin_dot(a: Vector3, b: Vector3): Double = a.dot(b)

    fun kotlin_contains(r: Rect2, p: Vector2): Boolean = r.hasPoint(p)

    fun kotlin_grow(r: Rect2, by: Double): Rect2 = Rect2(r.position.x - by, r.position.y - by, r.size.x + 2 * by, r.size.y + 2 * by)

    fun kotlin_lerp(a: Color, b: Color, w: Double): Color = a.lerp(b, w)

    @Signal fun moved(to: Vector2, at: Vector2i, shade: Color) {
        emitSignal(::moved, to, at, shade)
    }

    fun kotlin_emit() = moved(offset, cell, tint)

    /** Connects a closure that reads three math arguments of [signal] on [target] with the typed getters. */
    fun kotlin_listen(target: Node, signal: String): Long = Godot.connectArgs(target, signal, this) { args ->
        heard = "${args.kind(0)}|${args.kind(1)}|${args.kind(2)} ${args.vector3(0)} ${args.rect2(1)} ${args.color(2)}"
    }

    fun kotlin_heard(): String = heard

    fun kotlin_state(): String = "script=MathStore offset=$offset cell=$cell up=$up bounds=$bounds tint=$tint"
}

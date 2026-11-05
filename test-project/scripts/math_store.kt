// P2-1 acceptance for the engine's small value structs on every script boundary channel: method parameters and
// returns, exported properties (constructor-literal defaults, Inspector-path writes, revert), a `@Signal` that emits
// them, and a connected closure that receives them. `scene/math_probe.gd` drives it on every target in dev.PROBES.
package test.project

import godot.scripting.AABB
import godot.scripting.Basis
import godot.scripting.Color
import godot.scripting.Plane
import godot.scripting.Projection
import godot.scripting.Quaternion
import godot.scripting.Rect2i
import godot.scripting.Transform2D
import godot.scripting.Transform3D
import godot.scripting.Vector3i
import godot.scripting.Vector4
import godot.scripting.Vector4i
import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.NodePath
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

    // P2-2 — the second batch, as exports with constructor-literal defaults.
    @Export var grid: Vector3i = Vector3i(1, -2, 3)
    @Export var quad: Vector4 = Vector4(1.0, 2.0, 3.0, 4.0)
    @Export var quadi: Vector4i = Vector4i(-1, 0, 1, 2)
    @Export var tile: Rect2i = Rect2i(0, 0, 16, 8)
    @Export var spin: Quaternion = Quaternion(0.0, 0.0, 0.0, 1.0)
    @Export var ground: Plane = Plane(0.0, 1.0, 0.0, 2.0)
    @Export var box: AABB = AABB(0.0, 0.0, 0.0, 1.0, 2.0, 3.0)
    @Export var place2: Transform2D = Transform2D(1.0, 0.0, 0.0, 1.0, 5.0, -3.0)
    @Export var turn: Basis = Basis(0.0, 1.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0, 1.0)
    @Export var place3: Transform3D = Transform3D(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 1.0, 2.0, 3.0)
    @Export var lens: Projection = Projection(
        1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
    )

    // P2-10 — NodePath as an export, and as a parameter/return/signal argument below.
    @Export var target: NodePath = NodePath("../Target")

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

    // P2-10 — NodePath and the list shapes, including a Packed array handed to a List parameter.
    fun kotlin_path_child(p: NodePath, name: String): NodePath = NodePath(p.path + "/" + name)
    fun kotlin_points_sum(points: List<Vector2>): Vector2 = points.fold(Vector2(0.0, 0.0)) { sum, p -> sum + p }
    fun kotlin_word_count(words: List<String>): Long = words.size.toLong()
    fun kotlin_shift(points: List<Vector3>, by: Vector3): List<Vector3> = points.map { it + by }
    fun kotlin_shades(): List<Color> = listOf(Color(1.0, 0.0, 0.0), Color(0.0, 0.0, 1.0, 0.5))

    @Signal fun aimed(at: NodePath) {
        emitSignal(::aimed, at)
    }

    fun kotlin_aim() = aimed(target)

    // P2-2 — each kind through a parameter and back out a return, and the two transforms doing arithmetic in Kotlin.
    fun kotlin_echo_vector3i(v: Vector3i): Vector3i = v + Vector3i(1, 1, 1)
    fun kotlin_echo_vector4(v: Vector4): Vector4 = Vector4(v.w, v.z, v.y, v.x)
    fun kotlin_echo_vector4i(v: Vector4i): Vector4i = Vector4i(v.w, v.z, v.y, v.x)
    fun kotlin_echo_rect2i(r: Rect2i): Long = r.area.toLong()
    fun kotlin_echo_quaternion(q: Quaternion): Quaternion = Quaternion(-q.x, -q.y, -q.z, q.w)
    fun kotlin_plane_distance(p: Plane, at: Vector3): Double = p.distanceTo(at)
    fun kotlin_echo_aabb(b: AABB): Double = b.volume
    fun kotlin_xform2(t: Transform2D, p: Vector2): Vector2 = t.xform(p)
    fun kotlin_basis(b: Basis, v: Vector3): Vector3 = b.xform(v)
    fun kotlin_echo_basis(b: Basis): Basis = b
    fun kotlin_xform3(t: Transform3D, p: Vector3): Vector3 = t.xform(p)
    fun kotlin_echo_transform3d(t: Transform3D): Transform3D = t
    fun kotlin_echo_projection(p: Projection): Projection = p

    @Signal fun placed(at: Transform3D, box: AABB, spin: Quaternion) {
        emitSignal(::placed, at, box, spin)
    }

    fun kotlin_emit_placed() = placed(place3, box, spin)

    fun kotlin_state(): String = "script=MathStore offset=$offset cell=$cell up=$up bounds=$bounds tint=$tint"
}

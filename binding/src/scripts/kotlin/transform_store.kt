// Transform driver for scene/transform_probe.gd (P5-329, matrix 1.3 2D/3D 节点与变换类型).
//
// The C# baseline column said only "全", a document inference. The official .NET generator emits every transform
// member as a PROPERTY that delegates to the generated accessor method — `get => GetRotation();` /
// `set => SetRotation(value);` (modules/mono/editor/bindings_generator.cpp:2792-2827), the property's type taken
// from the getter's return type (:2733) with `real_t` mapped to `float` (:3745-3757). The accessor itself ptrcalls,
// and there `float` is marshalled as `double` (:4812-4817, "The expected type for 'float' in ptrcall is 'double'").
// So C# has ONE channel per member.
//
// Kotlin has TWO on Node2D: `position/rotation/scale/globalPosition` are hand-written over a raw ptrcall
// (godot/scripting/Node.kt, godot/binding/NodeAccess.kt:371-408 and :660-676), while the other eight properties and
// all 34 functions are generated over the Variant path (EngineCall). Node3D is entirely generated. The same
// engine value therefore reaches Kotlin through two different marshalling routes, and `kotlin_channel2d` is the
// cell that measures whether they agree. The raw route's widths are the engine's own: `PtrToArg<float>` is
// `PtrToArgConvert<float, double>` (core/variant/method_ptrcall.h:167) so a real_t return really is eight bytes,
// while `PtrToArg<Vector2>` is `PtrToArgDirect` (:173) so a Vector2 really is two floats in this float32 build.
//
// Every engine-computed value is handed IN by the driver, which reads it through GDScript's own node properties,
// so no cell embeds a formula the two languages could evaluate differently. Write/readback cells use values that
// are exact in float32 (7.5, 0.25, 1.5, …) because Node2D and Node3D both cache rotation/scale/skew as members
// (scene/2d/node_2d.cpp:168-205, scene/3d/node_3d.cpp:788-826) rather than recomputing them from the matrix.
// Booleans are spelled true/false to match Kotlin's toString (the C# twin routes them through KFormat.B).
package test.project

import godot.api.*
import godot.scripting.Node2D
import godot.scripting.Transform2D
import godot.scripting.Transform3D
import godot.scripting.Vector2
import godot.scripting.Vector3
import kotlin.math.abs

class TransformStore : Node2D() {
    // phase1l.gd:93 sweeps every res://scripts/*.kt and calls kotlin_state(); a store without it fails regression-1l.
    fun kotlin_state(): String = "script=TransformStore"

    private fun near(a: Double, b: Double): Boolean = abs(a - b) < 1e-4
    private fun near(a: Vector2, b: Vector2): Boolean = near(a.x, b.x) && near(a.y, b.y)
    private fun near(a: Vector3, b: Vector3): Boolean = near(a.x, b.x) && near(a.y, b.y) && near(a.z, b.z)

    /** 1.3 — the hand-written local properties: write, read back. The driver re-reads the engine afterwards. */
    fun kotlin_local2d(pos: Vector2, rot: Double, size: Vector2): String {
        position = pos
        rotation = rot
        scale = size
        return "pos=" + (position == pos) + " rot=" + (rotation == rot) + " scale=" + (scale == size)
    }

    /**
     * 1.3 — the channel cell. `rotation`/`position`/`scale`/`globalPosition` are the hand-written raw-ptrcall
     * properties; `getRotation()`/`getPosition()`/`getScale()`/`getGlobalPosition()` and `rotationDegrees`/
     * `globalRotation`/`globalScale` are generated over Variant. In C# all of these are the same ptrcall channel,
     * so this cell is where the two languages' generation shapes actually differ.
     */
    fun kotlin_channel2d(deg: Double, grot: Double, gsize: Vector2): String =
        "rot=" + (rotation == getRotation()) +
            " pos=" + (position == getPosition()) +
            " scale=" + (scale == getScale()) +
            " gpos=" + (globalPosition == getGlobalPosition()) +
            " deg=" + near(rotationDegrees, deg) +
            " grot=" + near(globalRotation, grot) +
            " gscale=" + (globalScale == gsize)

    /** 1.3 — the global reads under a transformed parent, against the engine's own answer. */
    fun kotlin_global2d(gpos: Vector2, grot: Double, gsize: Vector2): String =
        "pos=" + (globalPosition == gpos) +
            " rot=" + near(globalRotation, grot) +
            " scale=" + (globalScale == gsize)

    /**
     * 1.3 — writing the global position has to move the local one. The local answer is EXACT: it is the engine's own
     * `parent->get_global_transform().affine_inverse().xform(p_pos)` (scene/2d/node_2d.cpp:298-307), handed in by the
     * driver. The global readback is only approximate, and that is the engine's float32 storage, not a language
     * channel: a GDScript-only witness measured dy=7.62939453125e-06 (one ULP at 125.0) for the same write, with the
     * local comparison still exact. So this cell asserts the local exactly and the landing within tolerance, and the
     * driver then re-runs kotlin_global2d to prove the readback equals the engine's own value bit for bit.
     */
    fun kotlin_write_global2d(target: Vector2, expectedLocal: Vector2): String {
        globalPosition = target
        return "local=" + (position == expectedLocal) + " moved=" + near(globalPosition, target)
    }

    /** 1.3 — Transform2D as a whole, both local and global, component by component. */
    fun kotlin_transform2d(expected: Transform2D, expectedGlobal: Transform2D): String {
        val local = transform
        val global = globalTransform
        return "local=" + (local == expected) +
            " global=" + (global == expectedGlobal) +
            " origin=" + (local.origin == position) +
            " gorigin=" + (global.origin == globalPosition)
    }

    /** 1.3 — skew is a generated extension property in Kotlin and a plain property in C#. Exact literals. */
    fun kotlin_skew2d(value: Double): String {
        val before = transform
        skew = value
        val wrote = skew == value
        val changed = transform != before
        skew = 0.0
        return "wrote=$wrote restored=" + (skew == 0.0) + " changed=$changed"
    }

    /** 1.3 — toGlobal/toLocal are generated functions in Kotlin, instance methods in C#. */
    fun kotlin_roundtrip2d(point: Vector2): String {
        val global = toGlobal(point)
        val back = toLocal(global)
        return "back=" + near(back, point) + " moved=" + (global != point)
    }

    /** 1.3 — Node3D is entirely generated in Kotlin; every member here is the Variant path. */
    fun kotlin_local3d(node: Node3D, pos: Vector3, rot: Vector3, size: Vector3): String {
        node.position = pos
        node.rotation = rot
        node.scale = size
        return "pos=" + (node.position == pos) +
            " rot=" + (node.rotation == rot) +
            " scale=" + (node.scale == size) +
            " chan=" + (node.getPosition() == pos && node.getRotation() == rot && node.getScale() == size)
    }

    fun kotlin_global3d(node: Node3D, gpos: Vector3, grot: Vector3): String =
        "pos=" + near(node.globalPosition, gpos) +
            " rot=" + near(node.globalRotation, grot) +
            " chan=" + near(node.getGlobalPosition(), gpos)

    fun kotlin_transform3d(node: Node3D, expected: Transform3D, expectedGlobal: Transform3D): String {
        val local = node.transform
        val global = node.globalTransform
        return "local=" + (local == expected) +
            " global=" + (global == expectedGlobal) +
            " origin=" + (local.origin == node.position) +
            " gorigin=" + (global.origin == node.globalPosition)
    }

    fun kotlin_roundtrip3d(node: Node3D, point: Vector3): String {
        val global = node.toGlobal(point)
        val back = node.toLocal(global)
        return "back=" + near(back, point) + " moved=" + (global != point)
    }

    /**
     * 1.3 — the float32 storage cell. Kotlin exposes Double where C# exposes float, but both read the engine's
     * float32 member back, so both must land on the SAME narrowed value. The driver hands in what GDScript itself
     * read after writing the same literals, so the expectation is the engine's answer and not a language's rounding.
     */
    fun kotlin_precision(npos: Vector2, nrot: Double): String {
        position = Vector2(0.1, 0.2)
        rotation = 0.1
        return "pos=" + (position == npos) +
            " rot=" + (rotation == nrot) +
            " narrowed=" + (position.x != 0.1)
    }
}
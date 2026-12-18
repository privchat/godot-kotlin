// B5c/#52 acceptance for the *source side*: default arguments and same-name arity overloads.
//
// Both shapes were refused until now, and neither refusal came from Godot:
//
//  * a default argument needs the *call site* to substitute the value, because `ScriptInstanceExtension::callp`
//    (core/object/script_language_extension.h:950-958) forwards the caller's `p_args/p_argcount` to this language
//    unchanged — the engine applies a default for a `MethodBind` (`core/object/method_bind.h:71`), never for a
//    script instance. So the generator reads the trailing run of literals, emits an `if (frame.hasArgument(i))`
//    branch per defaulted parameter, and publishes the same values as metadata;
//  * an overload set needs the *dispatch* to consult the argument count, because `ScriptClass` used to look a name
//    up and take the first entry. `resolve(name, count)` answers with the window the call falls in instead.
//
// What is exercised below is therefore the boundary of those two rules rather than a tour of Kotlin:
//
//  * `arity_default_sum` / `arity_let_sum` — one and two trailing defaults on a required first parameter;
//  * `arity_greet` / `arity_negative` — a declaration every parameter defaults, including a negative literal and
//    a `String` default whose *text* is a minus sign;
//  * `arity_mixed` — one of each accepted family (`Double`, `String`, `Boolean`) in a single list, which is what
//    proves the published metadata array is spaced per value rather than per type;
//  * `arity_over` — three same-name declarations at 0, 1 and 2 arguments, so the table holds three entries under
//    one name and the entry symbols carry their arity;
//  * `arity_window` — the pair a *default* creates rather than an explicit overload: `()` answers 0..0 and
//    `(a, b = 2)` answers 1..2, disjoint by arithmetic and therefore legal;
//  * `arity_plain` — no defaults at all, the control that keeps the untouched entry shape in this file.
//
// The negative half of the contract lives in `dev.py verify-generator`: a default in the middle of a list, an
// object/container/`StringName`/`Callable` default, a computed or interpolated default, a `@Signal` parameter
// default, two same-name declarations whose windows *overlap*, and two files naming one class are each a build
// refusal with a `file:line` message. `arity_probe.gd` measures only what has to happen once such a table runs.
package test.project

import godot.scripting.AABB
import godot.scripting.Basis
import godot.scripting.Callable
import godot.scripting.Color
import godot.scripting.Export
import godot.scripting.GodotObject
import godot.scripting.GodotScript
import godot.scripting.Node
import godot.scripting.NodePath
import godot.scripting.Plane
import godot.scripting.Projection
import godot.scripting.Quaternion
import godot.scripting.Rect2
import godot.scripting.Rect2i
import godot.scripting.RefCounted
import godot.scripting.StringName
import godot.scripting.Transform2D
import godot.scripting.Transform3D
import godot.scripting.Vector2
import godot.scripting.Vector2i
import godot.scripting.Vector3
import godot.scripting.Vector3i
import godot.scripting.Vector4
import godot.scripting.Vector4i

class ArityStore : GodotScript() {
    @Export var marks: Long = 0

    /** One trailing default: `arity_default_sum(3)` is 8, and the call arrives with `p_argcount` 1. */
    fun arity_default_sum(a: Long, b: Long = 5L): Long = a + b

    /** Two trailing defaults, so a call may arrive with 1, 2 or 3 arguments. */
    fun arity_let_sum(a: Long, b: Long = 5L, c: Long = 10L): Long = a + b + c

    /** Every parameter defaulted: the widest window this file has, and the one a no-argument call reaches. */
    fun arity_greet(prefix: String = "hi", suffix: String = "!"): String = "$prefix$suffix"

    /** A negative integer default plus a `String` default that is itself a minus sign. */
    fun arity_negative(step: Long = -2L, marker: String = "-", on: Boolean = false): String =
        "step=$step marker=$marker on=$on"

    /** One value per accepted default family, in one parameter list. */
    fun arity_mixed(scale: Double, label: String = "x", flag: Boolean = true): String =
        "scale=$scale label=$label flag=$flag"

    /** A FLOAT default beside an INT one: two different writers into two neighbouring slots of one published array. */
    fun arity_float(scale: Double = 1.5, step: Long = 2L): String = "scale=$scale step=$step"

    /** An explicit overload set: three entries, three arities, one name. */
    fun arity_over(): String = "over/0"

    fun arity_over(a: Long): String = "over/1/$a"

    fun arity_over(a: Long, b: Long): String = "over/2/$a/$b"

    /** A window pair made by a default rather than by three declarations: 0..0 and 1..2. */
    fun arity_window(): String = "window/0"

    fun arity_window(a: Long, b: Long = 2L): String = "window/$a/$b"

    /** The control: no default, no window, no overload — the entry shape every table already had. */
    fun arity_plain(x: Long): Long = x * 2L

    /** Reads a defaulted parameter back after an explicit `null`, which must *not* take the default. */
    fun arity_nil_probe(a: Long, b: Long = 1L): String = "arity_nil_probe/$a/$b"

    // P1-5 — standard Kotlin `vararg`. The engine forwards the caller's whole positional array (`callp` passes
    // `p_args/p_argcount` unchanged), so the generated entry collects every argument past the declared ones with the
    // element's own reader, and publishes the method as GDScript publishes a rest parameter: the declared list plus
    // `METHOD_FLAG_VARARG`. Group V of `arity_probe.gd` drives these.

    /** Only a vararg: answers every count from 0 up. */
    fun arity_only_vararg(vararg values: Long): Long = values.sum()

    /** A required parameter, then a vararg of text: answers 1.. and refuses 0 as too few. */
    fun arity_required_then_vararg(label: String, vararg words: String): String =
        label + ":" + words.joinToString(",")

    /** The two remaining element families, each in its own Kotlin primitive array. */
    fun arity_vararg_flags(vararg on: Boolean): String = on.joinToString(",")

    fun arity_vararg_scale(vararg xs: Double): Double = xs.sum()

    /**
     * A same-name pair that is legal because the windows are disjoint (`()` 0..0, `(a, b = 9, vararg rest)` 1..any),
     * and a default *before* the vararg: a one-argument call substitutes `b` and collects nothing.
     */
    fun arity_rest(): String = "rest/none"

    fun arity_rest(a: Long, b: Long = 9L, vararg rest: Long): String = "rest/$a/$b/${rest.joinToString(",")}"

    // P1-6 — nullable object parameters and returns. A NIL argument is the caller's `null`; a wrong class is still
    // refused. Group N of `arity_probe.gd` drives these.

    /** A required nullable `Node`: `null` and a live node both reach the body; a RefCounted is refused. */
    fun arity_maybe_node(n: Node?): String = if (n == null) "null" else "node"

    /** A nullable `RefCounted` with Kotlin's idiomatic `= null` default, published as a NIL default. */
    fun arity_maybe_ref(r: RefCounted? = null): String = if (r == null) "null" else "ref"

    /** An unclassed nullable object. */
    fun arity_maybe_object(o: GodotObject?): String = if (o == null) "null" else "object"

    /** A nullable return: the same object back, or NIL. */
    fun arity_echo_node(n: Node?): Node? = n

    fun kotlin_state(): String = "script=ArityStore marks=$marks plain=${arity_plain(3L)}"

    private var directTrace = ""

    fun arity_debug_named(first: Long, second: Long): Long = first * 10L + second

    fun arity_debug_nested(first: Long): Long = arity_debug_named(first, 4L)

    fun arity_debug_throwing(value: Long): Long =
        if (value < 0L) throw IllegalStateException("direct debugger fixture") else value

    private fun traceDirectArgument(mark: String, amount: Long): Long {
        directTrace += mark
        return amount
    }

    fun arity_debug_default_guard(value: Long = 1L): Long =
        if (value == 1L) throw IllegalStateException("direct debugger literal default") else value

    fun arity_debug_literal_defaults(): String {
        directTrace = ""
        val sum = arity_let_sum(c = traceDirectArgument("c", 6L),
            a = traceDirectArgument("a", 1L))
        val mixed = arity_mixed(scale = 1.5)
        val greet = arity_greet(suffix = "?")
        val foreign = ArityStore().arity_default_sum(1L)
        val caught = try {
            arity_debug_default_guard()
            false
        } catch (failure: IllegalStateException) {
            check(failure.message == "direct debugger literal default")
            true
        }
        return "$sum:$mixed:$greet:$foreign:$caught:$directTrace" // direct debug default resumed
    }

    fun arity_debug_direct(): String {
        directTrace = ""
        val elsewhere = ArityStore().arity_debug_named(9L, 8L)
        val defaulted = arity_default_sum(3L)
        val ordered = arity_debug_named(second = traceDirectArgument("b", 2L),
            first = traceDirectArgument("a", 1L)) // direct debug named result
        val nested = arity_debug_nested(5L) // direct debug nested call
        val caught = try {
            arity_debug_throwing(-1L) // direct debug throwing call
            false
        } catch (_: IllegalStateException) {
            true
        }
        val final = arity_debug_named(8L, 7L) // direct debug last call
        return "$ordered:$nested:$elsewhere:$defaulted:$caught:$final:$directTrace" // direct debug resumes
    }

    fun arity_debug_rest_mutate(step: Long = 10L, vararg live: Long): String {
        val before = live.sum() // engine rest before write
        if (live.isNotEmpty()) live[0] += step
        val after = live.sum() // engine rest after write
        return "$before/$after"
    }

    fun arity_debug_rest_widths(vararg xs: Short): String = xs.joinToString("/")
    fun arity_debug_rest_float(vararg xs: Float): String = xs.joinToString("/")
    fun arity_debug_rest_int(vararg xs: Int): String = xs.joinToString("/")
    fun arity_debug_rest_byte(vararg xs: Byte): String = xs.joinToString("/")
    fun arity_debug_rest_paths(vararg xs: NodePath): Long = xs.size.toLong()
    fun arity_debug_zero_defaults(number: Long = 0L, flag: Boolean = false, text: String = ""): String =
        "$number/$flag/$text"
    fun arity_debug_nullable_default(node: Node? = null): Boolean = node == null

    fun arity_debug_fixed_live(weight: Float, label: String): String {
        val amount = weight.toLong() // engine fixed stabilized
        return "$amount:$label" // engine fixed returns
    }

    fun arity_debug_fixed_name(name: StringName): String = name.text

    fun arity_debug_rest_names(vararg xs: StringName): Long = xs.size.toLong()
    fun arity_debug_rest_unsupported(vararg xs: Callable): Long = xs.size.toLong()

    fun arity_debug_rest_vector2(vararg xs: Vector2): Long = xs.size.toLong()
    fun arity_debug_rest_vector2i(vararg xs: Vector2i): Long = xs.size.toLong()
    fun arity_debug_rest_rect2(vararg xs: Rect2): Long = xs.size.toLong()
    fun arity_debug_rest_rect2i(vararg xs: Rect2i): Long = xs.size.toLong()
    fun arity_debug_rest_vector3(vararg xs: Vector3): Long = xs.size.toLong()
    fun arity_debug_rest_vector3i(vararg xs: Vector3i): Long = xs.size.toLong()
    fun arity_debug_rest_transform2d(vararg xs: Transform2D): Long = xs.size.toLong()
    fun arity_debug_rest_vector4(vararg xs: Vector4): Long = xs.size.toLong()
    fun arity_debug_rest_vector4i(vararg xs: Vector4i): Long = xs.size.toLong()
    fun arity_debug_rest_plane(vararg xs: Plane): Long = xs.size.toLong()
    fun arity_debug_rest_quaternion(vararg xs: Quaternion): Long = xs.size.toLong()
    fun arity_debug_rest_aabb(vararg xs: AABB): Long = xs.size.toLong()
    fun arity_debug_rest_basis(vararg xs: Basis): Long = xs.size.toLong()
    fun arity_debug_rest_transform3d(vararg xs: Transform3D): Long = xs.size.toLong()
    fun arity_debug_rest_projection(vararg xs: Projection): Long = xs.size.toLong()
    fun arity_debug_rest_color(vararg xs: Color): Long = xs.size.toLong()

    fun arity_debug_rest_vector_body(vararg xs: Vector2): String {
        val first = xs[0].x // engine typed rest authored before
        (xs as Array<Vector2>)[0] = Vector2(first + 10.0, xs[0].y)
        return "$first:${xs[0].x}" // engine typed rest authored after
    }

    fun arity_debug_rest_collection_longs(vararg xs: List<Long>): Long = xs.sumOf { it.sum() }
    fun arity_debug_rest_collection_maps(vararg xs: Map<String, Long?>): Long = xs.sumOf { it.size }.toLong()
    fun arity_debug_rest_collection_vectors(vararg xs: List<Vector2>): Long = xs.sumOf { it.size }.toLong()
    fun arity_debug_rest_collection_colors(vararg xs: Map<String, Color>): Long = xs.sumOf { it.size }.toLong()
    fun arity_debug_rest_collection_names(vararg xs: List<StringName>): Long = xs.sumOf { it.size }.toLong()
    fun arity_debug_rest_collection_borrows(vararg xs: List<Callable>): Long = xs.sumOf { it.size }.toLong()

    fun arity_debug_rest_collection_body(vararg groups: List<Long>): String {
        val before = groups[0].sum() // debugger rest nested before
        (groups as Array<List<Long>>)[0] = arrayListOf(17L, 19L)
        return "$before:${groups[0].sum()}" // debugger rest nested after
    }

    fun arity_debug_rest_collection_custom(vararg groups: List<Long>): Long {
        var touches = 0L
        (groups as Array<List<Long>>)[0] = object : AbstractList<Long>() {
            override val size: Int get() {
                touches++
                return 0
            }

            override fun get(index: Int): Long {
                touches++
                return index.toLong()
            }
        }
        return touches // debugger rest custom storage
    }

    fun arity_debug_inspect_opaque(): String {
        var formatCalls = 0L
        val label = DebugOpaqueLabel { formatCalls++ }
        val throwing = DebugThrowingOpaque()
        val choice = DebugOpaqueChoice.READY
        val anonymous = object {
            override fun toString(): String = error("debugger formatted an anonymous value")
        }
        val tuple = Pair(7L, "typed")
        val callback = { formatCalls }
        val rendered = label.toString() // inspect opaque before explicit author formatting
        return "$formatCalls:$rendered:${tuple.first}:${callback()}" // inspect opaque after explicit author formatting
    }

    fun arity_debug_fixed_list_body(rows: List<Long>): String {
        val before = rows.sum() // fixed collection before list update
        (rows as MutableList<Long>)[0] = 17L
        return "$before:${rows.sum()}" // fixed collection after list update
    }

    fun arity_debug_fixed_map_body(rows: Map<String, Long?>): String {
        val before = rows["a"] ?: 0L // fixed collection before map update
        (rows as MutableMap<String, Long?>)["b"] = before + 10L
        return "$before:${rows["b"]}" // fixed collection after map update
    }

    fun arity_debug_fixed_name_list(rows: List<StringName>): String = rows.joinToString("/") { it.text }

    fun arity_bits_vector2(vararg xs: Vector2): String = xs.joinToString("/") { v ->
        "${v.x.toFloat().toRawBits()}/${v.y.toFloat().toRawBits()}"
    }
    fun arity_bits_vector3(vararg xs: Vector3): String = xs.joinToString("/") { v ->
        "${v.x.toFloat().toRawBits()}/${v.y.toFloat().toRawBits()}/${v.z.toFloat().toRawBits()}"
    }
    fun arity_bits_vector4(vararg xs: Vector4): String = xs.joinToString("/") { v ->
        "${v.x.toFloat().toRawBits()}/${v.y.toFloat().toRawBits()}/${v.z.toFloat().toRawBits()}/${v.w.toFloat().toRawBits()}"
    }
    fun arity_bits_color(vararg xs: Color): String = xs.joinToString("/") { v ->
        "${v.r.toFloat().toRawBits()}/${v.g.toFloat().toRawBits()}/${v.b.toFloat().toRawBits()}/${v.a.toFloat().toRawBits()}"
    }
}


private class DebugOpaqueLabel(private val format: () -> Unit) {
    override fun toString(): String {
        format()
        return "explicit label"
    }
}

private class DebugThrowingOpaque {
    override fun toString(): String = error("debugger formatted an opaque value")
}

private enum class DebugOpaqueChoice {
    READY;

    override fun toString(): String = error("debugger formatted an enum")
}

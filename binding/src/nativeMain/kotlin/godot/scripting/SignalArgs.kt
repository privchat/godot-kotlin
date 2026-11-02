package godot.scripting

import godot.binding.KotlinScriptType
import godot.binding.SArg
import godot.binding.unwrapNode
import godot.binding.unwrapNode2D
import godot.binding.unwrapRefCounted

/**
 * The arguments of one signal emission, as a connected Kotlin handler sees them.
 *
 * A connection is made by *name* (`Godot.connectArgs(target, "body_entered", …)`), so unlike
 * [GodotScript.emitSignal] — which takes a `KFunctionN` reference to the declaration and is type-checked by the
 * Kotlin compiler — there is no compile-time arity check on this side. This type is the runtime one: it holds the
 * snapshot the boundary read before the handler ran, and each getter refuses the shapes it cannot name.
 *
 * The values are **snapshots**, so they stay valid after the emitting call returns and after this handler
 * returns; an object argument is an instance id, re-validated by the wrapper it is read into. A `Node`/`Node2D`
 * wrapper is still a borrow in the documented sense (§5ter): the engine may free the node before the handler's
 * *next* call, and the wrapper answers "no longer alive" rather than touching memory.
 *
 * A refusal is an exception, which the closure boundary catches: the handler call ends, the process does not,
 * and `sig_arg_refused` counts it. That is deliberate — a wrong-shaped read is a bug in the handler, and the
 * alternative (a silent zero) would hide it.
 */
class SignalArgs internal constructor(internal val values: List<SArg>) {
    /** How many arguments the emitter passed. Not the arity the handler expects, which nothing here can know. */
    val size: Int get() = values.size

    /** Whether [index] is the engine's NIL — including an object argument whose object died before this read. */
    fun isNil(index: Int): Boolean = values.getOrNull(index) is SArg.Nil

    /** The Variant kind at [index]: `INT`, `FLOAT`, `BOOL`, `STRING`, `OBJECT`, `NIL`, or the name of a type this channel cannot read. */
    fun kind(index: Int): String {
        val argument = values.getOrNull(index) ?: return refused(index, "any value", null)
        return argument.kind()
    }

    /** An `INT` argument. A `FLOAT` is *not* narrowed to it — reading `0.5` as `0` would be a silent truncation. */
    fun long(index: Int): Long {
        val argument = values.getOrNull(index)
        return if (argument is SArg.Number) argument.value else refused(index, "INT", argument)
    }

    /** A `FLOAT` argument, and an `INT` widened — the same controlled coercion §0.4 第 7 条 allows at a method parameter. */
    fun double(index: Int): Double {
        val argument = values.getOrNull(index)
        return when (argument) {
            is SArg.Decimal -> argument.value
            is SArg.Number -> argument.value.toDouble()
            else -> refused(index, "FLOAT", argument)
        }
    }

    fun boolean(index: Int): Boolean {
        val argument = values.getOrNull(index)
        return if (argument is SArg.Flag) argument.value else refused(index, "BOOL", argument)
    }

    /** A `STRING` argument; a `StringName` arrives as text, which is the only spelling a script can declare. */
    fun string(index: Int): String {
        val argument = values.getOrNull(index)
        return if (argument is SArg.Text) argument.value else refused(index, "STRING", argument)
    }

    /** Any engine `Node` at [index], wrapped by id. */
    fun node(index: Int): Node =
        values.getOrNull(index)?.unwrapNode() ?: refused(index, "OBJECT:Node", values.getOrNull(index))

    /** A `Node2D` argument; a 3D node, a `Resource`, or a plain `Node` that is not a `Node2D` refuses. */
    fun node2D(index: Int): Node2D =
        values.getOrNull(index)?.unwrapNode2D() ?: refused(index, "OBJECT:Node2D", values.getOrNull(index))

    /** A reference-counted argument (`Resource`, and anything else deriving from `RefCounted`). */
    fun refCounted(index: Int): RefCounted =
        values.getOrNull(index)?.unwrapRefCounted() ?: refused(index, "OBJECT:RefCounted", values.getOrNull(index))

    override fun toString(): String = "SignalArgs(${values.joinToString(", ") { it.kind() }})"

    private fun refused(index: Int, expected: String, actual: SArg?): Nothing {
        KotlinScriptType.count("sig_arg_refused")
        val found = if (actual == null) "out of range (the emission had ${values.size} argument(s))" else actual.kind()
        error("signal argument $index is $found, not $expected")
    }
}

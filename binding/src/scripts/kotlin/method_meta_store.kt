// P5-315 — matrix 2.5 (overloads) + 2.6 (default arguments / vararg) parity, the source side.
//
// The C# reference (parity/csharp-reference/scripts/MethodMetaStore.cs) declares the same shapes with genuine C#
// overloads, a default-valued parameter and a `params` array. The shared driver method_meta_probe.gd reads the
// engine's real method-metadata path (Script.get_script_method_list / Object.get_method_list / Callable
// .get_argument_count) and makes real calls, in BOTH the Kotlin project and the official .NET reference project.
//
// What is shared with C# (asserted in the driver): one name published at three disjoint arity windows and dispatched
// by argument count; a default-free control entry; the INT argument type; the name-keyed arity channel answering one
// entry; and a call that supplies every argument. What differs (printed as data, never asserted as a shared pass):
// C# publishes no default_arguments and its trampoline requires the exact argument count, so an omitted argument is
// not substituted at the Godot boundary (ScriptMethodsGenerator.cs:285/356 defaultArguments:null, :469-476 exact
// count); and C# has no METHOD_FLAG_VARARG, so `params` is a single array argument rather than a collected rest list.
package test.project

import godot.scripting.Node2D

class MethodMetaStore : Node2D() {
    fun kotlin_state(): String = "script=MethodMetaStore"

    /** 2.5 — one name, three entries at 0, 1 and 2 arguments; dispatch consults the count, not the name alone. */
    fun kotlin_over(): String = "over/0"

    fun kotlin_over(a: Long): String = "over/1/$a"

    fun kotlin_over(a: Long, b: Long): String = "over/2/$a/$b"

    /** 2.6 — a trailing literal default: the call site substitutes it and the metadata publishes it. */
    fun kotlin_default(a: Long, b: Long = 5L): Long = a + b

    /** 2.6 — a vararg: published as the declared list without the rest parameter, plus METHOD_FLAG_VARARG. */
    fun kotlin_vararg(vararg xs: Long): Long = xs.sum()

    /** The control: no default, no overload, no vararg — the entry shape every table already had. */
    fun kotlin_plain(x: Long): Long = x * 2L
}
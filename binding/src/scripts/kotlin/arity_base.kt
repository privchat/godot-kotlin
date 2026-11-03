// B5c/#52: the *root* of a default-argument inheritance chain.
//
// `arity_probe.gd` mounts `ArityChild` and calls members it never declared, so the two halves of a defaulted
// method have to survive the merge together:
//
//  * the **metadata** half — the published `default_args` array — belongs to the entry the leaf's table lists;
//  * the **call-site** half — the `if (frame.hasArgument(i))` branch the generator emits — has to sit in the leaf's
//    generated entry, because the leaf's entry is the one the engine reaches.
//
// `base_sum` is `open` so the leaf can replace its body, and the leaf's `override` declares its parameters
// *without* `=` — Kotlin forbids a default on an override and inherits the base's, which is the rule
// `carryInheritedDefaults` implements. `base_pair` is final and answers 0..0 on its own, which is what makes the
// leaf's one-argument `base_pair` a legal overload rather than a collision: two windows that no single call count
// reaches. `base_all_defaults` is inherited untouched, with every parameter defaulted.
package test.project

import godot.scripting.Export
import godot.scripting.GodotScript

open class ArityBase : GodotScript() {
    @Export var seeds: Long = 0

    /** Overridden below, but the `b = 7` stays: the leaf answers 1..2 because this line says so. */
    open fun base_sum(a: Long, b: Long = 7L): Long = a + b

    /** Final, and the leaf's `base_pair(a)` is a different arity — the disjoint-window overload across two files. */
    fun base_pair(): String = "pair/base/0"

    fun base_all_defaults(step: Long = 3L, label: String = "base", loud: Boolean = false): String =
        "$step/$label/${if (loud) "loud" else "quiet"}"

    fun base_omitted(): Long = base_sum(1L) + base_sum(1L, 2L)

    open fun kotlin_state(): String =
        "script=ArityBase seeds=$seeds sum=${base_sum(1L)} all=${base_all_defaults()} omitted=${base_omitted()}"
}

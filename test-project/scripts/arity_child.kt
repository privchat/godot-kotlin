// B5c/#52: the leaf of the default-argument chain — the class whose table has to answer a short call the way its
// base's declaration says, without declaring the value again.
//
// Three shapes, each one a merge rule made visible at a call site:
//
//  * `base_sum` is an `override` with **no** defaults written here. Kotlin inherits the base's `b = 7`, so a call
//    with one argument still reaches a two-parameter window; `carryInheritedDefaults` moves that value onto this
//    entry, and the generated branch substitutes it before calling *this* body. `+1L` is the proof the leaf ran.
//  * `base_pair` is declared only here, at arity 1, beside the base's final arity-0 entry. The merged table lists
//    both, so `base_pair()` and `base_pair(4)` reach different bodies of different files.
//  * `child_win` defaults locally, which is the control: nothing inherited, the same window arithmetic.
package test.project

import godot.scripting.Export

class ArityChild : ArityBase() {
    @Export var leaves: Long = 0

    /** No `=` on either parameter — Kotlin's rule, and the reason the base's default has to travel. */
    override fun base_sum(a: Long, b: Long): Long = a + b + 1L

    fun base_pair(a: Long): String = "pair/child/1/$a"

    fun child_win(a: Long, label: String = "win"): String = "$label/$a"

    fun child_call(a: Long, b: Long = 100L): Long = base_sum(a, b)

    override fun kotlin_state(): String =
        "script=ArityChild ${super.kotlin_state()} leaves=$leaves " +
            "pair=${base_pair()} pair1=${base_pair(4L)} win=${child_win(2L)} call=${child_call(1L)}"
}

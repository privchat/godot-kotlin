// User script compiled by Kotlin/Native and read by the build-time table generator.
//
// The middle of the #50 chain: it must be `open` for `ChainChild` to derive from it, and it is the case that makes
// nearest-first ordering non-trivial — the leaf's table gets `greet` and `kotlin_state` from **here**, not from
// `ChainBase`, and gets `base_only`/`tier`/`tag`/`target`/`allies`/`chain_pinged` from the *grandparent* because
// this file does not declare them at all.
package test.project

import godot.scripting.Export

open class ChainMiddle : ChainBase() {
    @Export var note: String = "middle"

    /** Replaced again below, so this one stays `open`. */
    override open fun greet(): String = "middle"

    fun middle_only(): String = "middle-only"

    open fun describe(leaf: Long): String = "middle:$leaf"

    /** Open so the leaf can replace it too — three bodies deep, each one naming itself and then calling `super`. */
    override open fun kotlin_state(): String = "script=ChainMiddle ${super.kotlin_state()} note=$note hits=$hits"
}

// User script compiled by Kotlin/Native and read by the build-time table generator.
//
// The leaf of the #50 chain, and the class whose table has to look like it declared everything itself: the engine
// reads one flat list of methods, signals and exported properties off this node, and `get_script_method_list()`
// cannot tell a merged entry from a declared one. Every name this file declares is an `override` of something above
// it, so the merge keeps *this* body for `greet`/`describe`/`kotlin_state` and adds the rest: `middle_only` and
// `note` from the middle, `base_only`/`base_tagged`/`tier`/`tag`/`target`/`allies`/`chain_pinged` from the root —
// next to `extra` and `child_method`.
package test.project

import godot.scripting.Export

class ChainChild : ChainMiddle() {
    @Export var extra: Long = 0

    /** Final: the leaf replaces the middle's `open` answer and the base's behind it. */
    override fun greet(): String = "child"

    override fun describe(leaf: Long): String = "child:${leaf * 2L}"

    /** Calls two inherited members, one of which the leaf itself replaced. */
    fun child_method(name: String): String = "$name/${greet()}/${describe(3L)}"

    override fun kotlin_state(): String = "script=ChainChild ${super.kotlin_state()} extra=$extra"
}

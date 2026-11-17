// Matrix 1.5 (P5-347c) — the *declared-but-unequal* half of the walk: `_get_child_by_name` with the name right and the
// parameter list wrong.
//
// The engine's ask is a fixed shape: `GDVIRTUAL1RC(Ref<AnimationNode>, _get_child_by_name, StringName)`
// (scene/animation/animation_tree.h:194) bound with one argument name (`GDVIRTUAL_BIND(_get_child_by_name, "name")`,
// animation_tree.cpp:580), and the generated body (core/object/make_virtuals.py:125-133 builds `Variant vargs[1]` for
// argcount 1) therefore calls the script instance with exactly `argumentCount == 1`. A Kotlin declaration that takes nothing
// is a table entry that cannot accept that call, and our lookup answers it as an arity question rather than a name question:
// `instance.scriptClass.resolve(method, frame.argumentCount)` returns `ArityAnswer.OutOfWindow` (binding/src/nativeMain/kotlin/
// godot/binding/KotlinScript.kt:1859-1861), whose too-many arm is `frame.wrongArgumentCount(answer.max, tooMany = true)`
// (:1900-1905 → KotlinScriptMethods.kt:2320-2329).
//
// The three things this cell is the only way to see:
//  * **a name is found before an arity is checked.** The window is part of the lookup (the comment at :1856-1858), so this
//    call moves neither `table_hits` nor `table_miss`, and `miss_names` gains no `_get_child_by_name` entry — an operator
//    reading only the histogram would conclude nobody asked. The refusal is attributed solely by `err_too_many` and
//    `dispatch_error`.
//  * **the argument is never read.** `wrongArgumentCount` answers before a body runs, so `arg_reads` does not move and
//    `names=` stays empty: the asked `StringName` is discarded unread, exactly as if the walk had not happened. This is what
//    makes "declared with the wrong arity" and "not declared" identical in *Kotlin-visible* state (`bnw=0 names=`) and
//    different only in ledger kind (`err_too_many+1` vs `table_miss+1` + `err_invalid_method+1`).
//  * **the engine cannot tell either.** `make_virtuals.py:6-9` keeps only `ce.error == CALL_OK`, and
//    `AnimationNode::get_child_by_name` ignores the boolean the generated call returns, so `find_node_by_path`
//    (animation_tree.cpp:461-470) gets the same empty `Ref` as everywhere else in this probe family and stops at the same
//    hop. Two different refusals, one engine behaviour — the ledger is the only instrument that separates them.
// The quiet family is answered as in kotlin_animation_node_walk.kt, so that the window around the drive still holds nothing
// but the virtual under test.
package test.project

import godot.api.AnimationNode
import godot.scripting.AnimationNodeChildren
import godot.scripting.AnimationNodeParameters
import godot.scripting.StringName

class KotlinAnimationNodeWalkArity : AnimationNode() {
    var nameCalls = 0L
    var procCalls = 0L
    var listCalls = 0L
    var childCalls = 0L
    var filterCalls = 0L

    // Right name, wrong window: the engine arrives with one argument and this accepts zero. The body is real — it just
    // never runs, which is what `bnw=0` after an ask is there to prove.
    fun _get_child_by_name(): AnimationNode? {
        nameCalls++
        return this
    }

    fun _get_parameter_list(): AnimationNodeParameters {
        listCalls++
        return AnimationNodeParameters(emptyList())
    }

    fun _get_parameter_default_value(parameter: StringName): Any? = null

    fun _is_parameter_read_only(parameter: StringName): Boolean = false

    fun _has_filter(): Boolean {
        filterCalls++
        return false
    }

    fun _get_child_nodes(): AnimationNodeChildren {
        childCalls++
        return AnimationNodeChildren(emptyList())
    }

    fun _process(time: Double, seek: Boolean, isExternalSeeking: Boolean, testOnly: Boolean): Double {
        procCalls++
        return 0.0
    }

    // `bnw` is `nameCalls`, and it must read 0 after every drive in this cell: a non-zero value means the arity refusal did
    // not happen and the body ran, which would make each ledger expectation in the cell wrong at once rather than silently
    // half-true.
    fun kotlin_state(): String = kotlin_by_name_state()

    fun kotlin_by_name_state(): String =
        "script=KotlinAnimationNodeWalkArity bnw=$nameCalls names= mode=- keys=- proc=$procCalls " +
            "gl=$listCalls gc=$childCalls gf=$filterCalls"
}

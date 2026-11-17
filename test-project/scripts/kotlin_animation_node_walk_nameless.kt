// Matrix 1.5 (P5-347c) — the *unaskable* half of the walk: a script node that declares no `_get_child_by_name` at all.
//
// `AnimationNode::get_child_by_name` (scene/animation/animation_tree.cpp:455-459) is a bare `GDVIRTUAL_CALL(_get_child_by_name,
// p_name, ret)` over an empty `Ref`, and the generated call body (core/object/make_virtuals.py:1-10, `script_call`) reaches a
// script instance with **no `has_method` guard** — `callp(_gdvirtual_##$VARNAME##_sn, ...)` is issued unconditionally and the
// only test afterwards is `ce.error == CALL_OK`. So declaring the virtual is not what makes the engine ask: the engine asks
// whenever a script instance exists, and an answer is only what the call happens to return. Two consequences this class is
// the negative control for:
//  * **the key is the underscore spelling.** `static const StringName ..._sn = StringName(#m_name, true)` uses `m_name` =
//    `_get_child_by_name`, so a *user* method called `get_child_by_name` — the Godot 3 name, and the shape a migration
//    leaves behind — is never the body the walk finds. `get_child_by_name` is not `bind_method`-ed anywhere in the engine,
//    so nothing in ClassDB claims the name either: the decoy below stays a plain user method, reachable only when the driver
//    calls it by hand. That call is what separates "the miss is about the name" from "this object answers nothing": the same
//    instance can dispatch `get_child_by_name` (a `table_hit`) while the engine's ask for `_get_child_by_name` is a
//    `table_miss`, and the two differ only in one underscore.
//  * **the miss is silent in the engine and loud in the ledger.** `make_virtuals.py` discards the CallError (`return false`),
//    so `find_node_by_path` (animation_tree.cpp:461-470) sees the same empty `Ref` it sees from a script that answered null —
//    the walk stops at the same hop, the request fails in the same place. The only evidence that the two runs were different
//    runs is our own dispatch: `ArityAnswer.Absent` → `table_miss+1` + `noteMissName` + `invalidMethod`
//    (binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt:1908-1912, KotlinScriptMethods.kt:2308-2317). No `arg_reads`,
//    because no argument is read: the asked name never reaches Kotlin code, which is why `names=` below stays empty while
//    `bnw=0`.
// The quiet family is answered here too (see kotlin_animation_node_walk.kt for why an active mixer asks it): a cell that
// failed because the tree never ran must be distinguishable from one that failed because the answer was wrong, and `gl`/`gc`/
// `gf`/`proc` are the witnesses that it ran.
package test.project

import godot.api.AnimationNode
import godot.scripting.AnimationNodeChildren
import godot.scripting.AnimationNodeParameters
import godot.scripting.StringName

class KotlinAnimationNodeWalkNameless : AnimationNode() {
    var decoyCalls = 0L
    var procCalls = 0L
    var listCalls = 0L
    var childCalls = 0L
    var filterCalls = 0L

    // The Godot 3 spelling, kept as a real callable: `_get_child_by_name` is the lookup key, this is not.
    fun get_child_by_name(name: StringName): AnimationNode? {
        decoyCalls++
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

    // `bnw` is the literal 0 and `names` the empty list, by construction: this class declares nothing the walk asks for,
    // so no ask can move them. `decoys` moves only from the driver's own hand call, never from an engine call site.
    fun kotlin_state(): String = kotlin_by_name_state()

    fun kotlin_by_name_state(): String =
        "script=KotlinAnimationNodeWalkNameless bnw=0 names= mode=- keys=- proc=$procCalls " +
            "gl=$listCalls gc=$childCalls gf=$filterCalls decoys=$decoyCalls"
}

// Matrix 1.5 (P5-347c) — `AnimationNode._get_child_by_name`, the fifth virtual of the AnimationNode family and the only
// one whose caller walks: `AnimationNode::get_child_by_name`
// ([:455-459](file:///Users/brian/projects/MMORPG/godot/scene/animation/animation_tree.cpp#L455)) answers a
// `Ref<AnimationNode>` through `GDVIRTUAL1RC` (scene/animation/animation_tree.h:194, bound at :580 under the single name
// `name`) and has **no engine fallback** — unlike `_get_parameter_list`/`_get_child_nodes`, whose C++ virtuals build a
// list of their own when the script says nothing, this one returns an empty `Ref` — and
// `AnimationNode::find_node_by_path` (:461-470) calls it once per `/`-separated component of a request path, starting
// from the object it is called on and taking the first failed call (:464-466) as "this path has no more levels".
// So the answer is not read for its value by anything in product: `find_node_by_path` is not `bind_method`-ed, and the
// editor-only `AnimationTree::get_animation_node_by_path` (animation_tree.h:539-557) is `#if TOOLS_ENABLED` *and*
// header-inline, so no script can reach it either. What an answer *does* change is the receiver of the next hop — which
// is exactly what the driver reads (`names=` per node, across two nodes).
// This fixture is the answered half of that route, and it is built for a live state machine rather than for the hub:
// the only product caller of the walk is `AnimationNodeStateMachinePlayback::_validate_path`
// (scene/animation/animation_node_state_machine.cpp:531-546), reached from `::process`'s request block at :767 (a
// `start()` request) and :784 (a `travel()` request). That caller has two consequences this class is shaped around:
//  * **hop 1 never asks.** The walk's first receiver is the state machine itself, and `AnimationNodeStateMachine`
//    overrides `get_child_by_name` (animation_node_state_machine.cpp:1666-1668) as `return get_node(p_name)` without
//    chaining — as do `AnimationNodeBlendTree` (:1780), `AnimationNodeBlendSpace1D`
//    (scene/animation/animation_blend_space_1d.cpp:57) and `AnimationNodeBlendSpace2D`
//    (scene/animation/animation_blend_space_2d.cpp:838). So the level-0 name of every request is answered in C++, and an
//    ask needs hop >= 2, i.e. a request of at least two components whose level-0 state *is* this scripted node.
//  * **the mixer asks everything else here.** An active tree processes the current state's node (:352 asks `_process`),
//    rebuilds the hub's parameter map (`_get_parameter_list` :46, `_get_child_nodes` :98, `_is_parameter_read_only` :73,
//    `_get_parameter_default_value` :67) and asks `_has_filter` (:408) while blending. This class therefore answers the
//    whole family, quietly and with an empty table: the ledger window around a drive then holds only the one virtual
//    under test. `proc=` is a witness that the node really was blended, not an expectation.
// `kotlin_answers` is `{asked name -> instance id of the answer}`, and mode is the second knob:
//  * 0 — answer the table entry by name (`null` when the name is not there: a script may be asked a name it never
//    promised, and `find_node_by_path` treats that as the end of the path);
//  * 1 — run and say nobody even when the name is in the table, which is the answer that reads identical to a refusal
//    in the *engine* state (`an empty Ref`) and different in the ledger (this call is a table hit, a missing name is a
//    `table_miss` + `err_invalid_method`);
//  * 2 — ignore the asked name and answer the first entry: the walk hands over a `StringName`, and only the script's
//    own lookup decides which child that name selects;
//  * 3 — answer `this`, which makes the next hop ask *this same node* again. `AnimationNode::find_node_by_path`'s
//    `ret = ret->get_child_by_name(...)` (:464) is a loop over the answer, so this is the shape that shows the answer is
//    consumed as a receiver and not merely as a non-null check.
// An id of 0, a dead id, or the id of something that is not an `AnimationNode` all cross as they are: the writer is
// `returnGodotObject` (binding/src/nativeMain/kotlin/godot/binding/KotlinScriptMethods.kt:1520), which resolves the id
// through `NodeAccess.pointerOrNull` and never class-tests it, so a dead or zero id answers NIL and a live wrong-class
// object answers an OBJECT Variant the *engine* then drops — `Variant::get_validated_object` (core/variant/variant.cpp
// :2075-2081) yields the object and `Object::cast_to<AnimationNode>` (core/object/ref_counted.h:156-164) yields the null
// `Ref`. No counter moves in either case, which is why the driver reads these cells as ask counts.
package test.project

import godot.api.AnimationNode
import godot.scripting.AnimationNodeChildren
import godot.scripting.AnimationNodeParameters
import godot.scripting.StringName

class KotlinAnimationNodeWalk : AnimationNode() {
    var nameCalls = 0L
    var procCalls = 0L
    var listCalls = 0L
    var childCalls = 0L
    var filterCalls = 0L
    private var asked = mutableListOf<String>()
    private var answers = LinkedHashMap<String, Long>()
    private var mode = 0L

    fun kotlin_answer_mode(value: Long) {
        mode = value
    }

    fun kotlin_answers(entries: Map<String, Long>) {
        answers = LinkedHashMap(entries)
    }

    fun _get_child_by_name(name: StringName): AnimationNode? {
        nameCalls++
        asked.add(name.text)
        if (mode == 3L) {
            return this
        }
        if (mode == 1L) {
            return null
        }
        val id = if (mode == 2L) answers.values.firstOrNull() else answers[name.text]
        return if (id == null) null else AnimationNode.wrap(id)
    }

    // The quiet family: everything an active mixer asks of a blended node, answered so that it contributes nothing.
    // The three counters are witnesses, not expectations — the driver asserts only that they are > 0, because how many
    // passes one `AnimationTree.advance()` makes over the current state is engine-internal and not derivable here.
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

    // Each asked name is quoted, so `names=''` (asked once with the empty name) is not the same token as `names=`
    // (never asked). The list carries no spaces, which is what lets the driver read it as one space-separated token.
    fun kotlin_state(): String = kotlin_by_name_state()

    fun kotlin_by_name_state(): String =
        "script=KotlinAnimationNodeWalk bnw=$nameCalls names=${asked.joinToString(";") { "'$it'" }} " +
            "mode=$mode keys=${answers.keys.joinToString(";") { "'$it'" }} proc=$procCalls " +
            "gl=$listCalls gc=$childCalls gf=$filterCalls"
}

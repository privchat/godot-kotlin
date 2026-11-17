// Matrix 1.5 (P5-347a, P5-347b) — the name-negative twin. It answers the three questions the AnimationNode virtuals
// answer (a default for a named parameter, whether a named parameter is read-only, whether the node has a filter), with
// the same shapes, under names the hub never calls:
//  * `is_parameter_read_only` reaches its virtual at scene/animation/animation_tree.cpp:73 through `GDVIRTUAL_CALL`,
//    which looks the method up **by name** — a `read_only_for(parameter)` that answers `true` for everything is inert;
//  * `has_filter` (:406-410) likewise, and its consumer `_validate_property` (:449-453) is what hides `filter_enabled`
//    and `filters`, so `filter=0_0` on this twin while `filter_enabled_for()` below returns `true` is the whole proof
//    that this virtual routes by name and not by shape;
//  * `get_parameter_default_value` (:67) is the same story.
// `_get_parameter_list` and `_get_child_nodes` have no renamed carriers here on purpose. They are the two members of the
// family whose value is a type of this binding (`godot.scripting.AnimationNodeParameters`,
// `godot.scripting.AnimationNodeChildren`), and both types are return-only — no reader is mounted for either, because
// nothing in the engine hands a script an array or a dictionary of these records (`get_child_nodes` is not even
// `bind_method`-ed: the only `_get_child_nodes` in `_bind_methods` is the `GDVIRTUAL_BIND` at :578) — so a method that
// carried either type under another name would be a spelling the generator has to refuse
// (binding/script-tables.gradle.kts, the P5-347a and P5-347b rules).
// What this twin does instead is answer *nothing*: the hub then has no script-named parameters at all, the three timing
// parameters the engine appends itself (:54-56) are all that is left, and `AnimationNode::get_child_nodes` (:96-105)
// takes the failed call at :98 as "this node has no children" — so nothing below it ever gets a base path. Comparing
// that against the answered twin is the baseline every other cell in either probe is read against.
package test.project

import godot.api.AnimationNode
import godot.scripting.StringName

class KotlinCustomAnimationNodeUnbound : AnimationNode() {
    var decoyCalls = 0L

    fun default_value_for(parameter: StringName): Any? {
        decoyCalls++
        return if (parameter.text == "gain") 0.99 else 123L
    }

    fun read_only_for(parameter: StringName): Boolean {
        decoyCalls++
        return true
    }

    fun filter_enabled_for(): Boolean {
        decoyCalls++
        return true
    }

    fun kotlin_state(): String = "script=KotlinCustomAnimationNodeUnbound list=0 def=0 ro=0 hf=0 defs= ros=" +
        "decoys=$decoyCalls"

    // Nothing increments `cn` here, because nothing calls the virtual this class does not implement — which is the
    // point the answered twin's `cn=1` is read against.
    fun kotlin_children_state(): String = "script=KotlinCustomAnimationNodeUnbound cn=0 kids= decoys=$decoyCalls"
}

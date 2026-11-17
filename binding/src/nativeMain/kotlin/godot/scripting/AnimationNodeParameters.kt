package godot.scripting

/**
 * The property records `AnimationNode._get_parameter_list` hands back (scene/animation/animation_tree.h:193).
 *
 * Six fields because six keys is what the engine reads. `AnimationNode::get_parameter_list`
 * ([scene/animation/animation_tree.cpp:43-57](file:///Users/brian/projects/MMORPG/godot/scene/animation/animation_tree.cpp#L43))
 * walks the answered `Array`, and each element goes through `PropertyInfo::from_dict`
 * ([core/object/property_info.cpp:47-75](file:///Users/brian/projects/MMORPG/godot/core/object/property_info.cpp#L47)),
 * which looks at `type`, `name`, `class_name`, `hint`, `hint_string` and `usage` and nothing else. There is no
 * `default_value` field on purpose, which is the difference from `AudioStreamParameters`: the AudioStream reader wants
 * the default inside the record, while an AnimationNode asks for it through its own virtual
 * (`_get_parameter_default_value`, animation_tree.cpp:59-69). A key the hub's reader ignores would only make a script
 * look as if it had set a default it never did — and the hub would then never ask the virtual that owns it.
 *
 * Every refusal here is the engine's, not a preference:
 *  * an empty name keys the parameter at its parent's own base path, because the hub's map key is the base path with
 *    the name appended (animation_tree.cpp:843) and the base path already ends in `/`;
 *  * a name containing `/` turns one parameter into two path segments, which is how the same map is read back by path;
 *  * a duplicated name inserts once but is pushed into `properties` twice (:845-853), so the Inspector lists a path
 *    whose stored default belongs to the other record;
 *  * an out-of-range `type` is an unchecked cast — `Variant::Type(int(p_dict["type"]))` (property_info.cpp:51) — into
 *    tables indexed by that number (`needs_deinit[Variant::VARIANT_MAX]`, core/variant/variant.h:273), so this is the
 *    one field whose range has to be proved before a Variant is built from it.
 * A refused record refuses the whole answer, and the answer is published as a call error rather than as an empty list:
 * the empty list would still be an answer the script did not give, and `get_parameter_list` treats a *failed* call as
 * "the script named nothing" (:46) before appending its own three timing parameters (:54-56).
 */
class AnimationNodeParameters(val parameters: List<Parameter>) {
    data class Parameter(
        val name: String,
        val type: Long,
        val className: String,
        val hint: Long,
        val hintString: String,
        val usage: Long,
    )
}

package godot.scripting

/**
 * The child table `AnimationNode._get_child_nodes` hands back (scene/animation/animation_tree.h:192,
 * `GDVIRTUAL0RC(Dictionary, _get_child_nodes)`).
 *
 * A list of pairs and not a map, because the engine's own reader is a *Dictionary* it walks in insertion order
 * ([scene/animation/animation_tree.cpp:96-105](file:///Users/brian/projects/MMORPG/godot/scene/animation/animation_tree.cpp#L96)):
 * `child.name = kv.key; child.node = kv.value;` and each pair is pushed into `LocalVector<ChildNode> *r_child_nodes`.
 * The list keeps that order visible in the Kotlin spelling, and it keeps a repeated name *expressible* — which is why
 * the refusal below has something to refuse: GDScript cannot write `{alpha: a, alpha: b}` at all, because its literal
 * collapses the key before the engine sees it.
 *
 * `nodeId` is an instance id, the same way every other object inside a `godot.scripting.*` record is spelled
 * (`CodeCompletionOptions.Candidate.iconId`, `AnimationNodeParameters` has no object at all and that is why it needed
 * no such field). The engine turns the value it is handed into a `Ref<AnimationNode>` with
 * `p_variant.get_validated_object()` + `Object::cast_to<AnimationNode>`
 * ([core/object/ref_counted.h:156-164](file:///Users/brian/projects/MMORPG/godot/core/object/ref_counted.h#L156)) — a
 * dead id or a live object of the wrong class becomes a **null** `Ref` without saying so.
 *
 * Every refusal is the engine's rule, not a preference:
 *  * an empty name is skipped when the hub records the child pointer
 *    ([animation_tree.cpp:861](file:///Users/brian/projects/MMORPG/godot/scene/animation/animation_tree.cpp#L861)
 *    `ERR_CONTINUE(E.name.is_empty())`) but still recursed one line later (:866-867), so the sweep builds an instance
 *    at `parameters/<base>//` that no `child_instances` entry points at;
 *  * a name carrying `/` splits one child into two path segments, because the child path is plain concatenation
 *    (`base_path_str + E.name + "/"`, :866) and the same map is read back by path;
 *  * a duplicated name recurses twice at the same path, so the second child's records are pushed into `properties`
 *    while `property_map` keeps the first child's default (:845-850 — the entry already exists, so it is never
 *    re-defaulted and never re-asked);
 *  * a value that is not a live `AnimationNode` reaches `_update_properties_for_node` as a null `Ref`, where
 *    [animation_tree.cpp:818](file:///Users/brian/projects/MMORPG/godot/scene/animation/animation_tree.cpp#L818)
 *    `ERR_FAIL_COND(p_node.is_null())` prints an engine error and returns — and the same name in the hub's own table
 *    is a `CRASH_COND` trap (:894, :908), so an unusable child is the one answer in this family that a game cannot
 *    survive by ignoring the return value.
 *
 * A refused child refuses the whole answer, and the answer is published as a call error rather than as an empty
 * dictionary: the empty dictionary would still be an answer the script did not give, and
 * `AnimationNode::get_child_nodes` treats a failed call as "this node has no children" — the same node then still
 * gets its own parameters listed, so a silent empty would be indistinguishable from a leaf.
 */
class AnimationNodeChildren(val children: List<Child>) {
    data class Child(val name: String, val nodeId: Long)
}

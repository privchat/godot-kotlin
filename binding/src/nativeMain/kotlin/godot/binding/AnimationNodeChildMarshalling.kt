@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.scripting.AnimationNodeChildren
import kotlinx.cinterop.*

/**
 * P5-347b — building the `Dictionary` `AnimationNode._get_child_nodes` answers with.
 *
 * The shape is the engine's own reader: `AnimationNode::get_child_nodes`
 * ([scene/animation/animation_tree.cpp:96-105](file:///Users/brian/projects/MMORPG/godot/scene/animation/animation_tree.cpp#L96))
 * declares `Dictionary cn`, and the loop reads **pairs** — `child.name = kv.key` and `child.node = kv.value` — so two
 * things follow that this writer has to honour. The first is order: a Dictionary is insertion-ordered, and the hub
 * recurses in the order the pairs come back (:865-867), so the list order here *is* the order of the child paths in
 * `tree.get_property_list()`. The second is that the key crosses as an ordinary Variant: `ChildNode::name` is a
 * `StringName`, and `Variant::operator StringName()`
 * ([core/variant/variant.cpp:1571-1579](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L1571))
 * accepts STRING_NAME and STRING and answers an **empty** StringName for every other type — no error, no warning. So a
 * key that is neither string is the empty-name case below as far as the engine is concerned, and it is not a case this
 * layer can even reach: [AnimationNodeChildren.Child] names its key `name: String`, and `CValue.Entries` writes its
 * key with `variantWriteString` (GodotContainers.kt:503-504).
 *
 * The four refusals are the engine's, and [AnimationNodeChildren] carries the line numbers for each. The one that is
 * not a naming rule is the class test: `NodeAccess.isClassOf(id, "AnimationNode")`
 * ([godot/binding/NodeAccess.kt:41-52](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/NodeAccess.kt#L41))
 * is `object_get_class_ptr` + `object_cast`, which is the same `Object::cast_to<AnimationNode>` the engine performs
 * after `get_validated_object()` — so id `0`, a dead id, and a live non-`AnimationNode` (a `Node`, a `RefCounted`) all
 * fail here for exactly the reason they would silently become a null `Ref<AnimationNode>` there. Refusing them is not
 * tidiness: `_update_properties_for_node` opens with `ERR_FAIL_COND(p_node.is_null())` (:818), so a null child prints
 * an engine error into every log, and the hub's own tables then `CRASH_COND` on a child pointer that has no instance
 * (:894) or a parameter that has no slot (:908) — a trap, not a return code.
 *
 * The class test also has to come *before* the container is built, not after. [CValue.Instance] on a dead id already
 * counts `obj_gone` and yields a null element (GodotContainers.kt:210-216), the `CValue.Entries` loop then counts
 * `container_fail` and rolls the dictionary back (:271-279), and `returnContainer` finishes by answering the call
 * `OK` (KotlinScriptMethods.kt:1879) with a NIL return Variant — three bad things from one unusable pair: two ledger
 * keys raised for one fault and a call the engine believes succeeded. Refusing in this function raises exactly one
 * `container_fail` in [returnAnimationNodeChildren] and answers `GDEXTENSION_CALL_ERROR_INVALID_METHOD`.
 *
 * A refusal returns `null` for the whole table rather than dropping the one pair. Skipping a pair would still be an
 * answer this layer invented — the script said N children and the hub would be handed N-1 — and unlike
 * [animationNodeParameterItems] there is no second half of the record to keep consistent: here the *child node itself*
 * is the value, so a partial list is a different tree.
 */
internal fun animationNodeChildEntries(value: AnimationNodeChildren): List<Pair<String, CValue>>? {
    val names = HashSet<String>()
    return value.children.map { child ->
        val name = child.name
        if (name.isEmpty() || name.contains('/') || !names.add(name)) return null
        if (!NodeAccess.isClassOf(child.nodeId, "AnimationNode")) return null
        name to CValue.Instance(child.nodeId)
    }
}

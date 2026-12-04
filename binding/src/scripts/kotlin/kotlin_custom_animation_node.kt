// Matrix 1.5 (P5-347a, P5-347b) — the AnimationNode parameter quartet and the child table that the AnimationTree hub
// asks, now answered by a Kotlin script class and read back through the hub's own property paths. Each one has exactly
// one route in the pinned
// 4.8-beta3 tree, and that is what the driver asserts against:
//  * `_get_parameter_list()` — `AnimationNode::get_parameter_list`
//    ([:43-57](file:///Users/brian/projects/MMORPG/godot/scene/animation/animation_tree.cpp#L43)) walks the answered
//    `Array` and hands each element to `PropertyInfo::from_dict` (core/object/property_info.cpp:47-75), which reads six
//    keys and no seventh; the engine then *always* appends `current_length`/`current_position`/`current_delta`
//    (:54-56), so the list this script names is a prefix of what the hub exposes, never the whole of it.
//  * `_get_parameter_default_value(parameter)` — asked at [:67](file:///Users/brian/projects/MMORPG/godot/scene/animation/animation_tree.cpp#L67),
//    **after** the engine has already answered `current_length`/`current_position`/`current_delta` with `0.0` (:61-63)
//    and `observer` with an empty `Ref<AnimationNodeObserver>()` (:64-66). A script that names those parameters is not
//    asked for their defaults, which the `defs=` log below proves by *omission*.
//  * `_is_parameter_read_only(parameter)` — asked at [:73](file:///Users/brian/projects/MMORPG/godot/scene/animation/animation_tree.cpp#L73)
//    for every parameter, *before* the engine's own timing-name test (:77-79), and the takeover is one-directional: only
//    a `true` answer wins (`&& ret` at :73), so a `false` here does not make `current_position` writable. That
//    asymmetry is why this virtual is asked about names the default virtual never sees — `ros=` is longer than `defs=`.
//  * `_has_filter()` — `AnimationNode::has_filter` (:406-410) assigns the answer unconditionally, so a script that says
//    `false` and a script that says nothing land in the same place, unlike the CodeEdit request virtual of P5-346b.
//    `_validate_property` (:449-453) is the consumer: with no filter it hides `filter_enabled` and `filters` from the
//    node's own property list, which is the observable this fixture is judged on.
//  * `_get_child_nodes()` (P5-347b) — `AnimationNode::get_child_nodes`
//    ([:96-105](file:///Users/brian/projects/MMORPG/godot/scene/animation/animation_tree.cpp#L96)) asks a `Dictionary`
//    and turns each pair into a `ChildNode` the hub then recurses through (:856-867). Nothing here reads that answer:
//    what it changes is the *next* level's base path, because the child path is `base + name + "/"` (:866) — so the
//    order of the pairs is the order the hub lists the child parameters, and a child that answers nothing is a leaf.
//    Four classes shadow this virtual in C++ and so never ask it (`AnimationNodeBlendTree` :1584,
//    `AnimationNodeStateMachine` animation_node_state_machine.cpp:1390, `AnimationNodeBlendSpace1D` :153,
//    `AnimationNodeBlendSpace2D` animation_blend_space_2d.cpp:59), which is why this fixture is an `AnimationNode`.
// The hub builds the whole property map lazily from `AnimationTree::_set`/`_get`/`_get_property_list` (:1060-1116), each
// of which calls `_update_properties()` — so nothing here needs an active mixer, and `callback_mode_process` stays
// MANUAL in the driver so validation never runs. Parameters are reached as `parameters/custom/<name>` because this class
// is an `AnimationNode`, not an `AnimationRootNode` (animation_tree.h:66, :256): a script node can only be a *child*, so
// the hub's recursion (:856-866) is what gives it a base path.
// The modes below are the refusal half of the round. `_get_parameter_list` answers a type this binding writes
// (`godot.scripting.AnimationNodeParameters`); a record the writer refuses takes the whole answer down with it, the
// call is answered as an error, and the hub then lists only the three timing parameters — which is a *different* fact
// from "the script named nothing" even though the engine state looks the same, and the ledger delta is what separates
// them. Mode 5 is the out-of-range `type`: GDScript is never given it, because `Variant::Type(int(...))` at
// core/object/property_info.cpp:51 is an unchecked cast into arrays sized by `VARIANT_MAX` (core/variant/variant.h:273)
// and this round has no business testing that for UB.
// Modes 6–8 collide with engine-owned timing descriptors, which Godot appends after the script's rows.
// `kotlin_child_mode` is a separate knob because the two writers refuse in
// different shapes (`AnimationNodeChildren` has no `type` field to overflow, and the child refusal modes are the three
// name rules of animation_tree.cpp:861/866 plus the class rule of ref_counted.h:156-164), and a cell that set one mode
// and moved two ledgers could not say which answer was unusable.
package test.project

import godot.api.AnimationNode
import godot.api.PropertyHint
import godot.api.PropertyUsageFlags
import godot.api.VariantType
import godot.scripting.AnimationNodeChildren
import godot.scripting.AnimationNodeChildren.Child
import godot.scripting.AnimationNodeParameters
import godot.scripting.AnimationNodeParameters.Parameter
import godot.scripting.StringName

class KotlinCustomAnimationNode : AnimationNode() {
    var listCalls = 0L
    var defaultCalls = 0L
    var readOnlyCalls = 0L
    var filterCalls = 0L
    var childCalls = 0L
    private var mode = 0L
    private var childMode = 0L
    private var askedDefault = mutableListOf<String>()
    private var askedReadOnly = mutableListOf<String>()

    // The child table, as instance ids handed in by the driver: a script fixture here constructs no engine objects, so
    // the nodes this method answers are the ones the scene made. A `Map` keeps the pair order, which is what the hub's
    // recursion order is read against (animation_tree.cpp:865-867).
    private var kids = LinkedHashMap<String, Long>()

    fun kotlin_mode(value: Long) {
        mode = value
    }

    fun kotlin_child_mode(value: Long) {
        childMode = value
    }

    fun kotlin_children(children: Map<String, Long>) {
        kids = LinkedHashMap(children)
    }

    fun _get_parameter_list(): AnimationNodeParameters {
        listCalls++
        val rows = listOf(
            Parameter("gain", VariantType.FLOAT.value, "", PropertyHint.RANGE.value, "0:1:0.05",
                PropertyUsageFlags.DEFAULT.value),
            Parameter("step", VariantType.INT.value, "", PropertyHint.NONE.value, "",
                PropertyUsageFlags.DEFAULT.value),
            Parameter("label", VariantType.STRING.value, "", PropertyHint.NONE.value, "",
                PropertyUsageFlags.DEFAULT.value),
            Parameter("missing", VariantType.INT.value, "", PropertyHint.NONE.value, "",
                PropertyUsageFlags.DEFAULT.value),
            Parameter("observer", VariantType.OBJECT.value, "AnimationNodeObserver", PropertyHint.NONE.value, "",
                PropertyUsageFlags.DEFAULT.value),
        )
        return AnimationNodeParameters(when (mode) {
            // The hub keys a parameter at `base + name` (scene/animation/animation_tree.cpp:841-852), so these three
            // are the three ways that key can stop meaning one parameter: twice the same key, a key that is two path
            // segments, and a key equal to its parent.
            2L -> rows + rows.first()
            3L -> rows + Parameter("a/b", VariantType.INT.value, "", PropertyHint.NONE.value, "",
                PropertyUsageFlags.DEFAULT.value)
            4L -> rows + Parameter("", VariantType.INT.value, "", PropertyHint.NONE.value, "",
                PropertyUsageFlags.DEFAULT.value)
            5L -> rows + Parameter("widetype", 9999L, "", PropertyHint.NONE.value, "",
                PropertyUsageFlags.DEFAULT.value)
            in 6L..8L -> rows + Parameter(
                when (mode) {
                    6L -> "current_length"
                    7L -> "current_position"
                    else -> "current_delta"
                },
                VariantType.INT.value, "", PropertyHint.NONE.value, "", PropertyUsageFlags.DEFAULT.value,
            )
            else -> rows
        })
    }

    fun _get_parameter_default_value(parameter: StringName): Any? {
        defaultCalls++
        askedDefault.add(parameter.text)
        return when (parameter.text) {
            "gain" -> 0.25
            "step" -> 7L
            "label" -> "ok"
            // No `missing` branch: naming a parameter is not a promise that it has a default, and a nil answer is what
            // the hub stores (`AnimationNode::get_parameter_default_value` returns the untouched `ret`, :60 + :68).
            "observer" -> 999L
            else -> null
        }
    }

    fun _is_parameter_read_only(parameter: StringName): Boolean {
        readOnlyCalls++
        askedReadOnly.add(parameter.text)
        // `observer` is the takeover cell: the engine's own answer for it would be false (:77-79 only knows the three
        // timing names), so a `true` here is the only reason the hub refuses a write to that path.
        return parameter.text == "step" || parameter.text == "observer"
    }

    fun _has_filter(): Boolean {
        filterCalls++
        return mode != 1L
    }

    fun _get_child_nodes(): AnimationNodeChildren {
        childCalls++
        val rows = kids.entries.map { Child(it.key, it.value) }
        val first = rows.firstOrNull() ?: return AnimationNodeChildren(rows)
        return AnimationNodeChildren(when (childMode) {
            // Two pairs, one child path. The hub recurses at both (:865-867), so the second child's records are pushed
            // into `properties` while `property_map` still holds the first child's default (:845-850) — hence the
            // repeated name carrying a *different* live node, not the same one twice.
            2L -> if (rows.size < 2) rows else rows + Child(rows.first().name, rows[1].nodeId)
            // One pair that is two path segments, because the child path is plain concatenation (:866).
            3L -> rows + Child("a/b", first.nodeId)
            // One pair keyed at its own parent: `ERR_CONTINUE(E.name.is_empty())` (:861) skips the child pointer in
            // pass 1, and pass 2 recurses anyway (:866-867).
            4L -> rows + Child("", first.nodeId)
            else -> rows
        })
    }

    fun kotlin_state(): String =
        "script=KotlinCustomAnimationNode list=$listCalls def=$defaultCalls ro=$readOnlyCalls hf=$filterCalls " +
            "defs=${askedDefault.joinToString(";")} ros=${askedReadOnly.joinToString(";")}"

    fun kotlin_children_state(): String =
        "script=KotlinCustomAnimationNode cn=$childCalls kids=${kids.keys.joinToString(";")}"
}

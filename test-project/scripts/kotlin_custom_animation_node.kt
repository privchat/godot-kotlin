// Matrix 1.5 (P5-347a) — the four AnimationNode parameter virtuals that the AnimationTree hub asks, now answered by a
// Kotlin script class and read back through the hub's own property paths. Each one has exactly one route in the pinned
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
package test.project

import godot.api.AnimationNode
import godot.api.PropertyHint
import godot.api.PropertyUsageFlags
import godot.api.VariantType
import godot.scripting.AnimationNodeParameters
import godot.scripting.AnimationNodeParameters.Parameter
import godot.scripting.StringName

class KotlinCustomAnimationNode : AnimationNode() {
    var listCalls = 0L
    var defaultCalls = 0L
    var readOnlyCalls = 0L
    var filterCalls = 0L
    private var mode = 0L
    private var askedDefault = mutableListOf<String>()
    private var askedReadOnly = mutableListOf<String>()

    fun kotlin_mode(value: Long) {
        mode = value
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

    fun kotlin_state(): String =
        "script=KotlinCustomAnimationNode list=$listCalls def=$defaultCalls ro=$readOnlyCalls hf=$filterCalls " +
            "defs=${askedDefault.joinToString(";")} ros=${askedReadOnly.joinToString(";")}"
}

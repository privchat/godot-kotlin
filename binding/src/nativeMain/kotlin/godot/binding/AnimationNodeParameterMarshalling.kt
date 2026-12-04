@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.AnimationNodeParameters
import kotlinx.cinterop.*

/**
 * P5-347a — building the `Array` `AnimationNode._get_parameter_list` answers with.
 *
 * The shape is the engine's own reader: `PropertyInfo::from_dict` asks for six keys by name
 * ([core/object/property_info.cpp:50-72](file:///Users/brian/projects/MMORPG/godot/core/object/property_info.cpp#L50)) and
 * leaves every other member of `PropertyInfo` at its default, so six keys is what each record carries — `name`,
 * `type`, `class_name`, `hint`, `hint_string`, `usage`, all always present. `AudioStream`'s reader is the same function
 * (`scene/resources/audio/audio_stream.cpp:319-326` asks for `default_value` on top of it), which is why that family
 * has its own type and writer instead of sharing this one: a key the AnimationNode hub ignores would look like a
 * default the script set.
 *
 * `type` is the only field whose value has to be in range before anything is built, because the engine casts it
 * unchecked into `Variant::Type` (property_info.cpp:51) and that number indexes tables sized by `VARIANT_MAX`
 * ([core/variant/variant.h:146, :273](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L146)). The upper
 * bound is the last type this binding knows by name from the interface enum rather than a number copied out of the
 * engine source, so a pinned-version bump that adds a type widens the gate by itself. `hint` gets no such test: it is
 * an enum the property metadata only *displays*, and its positive bound is not something this layer can prove without
 * restating the engine's enum tail.
 *
 * The name tests are the hub's: it keys the parameter at `base_path + name`
 * ([scene/animation/animation_tree.cpp:841-853](file:///Users/brian/projects/MMORPG/godot/scene/animation/animation_tree.cpp#L841)),
 * and reads the map back by that same path, so an empty name would key a parameter at its parent's path, a name
 * carrying `/` would become two segments, and a repeated name would insert once while being pushed into `properties`
 * twice — a listed path whose stored default and read-only answer belong to the first record. The engine always
 * appends its three read-only timing descriptors (animation_tree.cpp:54-56), so reserve those names too.
 */
internal fun animationNodeParameterItems(value: AnimationNodeParameters): List<CValue.Entries>? {
    val names = hashSetOf("current_length", "current_position", "current_delta")
    return value.parameters.map { parameter ->
        val name = parameter.name
        if (name.isEmpty() || name.contains('/') || !names.add(name)) return null
        if (parameter.type < 0L || parameter.type > GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY.toLong()) return null
        CValue.Entries(listOf(
            "name" to CValue.Text(name),
            "type" to CValue.Number(parameter.type),
            "class_name" to CValue.Text(parameter.className),
            "hint" to CValue.Number(parameter.hint),
            "hint_string" to CValue.Text(parameter.hintString),
            "usage" to CValue.Number(parameter.usage),
        ))
    }
}

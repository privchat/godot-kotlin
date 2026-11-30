package test.project

import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedColorArray
import godot.scripting.PackedFloat32Array
import godot.scripting.PackedFloat64Array
import godot.scripting.PackedStringArray
import godot.scripting.PackedVector2Array
import godot.scripting.PackedVector4Array
import godot.scripting.StringName

class KotlinNamedPackedResources : Resource() {
    @Export var float32Groups: Map<StringName, List<PackedFloat32Array>> = mapOf()
    @Export var float64Groups: Map<StringName, List<PackedFloat64Array>> = mapOf()
    @Export var vector2Groups: Map<StringName, List<PackedVector2Array>> = mapOf()
    @Export var vector4Groups: Map<StringName, List<PackedVector4Array>> = mapOf()
    @Export var colorGroups: Map<StringName, List<PackedColorArray>> = mapOf()
    @Export var stringGroups: Map<StringName, List<PackedStringArray>> = mapOf()

    fun echo_float32(input: Map<StringName, List<PackedFloat32Array>>): Map<StringName, List<PackedFloat32Array>> =
        input

    fun echo_float64(input: Map<StringName, List<PackedFloat64Array>>): Map<StringName, List<PackedFloat64Array>> =
        input

    fun echo_vector2(input: Map<StringName, List<PackedVector2Array>>): Map<StringName, List<PackedVector2Array>> =
        input

    fun echo_vector4(input: Map<StringName, List<PackedVector4Array>>): Map<StringName, List<PackedVector4Array>> =
        input

    fun echo_color(input: Map<StringName, List<PackedColorArray>>): Map<StringName, List<PackedColorArray>> =
        input

    fun echo_string(input: Map<StringName, List<PackedStringArray>>): Map<StringName, List<PackedStringArray>> =
        input
}

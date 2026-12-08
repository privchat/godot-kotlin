package test.project

import godot.api.GLTFAccessor
import godot.api.GLTFMesh
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedFloat32Array
import godot.scripting.PackedFloat64Array
import godot.scripting.StringName

class KotlinNamedFlatPackedFloats : Resource() {
    @Export var blendWeights: Map<StringName, PackedFloat32Array> = mapOf()
    @Export var minima: Map<StringName, PackedFloat64Array> = mapOf()
    @Export var maxima: Map<StringName, PackedFloat64Array> = mapOf()

    fun echo_blendWeights(input: Map<StringName, PackedFloat32Array>): Map<StringName, PackedFloat32Array> = input
    fun echo_minima(input: Map<StringName, PackedFloat64Array>): Map<StringName, PackedFloat64Array> = input
    fun echo_maxima(input: Map<StringName, PackedFloat64Array>): Map<StringName, PackedFloat64Array> = input

    fun apply_profile(mesh: GLTFMesh, accessor: GLTFAccessor, name: StringName): Boolean {
        val weights = blendWeights[name]?.values ?: return false
        val lower = minima[name]?.values ?: return false
        val upper = maxima[name]?.values ?: return false
        if (lower.isEmpty() || lower.size != upper.size || lower.indices.any { lower[it] > upper[it] }) return false
        mesh.setBlendWeights(weights.map(Float::toDouble))
        accessor.setMin(lower)
        accessor.setMax(upper)
        return true
    }

    fun invalid_floats(): Map<StringName, PackedFloat32Array> =
        mapOf(StringName("bad") to PackedFloat32Array(listOf(Float.NEGATIVE_INFINITY)))

    fun invalid_doubles(): Map<StringName, PackedFloat64Array> =
        mapOf(StringName("bad") to PackedFloat64Array(listOf(Double.NaN)))
}

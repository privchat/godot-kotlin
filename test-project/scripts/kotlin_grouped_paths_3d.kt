package test.project

import godot.api.Curve3D
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedVector3Array
import godot.scripting.StringName
import godot.scripting.Vector3

class KotlinGroupedPaths3D : Resource() {
    @Export var groupedPaths: Map<String, List<PackedVector3Array>> = mapOf()

    @Export var namedPaths: Map<StringName, List<PackedVector3Array>> = mapOf()

    fun echo_named(input: Map<StringName, List<PackedVector3Array>>): Map<StringName, List<PackedVector3Array>> = input

    fun apply_named(curve: Curve3D, name: StringName, index: Int): Boolean {
        val segment = namedPaths[name]?.getOrNull(index) ?: return false
        curve.clearPoints()
        segment.values.forEach { curve.addPoint(it) }
        return true
    }

    fun invalid_named_key(): Map<StringName, List<PackedVector3Array>> =
        mapOf(StringName("name\u0000tail") to emptyList())

    fun invalid_named_point(): Map<StringName, List<PackedVector3Array>> =
        mapOf(StringName("overflow") to listOf(PackedVector3Array(listOf(Vector3(Double.MAX_VALUE, 0.0, 0.0)))))

    fun echo_groups(input: Map<String, List<PackedVector3Array>>): Map<String, List<PackedVector3Array>> = input

    fun apply_segment(curve: Curve3D, name: String, index: Int): Boolean {
        val segment = groupedPaths[name]?.getOrNull(index) ?: return false
        curve.clearPoints()
        segment.values.forEach { curve.addPoint(it) }
        return true
    }
}

package test.project

import godot.api.Curve3D
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedVector3Array

class KotlinGroupedPaths3D : Resource() {
    @Export var groupedPaths: Map<String, List<PackedVector3Array>> = mapOf()

    fun echo_groups(input: Map<String, List<PackedVector3Array>>): Map<String, List<PackedVector3Array>> = input

    fun apply_segment(curve: Curve3D, name: String, index: Int): Boolean {
        val segment = groupedPaths[name]?.getOrNull(index) ?: return false
        curve.clearPoints()
        segment.values.forEach { curve.addPoint(it) }
        return true
    }
}

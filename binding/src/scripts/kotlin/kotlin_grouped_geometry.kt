package test.project

import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedVector2Array
import godot.scripting.PackedVector4Array

class KotlinGroupedGeometry : Resource() {
    @Export var groupedOutlines: Map<String, List<PackedVector2Array>> = mapOf()
    @Export var groupedTangents: Map<String, List<PackedVector4Array>> = mapOf()

    fun echo_outlines(value: Map<String, List<PackedVector2Array>>): Map<String, List<PackedVector2Array>> = value

    fun echo_tangents(value: Map<String, List<PackedVector4Array>>): Map<String, List<PackedVector4Array>> = value
}

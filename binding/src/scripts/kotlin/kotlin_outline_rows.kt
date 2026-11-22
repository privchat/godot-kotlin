package test.project

import godot.api.NavigationMeshSourceGeometryData2D
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.Vector2

class KotlinOutlineRows : Resource() {
    @Export var outlines: List<List<Vector2>> = listOf()

    fun kotlin_state(): String = "script=KotlinOutlineRows"
    fun echo_outlines(values: List<List<Vector2>>): List<List<Vector2>> = values
    fun apply_outlines(target: NavigationMeshSourceGeometryData2D) {
        target.setTraversableOutlines(outlines)
    }

    fun oversized_outlines(): List<List<Vector2>> = listOf(List(257) { Vector2(0.0, 0.0) })
}

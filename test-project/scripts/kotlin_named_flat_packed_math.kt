package test.project

import godot.api.Curve3D
import godot.api.Gradient
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedColorArray
import godot.scripting.PackedVector2Array
import godot.scripting.PackedVector3Array
import godot.scripting.PackedVector4Array
import godot.scripting.StringName

class KotlinNamedFlatPackedMath : Resource() {
    @Export var outlines: Map<StringName, PackedVector2Array> = mapOf()
    @Export var routes: Map<StringName, PackedVector3Array> = mapOf()
    @Export var tangents: Map<StringName, PackedVector4Array> = mapOf()
    @Export var palettes: Map<StringName, PackedColorArray> = mapOf()

    fun echo_outlines(input: Map<StringName, PackedVector2Array>): Map<StringName, PackedVector2Array> = input
    fun echo_routes(input: Map<StringName, PackedVector3Array>): Map<StringName, PackedVector3Array> = input
    fun echo_tangents(input: Map<StringName, PackedVector4Array>): Map<StringName, PackedVector4Array> = input
    fun echo_palettes(input: Map<StringName, PackedColorArray>): Map<StringName, PackedColorArray> = input

    fun apply_route(curve: Curve3D, name: StringName): Boolean {
        val route = routes[name] ?: return false
        curve.clearPoints()
        for (point in route.values) curve.addPoint(point)
        return true
    }

    fun apply_palette(gradient: Gradient, name: StringName): Boolean {
        val palette = palettes[name] ?: return false
        if (palette.values.size.toLong() != gradient.getPointCount()) return false
        gradient.colors = palette.values
        return true
    }
}

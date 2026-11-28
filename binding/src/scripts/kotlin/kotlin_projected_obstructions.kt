package test.project

import godot.api.NavigationMeshSourceGeometryData2D
import godot.api.Resource
import godot.scripting.NavigationProjectedObstruction2D
import godot.scripting.PackedVector2Array
import godot.scripting.projectedObstructionSnapshot
import godot.scripting.replaceProjectedObstructions

class KotlinProjectedObstructions : Resource() {
    fun replace_pair(
        target: NavigationMeshSourceGeometryData2D,
        solid: PackedVector2Array,
        carved: PackedVector2Array,
    ): Boolean = target.replaceProjectedObstructions(listOf(
        NavigationProjectedObstruction2D(solid),
        NavigationProjectedObstruction2D(carved, carve = true),
    ))

    fun clear(target: NavigationMeshSourceGeometryData2D): Boolean =
        target.replaceProjectedObstructions(emptyList())

    fun matches(
        target: NavigationMeshSourceGeometryData2D,
        solid: PackedVector2Array,
        carved: PackedVector2Array,
    ): Boolean {
        val expected = listOf(NavigationProjectedObstruction2D(solid), NavigationProjectedObstruction2D(carved, true))
        val actual = target.projectedObstructionSnapshot() ?: return false
        return actual.size == expected.size && actual.zip(expected).all { (record, sample) ->
            record.carve == sample.carve && record.outline.values == sample.outline.values
        }
    }
}

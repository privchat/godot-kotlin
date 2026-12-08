package test.project

import godot.api.NavigationMeshSourceGeometryData3D
import godot.api.Resource
import godot.scripting.NavigationProjectedObstruction3D
import godot.scripting.PackedVector3Array
import godot.scripting.projectedObstructionSnapshot
import godot.scripting.replaceProjectedObstructions

class KotlinProjectedObstructions3D : Resource() {
    private var saved: List<NavigationProjectedObstruction3D>? = null

    fun replace_all(target: NavigationMeshSourceGeometryData3D, solid: PackedVector3Array,
                    carved: PackedVector3Array, high: PackedVector3Array): Boolean =
        target.replaceProjectedObstructions(listOf(
            NavigationProjectedObstruction3D(solid, -1.0, 3.0),
            NavigationProjectedObstruction3D(carved, -1.0, 3.0, carve = true),
            NavigationProjectedObstruction3D(high, 5.0, 2.0),
        ))

    fun reject_late(target: NavigationMeshSourceGeometryData3D, good: PackedVector3Array,
                    bad: PackedVector3Array, elevation: Double, height: Double): Boolean =
        !target.replaceProjectedObstructions(listOf(
            NavigationProjectedObstruction3D(good, 0.0, 1.0),
            NavigationProjectedObstruction3D(bad, elevation, height),
        ))

    fun remember(target: NavigationMeshSourceGeometryData3D): Boolean {
        saved = target.projectedObstructionSnapshot()
        return saved?.size == 3
    }

    fun matches(target: NavigationMeshSourceGeometryData3D): Boolean {
        val expected = saved ?: return false
        val actual = target.projectedObstructionSnapshot() ?: return false
        return actual.size == expected.size && actual.zip(expected).all { (row, old) ->
            row.outline.values == old.outline.values && row.elevation == old.elevation &&
                row.height == old.height && row.carve == old.carve
        }
    }

    fun saved_complete(): Boolean =
        saved?.let { it.size == 3 && it[0].elevation == -1.0 && it[1].carve && it[2].height == 2.0 } == true

    fun clear(target: NavigationMeshSourceGeometryData3D): Boolean =
        target.replaceProjectedObstructions(emptyList()) && target.projectedObstructionSnapshot()?.isEmpty() == true
}

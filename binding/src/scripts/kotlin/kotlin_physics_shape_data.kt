package test.project

import godot.api.PhysicsServer2D
import godot.api.PhysicsServer3D
import godot.api.VariantType
import godot.scripting.Node
import godot.scripting.PackedArray
import godot.scripting.RID

class KotlinPhysicsShapeData : Node() {
    fun transfer(source2d: RID, target2d: RID, source3d: RID, target3d: RID): Boolean {
        val polygon = PhysicsServer2D.shapeGetPackedData(source2d) as? PackedArray ?: return false
        val terrain = PhysicsServer3D.shapeGetPackedData(source3d) as? Map<*, *> ?: return false
        val heights = terrain["heights"] as? PackedArray ?: return false
        val legacyPolygon = PhysicsServer2D.shapeGetData(source2d)
        val legacyTerrain = PhysicsServer3D.shapeGetData(source3d) as? Map<*, *> ?: return false
        if (legacyPolygon !is List<*> || legacyPolygon is PackedArray ||
            legacyTerrain["heights"] !is List<*> || legacyTerrain["heights"] is PackedArray
        ) return false
        if (polygon.variantType != VariantType.PACKED_VECTOR2_ARRAY || polygon.size != 4 ||
            heights.variantType != VariantType.PACKED_FLOAT32_ARRAY || heights != List(9) { 2.0 } ||
            terrain["width"] != 3L || terrain["depth"] != 3L
        ) return false
        println("PHYSICS_SHAPE_DATA_NATIVE legacy=true")
        PhysicsServer2D.shapeSetData(target2d, polygon)
        PhysicsServer3D.shapeSetData(target3d, terrain)
        return PhysicsServer2D.shapeGetPackedData(target2d) == polygon &&
            PhysicsServer3D.shapeGetPackedData(target3d) == terrain
    }
}

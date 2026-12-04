package godot.binding

import godot.api.Mesh
import godot.api.Mesh.ArrayType
import godot.api.VariantType
import godot.scripting.PackedArray

/** SurfaceTool clears its previous geometry before parsing. Validate the whole snapshot before dispatch. */
internal fun surfaceToolArraysSArg(arrays: List<PackedArray?>, primitive: Mesh.PrimitiveType): SArg {
    val slots = arrays.toList()
    require(primitive.value in Mesh.PrimitiveType.POINTS.value..Mesh.PrimitiveType.TRIANGLE_STRIP.value) { "Invalid mesh primitive type" }
    require(slots.size == ArrayType.MAX.value.toInt()) { "A mesh surface requires ${ArrayType.MAX} slots" }
    fun slot(type: ArrayType): PackedArray? = slots[type.value.toInt()]
    val vertices = slot(ArrayType.VERTEX)
    require(vertices != null && vertices.variantType == VariantType.PACKED_VECTOR3_ARRAY && vertices.isNotEmpty()) {
        "SurfaceTool requires nonempty 3D packed vertices"
    }
    val vertexCount = vertices.size
    fun checkSlot(type: ArrayType, kind: VariantType, width: Int = 1) {
        val value = slot(type) ?: return
        require(value.variantType == kind && value.size.toLong() == vertexCount.toLong() * width) {
            "Invalid packed type or length at mesh slot $type"
        }
    }
    checkSlot(ArrayType.NORMAL, VariantType.PACKED_VECTOR3_ARRAY)
    checkSlot(ArrayType.TANGENT, VariantType.PACKED_FLOAT32_ARRAY, 4)
    checkSlot(ArrayType.COLOR, VariantType.PACKED_COLOR_ARRAY)
    checkSlot(ArrayType.TEX_UV, VariantType.PACKED_VECTOR2_ARRAY)
    checkSlot(ArrayType.TEX_UV2, VariantType.PACKED_VECTOR2_ARRAY)

    for (index in ArrayType.CUSTOM0.value.toInt()..ArrayType.CUSTOM3.value.toInt()) {
        val values = slots[index] ?: continue
        require(values.variantType == VariantType.PACKED_FLOAT32_ARRAY &&
            values.size % vertexCount == 0 && values.size / vertexCount in 1..4
        ) { "SurfaceTool can replay only one to four packed float components per vertex at mesh slot $index" }
    }

    val bones = slot(ArrayType.BONES)
    val weights = slot(ArrayType.WEIGHTS)
    require((bones == null) == (weights == null)) { "SurfaceTool requires bones and weights together" }
    if (bones != null) {
        val width = bones.size / vertexCount
        require(width == 4 || width == 8) { "SurfaceTool requires four or eight weights per vertex" }
        checkSlot(ArrayType.BONES, VariantType.PACKED_INT32_ARRAY, width)
        checkSlot(ArrayType.WEIGHTS, VariantType.PACKED_FLOAT32_ARRAY, width)
    }

    slot(ArrayType.INDEX)?.let { indices ->
        require(indices.variantType == VariantType.PACKED_INT32_ARRAY && indices.isNotEmpty() &&
            indices.all { it is Long && it in 0 until vertexCount.toLong() }
        ) { "Invalid packed vertex indices" }
    }
    return variantSArg(slots)
}

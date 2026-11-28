@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.GDEXTENSION_VARIANT_TYPE_ARRAY
import godot.gdext.GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY
import godot.gdext.GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY
import godot.scripting.MeshBlendShapeArrays
import godot.scripting.Vector3

private const val MAX_BLEND_SHAPES = 128
private const val MAX_BLEND_VERTICES = 32768L

internal fun meshBlendShapeItems(value: MeshBlendShapeArrays): CValue.Items {
    val shapes = value.shapes
    val vertices = value.vertexCount
    val hasNormals = shapes.firstOrNull()?.normals != null
    val hasTangents = shapes.firstOrNull()?.tangents != null
    val valid = shapes.isEmpty() ||
        (vertices > 0 && shapes.size <= MAX_BLEND_SHAPES && vertices.toLong() * shapes.size <= MAX_BLEND_VERTICES &&
            shapes.all { shape ->
                val points = shape.vertices.values
                val normals = shape.normals?.values
                val tangents = shape.tangents?.values
                points.size == vertices && points.all(Vector3::isFiniteBlendVector) &&
                    (normals != null) == hasNormals &&
                    (normals == null || (normals.size == vertices && normals.all(Vector3::isFiniteBlendVector))) &&
                    (tangents != null) == hasTangents &&
                    (tangents == null || (tangents.size.toLong() == 4L * vertices && tangents.all(Float::isFinite)))
            })
    if (!valid) KotlinScriptType.count("container_fail")
    val rows = if (valid) shapes.map { shape ->
        val fields = MutableList<CValue>(13) { CValue.Nil }
        fields[0] = packedBlendVectors(shape.vertices.values)
        shape.normals?.let { fields[1] = packedBlendVectors(it.values) }
        shape.tangents?.let {
            fields[2] = CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY,
                it.values.map { component -> CValue.Decimal(component.toDouble()) })
        }
        CValue.Items(fields)
    } else emptyList()
    return CValue.Items(rows, elementBuiltin = GDEXTENSION_VARIANT_TYPE_ARRAY.toLong())
}

private fun packedBlendVectors(values: List<Vector3>) =
    CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, values.map { CValue.Prop(Vector3Value(it)) })

private fun Vector3.isFiniteBlendVector(): Boolean =
    x.toFloat().isFinite() && y.toFloat().isFinite() && z.toFloat().isFinite()

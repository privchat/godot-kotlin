@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY
import godot.gdext.GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY
import godot.scripting.FontGlyphContours
import godot.scripting.FontGlyphContours.Tag
import godot.scripting.Vector3

private const val MAX_CONTOURS = 256
private const val MAX_POINTS = 4096

/** Match the three fields consumed by TextMesh::_generate_glyph_mesh_data. */
internal fun fontGlyphContourValues(value: FontGlyphContours): CValue.Entries {
    val contours = value.contours
    val valid = contours.size <= MAX_CONTOURS && contours.sumOf { it.points.size.toLong() } <= MAX_POINTS &&
        contours.all { validGlyphContour(it.points) }
    if (!valid) KotlinScriptType.count("container_fail")

    val packedPoints = mutableListOf<CValue>()
    val contourEnds = mutableListOf<CValue>()
    if (valid) {
        for (contour in contours) {
            contour.points.forEach { (position, tag) ->
                packedPoints.add(CValue.Prop(Vector3Value(Vector3(position.x, position.y, tag.engineValue))))
            }
            contourEnds.add(CValue.Number(packedPoints.lastIndex.toLong()))
        }
    }
    return CValue.Entries(listOf(
        "points" to CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, packedPoints),
        "contours" to CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY, contourEnds),
        "orientation" to CValue.Flag(value.clockwiseFill),
    ))
}

private fun validGlyphContour(points: List<FontGlyphContours.Point>): Boolean {
    if (points.isEmpty() || points[0].tag == Tag.CUBIC_CONTROL) return false
    return points.indices.all { index ->
        val (position, tag) = points[index]
        if (!position.x.toFloat().isFinite() || !position.y.toFloat().isFinite()) return@all false
        val previous = points[if (index == 0) points.lastIndex else index - 1].tag
        val next = points[(index + 1) % points.size].tag
        when (tag) {
            Tag.ON -> true
            Tag.QUADRATIC_CONTROL -> previous != Tag.CUBIC_CONTROL && next != Tag.CUBIC_CONTROL
            Tag.CUBIC_CONTROL -> (previous == Tag.ON && next == Tag.CUBIC_CONTROL) ||
                (previous == Tag.CUBIC_CONTROL && next == Tag.ON)
        }
    }
}

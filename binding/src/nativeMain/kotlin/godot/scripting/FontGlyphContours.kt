package godot.scripting

/**
 * Outline snapshot returned by custom TextServerExtension._font_get_glyph_contours.
 * Coordinates use Godot's glyph coordinate space. Godot closes each contour implicitly.
 * clockwiseFill is the engine's orientation flag, with true filling clockwise contours.
 */
class FontGlyphContours(contours: List<Contour>, val clockwiseFill: Boolean) {
    val contours: List<Contour> = contours.toList()

    class Contour(points: List<Point>) {
        val points: List<Point> = points.toList()
    }

    data class Point(val position: Vector2, val tag: Tag = Tag.ON)

    enum class Tag(internal val engineValue: Double) {
        ON(1.0),
        QUADRATIC_CONTROL(0.0),
        CUBIC_CONTROL(2.0),
    }
}

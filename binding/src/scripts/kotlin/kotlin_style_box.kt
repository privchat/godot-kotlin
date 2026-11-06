// Matrix 1.15 (P5-159) — a StyleBox written in Kotlin: Panel draws it (`_draw` with the panel's canvas item and rect),
// PanelContainer sizes itself from it (`_get_minimum_size`), and the engine's own `StyleBox.test_mask` asks
// `_test_mask`. (`_get_draw_rect` is left out: its caller `StyleBox::get_draw_rect` is not bound for scripts in 4.8.)
package test.project

import godot.api.StyleBox
import godot.scripting.RID
import godot.scripting.Rect2
import godot.scripting.Vector2

class KotlinStyleBox : StyleBox() {
    var draws = 0L
    val rects = HashSet<String>()
    var canvasSeen = false
    var minimumAsks = 0L

    fun _draw(toCanvasItem: RID, rect: Rect2) {
        draws++
        rects.add("${rect.size.x.toLong()}x${rect.size.y.toLong()}")
        canvasSeen = toCanvasItem.id != 0L
    }

    fun _get_minimum_size(): Vector2 {
        minimumAsks++
        return Vector2(30.0, 20.0)
    }

    /** Only the left half of the rect is "inside". */
    fun _test_mask(point: Vector2, rect: Rect2): Boolean = point.x < rect.position.x + rect.size.x / 2.0

    fun kotlin_state(): String = "script=KotlinStyleBox draws=${draws > 0} rects=${rects.sorted().joinToString(",")} canvas=$canvasSeen minimum=${minimumAsks > 0}"
}

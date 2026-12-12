// Matrix 1.15 (P5-159) — a StyleBox written in Kotlin: Panel draws it (`_draw` with the panel's canvas item and rect),
// PanelContainer sizes itself from it (`_get_minimum_size`), and the engine's own `StyleBox.test_mask` asks
// `_test_mask`. A bottom-position TabContainer also reaches `_get_draw_rect` while drawing its tabs.
package test.project

import godot.api.RenderingServer
import godot.api.StyleBox
import godot.scripting.Color
import godot.scripting.RID
import godot.scripting.Rect2
import godot.scripting.Vector2

class KotlinStyleBox : StyleBox() {
    var draws = 0L
    val rects = HashSet<String>()
    var canvasSeen = false
    var minimumAsks = 0L
    private var drawRectCalls = 0L
    private var positiveDrawRect = true
    private var paintProbe = false

    fun kotlin_enable_draw_rect_paint() {
        paintProbe = true
    }

    fun _get_draw_rect(rect: Rect2): Rect2 {
        drawRectCalls++
        positiveDrawRect = positiveDrawRect && rect.size.x > 0.0 && rect.size.y > 0.0
        return Rect2(rect.position, Vector2(rect.size.x, rect.size.y + 7.0))
    }

    fun kotlin_draw_rect_calls(): Long = drawRectCalls
    fun kotlin_draw_rect_valid(): Boolean = positiveDrawRect


    fun _draw(toCanvasItem: RID, rect: Rect2) {
        draws++
        rects.add("${rect.size.x.toLong()}x${rect.size.y.toLong()}")
        canvasSeen = toCanvasItem.id != 0L
        if (paintProbe) {
            RenderingServer.canvasItemAddRect(toCanvasItem, Rect2(rect.position + Vector2(3.0, 1.0), Vector2(4.0, 2.0)), Color(1.0, 0.0, 1.0))
            RenderingServer.canvasItemAddRect(toCanvasItem, Rect2(rect.position + Vector2(3.0, 5.0), Vector2(4.0, 2.0)), Color(0.0, 1.0, 1.0))
        }
    }

    private var minimumSize = Vector2(30.0, 20.0)

    fun kotlin_set_minimum(x: Double, y: Double) {
        minimumSize = Vector2(x, y)
    }

    fun _get_minimum_size(): Vector2 {
        minimumAsks++
        return minimumSize
    }

    /** Only the left half of the rect is "inside". */
    fun _test_mask(point: Vector2, rect: Rect2): Boolean = point.x < rect.position.x + rect.size.x / 2.0

    fun kotlin_state(): String = "script=KotlinStyleBox draws=${draws > 0} rects=${rects.sorted().joinToString(",")} canvas=$canvasSeen minimum=${minimumAsks > 0}"
}

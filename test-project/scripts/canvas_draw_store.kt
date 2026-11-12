// X19 (P5-312) — CanvasItem's 32 `draw_*` methods, called from a real `_draw` on a Node2D.
//
// They cannot be driven from the ordinary probe body: every one of them is behind ERR_DRAW_GUARD, which refuses
// unless `drawing` is set, and the engine sets it only around NOTIFICATION_DRAW
// (scene/main/canvas_item.cpp:56 and :155-178). So this script is attached to a Node2D inside the tree, the driver
// calls `queue_redraw()` and waits frames, and the engine calls `_draw` here — the same path lifecycle_probe already
// proves for a bare `_draw` counter. `painted` is incremented only after all 32 calls have returned, so
// `painted == draws` is the statement that every one of them ran; a refusal would throw past it and move `boundary`.
//
// The resources are the engine's own, created by the driver and handed over as ids: a real Font, a real ImageTexture,
// a real Mesh, a real MultiMesh and a real StyleBox. Ids rather than wrappers, so nothing here holds a reference the
// ownership ledger would have to account for — the driver keeps them alive for the whole case.
package test.project

import godot.api.asFont
import godot.api.asMesh
import godot.api.asMultiMesh
import godot.api.asStyleBox
import godot.api.asTexture2D
import godot.scripting.Color
import godot.scripting.Node2D
import godot.scripting.Rect2
import godot.scripting.Transform2D
import godot.scripting.Vector2

class CanvasDrawStore : Node2D() {
    var draws = 0L
    var painted = 0L
    var fontId = 0L
    var textureId = 0L
    var meshId = 0L
    var multimeshId = 0L
    var styleBoxId = 0L

    fun kotlin_draw_resources(font: Long, texture: Long, mesh: Long, multimesh: Long, styleBox: Long) {
        fontId = font
        textureId = texture
        meshId = mesh
        multimeshId = multimesh
        styleBoxId = styleBox
    }

    fun kotlin_state(): String = "script=CanvasDrawStore draws=$draws painted=$painted"

    fun _draw() {
        draws += 1L
        // phase1l mounts every deployed script on its own base and never hands resources over. `painted` still
        // only advances after all 32 calls, so the probe's `painted == draws` refuses a run that took this exit.
        if (fontId == 0L) return
        val font = godot.scripting.GodotObject.wrap(fontId).asFont()
        val texture = godot.scripting.GodotObject.wrap(textureId).asTexture2D()
        val mesh = godot.scripting.GodotObject.wrap(meshId).asMesh()
        val multimesh = godot.scripting.GodotObject.wrap(multimeshId).asMultiMesh()
        val styleBox = godot.scripting.GodotObject.wrap(styleBoxId).asStyleBox()
        val white = Color(1.0, 1.0, 1.0, 1.0)
        val red = Color(1.0, 0.0, 0.0, 1.0)
        val green = Color(0.0, 1.0, 0.0, 1.0)
        val blue = Color(0.0, 0.0, 1.0, 1.0)
        val origin = Vector2(0.0, 0.0)
        val corner = Vector2(8.0, 6.0)
        val triangle = listOf(origin, Vector2(8.0, 0.0), Vector2(8.0, 6.0))
        val triangleColors = listOf(red, green, blue)
        // `draw_multiline` pairs its points into segments: the server refuses an odd count outright
        // (renderer_canvas_cull.cpp:1248) and wants one colour per segment, unlike the polygon and polyline calls.
        val segments = listOf(origin, Vector2(8.0, 0.0), Vector2(8.0, 6.0), Vector2(0.0, 6.0))
        val segmentColors = listOf(red, green)
        val rect = Rect2(Vector2(1.0, 2.0), Vector2(8.0, 6.0))
        val identity = Transform2D(1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

        drawAnimationSlice(1.0, 0.0, 1.0)
        drawArc(origin, 8.0, 0.0, 3.0, 8L, red)
        drawChar(font, origin, "A")
        drawCharOutline(font, origin, "A")
        drawCircle(origin, 4.0, red)
        drawColoredPolygon(triangle, red)
        drawDashedLine(origin, corner, red)
        drawEllipse(origin, 4.0, 2.0, red)
        drawEllipseArc(origin, 4.0, 2.0, 0.0, 3.0, 8L, red)
        drawEndAnimation()
        drawLcdTextureRectRegion(texture, rect, rect)
        drawLine(origin, corner, red)
        drawMesh(mesh, texture)
        drawMsdfTextureRectRegion(texture, rect, rect)
        drawMultiline(segments, red)
        drawMultilineColors(segments, segmentColors)
        drawMultilineString(font, origin, "ab\ncd")
        drawMultilineStringOutline(font, origin, "ab\ncd")
        drawMultimesh(multimesh, texture)
        drawPolygon(triangle, triangleColors)
        drawPolyline(triangle, red)
        drawPolylineColors(triangle, triangleColors)
        drawPrimitive(triangle, triangleColors, triangle)
        drawRect(rect, red)
        drawString(font, origin, "ab")
        drawStringOutline(font, origin, "ab")
        drawStyleBox(styleBox, rect)
        drawTexture(texture, origin)
        drawTextureRect(texture, rect, false)
        drawTextureRectRegion(texture, rect, rect)
        // Last: both of these replace the transform every later draw command would use.
        drawSetTransform(origin)
        drawSetTransformMatrix(identity)
        painted += 1L
    }
}
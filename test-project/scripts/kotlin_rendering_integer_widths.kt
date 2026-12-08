package test.project

import godot.api.Camera3D
import godot.api.CanvasItem
import godot.api.Light2D
import godot.api.Light3D
import godot.api.RenderingServer
import godot.api.Resource
import godot.api.Viewport
import godot.api.VisualInstance3D

class KotlinRenderingIntegerWidths : Resource() {
    fun rendering_integer_widths(
        canvas: CanvasItem, camera: Camera3D, visual: VisualInstance3D,
        light2: Light2D, light3: Light3D, viewport: Viewport,
    ): Boolean {
        val fullMask = 0xffff_ffffL
        val minimum = Int.MIN_VALUE.toLong()
        val overflow = 0x1_0000_0000L
        val canvasRid = canvas.getCanvasItem()
        val visualRid = visual.getInstance()
        val viewportRid = viewport.getViewportRid()

        fun preserved(): Boolean =
            canvas.visibilityLayer == fullMask && canvas.zIndex == -3L && camera.cullMask == fullMask &&
                visual.layers == fullMask && light2.getItemCullMask() == minimum &&
                light3.getCullMask() == fullMask && light3.shadowCasterMask == fullMask &&
                viewport.canvasCullMask == fullMask

        canvas.visibilityLayer = fullMask
        canvas.zIndex = -3L
        camera.cullMask = fullMask
        visual.layers = fullMask
        light2.setItemCullMask(minimum)
        light3.setCullMask(fullMask)
        light3.shadowCasterMask = fullMask
        viewport.canvasCullMask = fullMask
        RenderingServer.canvasItemSetZIndex(canvasRid, -3L)
        RenderingServer.instanceSetLayerMask(visualRid, fullMask)
        RenderingServer.viewportSetCanvasCullMask(viewportRid, fullMask)
        val valid = preserved()

        val refused = listOf<() -> Any?>(
            { canvas.visibilityLayer = -1 },
            { canvas.zIndex = overflow + 3 },
            { camera.cullMask = overflow + 1 },
            { visual.layers = -1 },
            { light2.setItemCullMask(overflow + minimum) },
            { light3.setCullMask(-1) },
            { light3.shadowCasterMask = overflow + 3 },
            { viewport.canvasCullMask = overflow + 7 },
            { RenderingServer.canvasItemSetZIndex(canvasRid, -overflow) },
            { RenderingServer.instanceSetLayerMask(visualRid, overflow + 1) },
            { RenderingServer.viewportSetCanvasCullMask(viewportRid, -1) },
        ).map { attempt ->
            try {
                attempt()
                false
            } catch (_: IllegalArgumentException) {
                true
            }
        }.all { it }
        return valid && refused && preserved()
    }
}

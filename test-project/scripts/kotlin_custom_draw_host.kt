// Matrix 1.15 (P5-344) — the caller side of `_draw_rect_region`. A CanvasItem in the tree whose `_draw` calls
// `CanvasItem::draw_texture_rect_region`, which is engine code (scene/main/canvas_item.cpp:994-999, guarded by
// ERR_DRAW_GUARD so it only runs inside a draw notification) and forwards straight to
// `Texture2D::draw_rect_region` → `GDVIRTUAL_CALL(_draw_rect_region, ...)` (scene/resources/texture.cpp:103-108).
// This host exists so the position, the rectangles and the modulates arriving at the texture are the ones written here
// instead of the ones a widget derived; the TextureRect cell in the same scene covers the derived route.
// The texture is held by instance id and re-wrapped for each draw: a parameter the engine passed in is borrowed, and
// keeping its wrapper would leave a reference this side never owned.
package test.project

import godot.api.asTexture2DOrNull
import godot.scripting.Color
import godot.scripting.GodotObject
import godot.scripting.Node2D
import godot.scripting.Rect2
import godot.scripting.Vector2

class KotlinCustomDrawHost : Node2D() {
    private var textureId = -1L
    var draws = 0L

    fun arm(textureId: Long) {
        this.textureId = textureId
        draws = 0L
        queueRedraw()
    }

    fun _draw() {
        val tex = GodotObject.wrap(textureId).asTexture2DOrNull() ?: return
        draws++
        drawTexture(tex, Vector2(3.0, 4.0), Color(0.25, 0.5, 1.0, 0.5))
        drawTextureRectRegion(tex, Rect2(0.0, 0.0, 12.0, 6.0), Rect2(1.0, 2.0, 4.0, 3.0),
            Color(1.0, 0.5, 0.25, 0.75), false, true)
    }

    fun kotlin_state(): String = "script=KotlinCustomDrawHost draws=$draws"
}

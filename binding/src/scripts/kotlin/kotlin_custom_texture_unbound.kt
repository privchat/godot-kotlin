// Matrix 1.15 (P5-344) — the rename-negative for the Texture2D protocol. With nothing bound under the names the
// engine asks, `Texture2D::get_format` answers `Image::FORMAT_MAX` (scene/resources/texture.cpp:43-47), `get_image`
// an empty Ref (:37-41), `get_mipmap_count` 0 (:49-53), `has_mipmaps` false (:55-59) and `get_width`/`get_height` 0
// (:61-70) — the same public calls the answered fixture turns into 5 / 4x2 / 3 / true / 16x8.
// `_draw_rect_region` and `_draw` are renamed with them but never exercised: their documented fallback is
// `RenderingServer::canvas_item_add_texture_rect_region`/`_add_texture_rect` with `get_rid()`, and a script texture has
// no RID, which would put an engine ERROR line into a scene gated on zero.
package test.project

import godot.api.Image
import godot.api.Texture2D
import godot.scripting.Color
import godot.scripting.RID
import godot.scripting.Rect2
import godot.scripting.Vector2

class KotlinCustomTextureUnbound : Texture2D() {
    var unusedReads = 0L
    var imageReads = 0L
    var flagReads = 0L
    var countReads = 0L

    fun _get_width_unused(): Long = 16L

    fun _get_height_unused(): Long = 8L

    fun _get_format_unused(): Long = Image.Format.RGBA8.value

    fun _get_image_unused(): Image? {
        imageReads++
        return Image.create(this, 4L, 2L, false, Image.Format.RGBA8)
    }

    fun _has_mipmaps_unused(): Boolean {
        flagReads++
        return true
    }

    fun _get_mipmap_count_unused(): Long {
        countReads++
        return 3L
    }

    fun _draw_rect_region_unused(
        toCanvasItem: RID,
        rect: Rect2,
        srcRect: Rect2,
        modulate: Color,
        transpose: Boolean,
        clipUv: Boolean,
    ) {
        unusedReads++
    }

    fun _draw_unused(toCanvasItem: RID, pos: Vector2, modulate: Color, transpose: Boolean) {
        unusedReads++
    }

    fun kotlin_state(): String =
        "script=KotlinCustomTextureUnbound unused=$unusedReads image=$imageReads flag=$flagReads count=$countReads"
}

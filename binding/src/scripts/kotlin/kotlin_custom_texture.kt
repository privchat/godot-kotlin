// Matrix 1.15 (P5-344) — a Texture2D that answers the four getters P5-139 never asked it for and the draw entry no
// probe had reached. The engine's wrappers are unconditional `GDVIRTUAL_CALL`s with silent fallbacks
// (scene/resources/texture.cpp:37-59): `get_image()` → `_get_image` (null), `get_format()` → `_get_format`
// (Image::FORMAT_MAX, 49 in the pinned dump), `get_mipmap_count()` → `_get_mipmap_count` (0), `has_mipmaps()` →
// `_has_mipmaps` (false). The size pair stays at its P5-139 values so `TextureRect`'s covered-aspect branch has
// something to divide.
// `_draw_rect_region` is the draw-side twin of `_draw_rect`: `Texture2D::draw_rect_region` (texture.cpp:103-108)
// forwards canvas item, destination rect, source rect, modulate, transpose and clip-uv, and only falls back to
// `RenderingServer::canvas_item_add_texture_rect_region` with `get_rid()` — empty for a script texture. Two engine
// callers reach it: `CanvasItem::draw_texture_rect_region` (scene/main/canvas_item.cpp:994-999), which
// `kotlin_custom_draw_host.kt` calls with the rectangles it chose, and `TextureRect`'s NOTIFICATION_DRAW under
// `STRETCH_KEEP_ASPECT_COVERED` (scene/gui/texture_rect.cpp:84-101), where the *engine* derives the source rect and
// takes the region branch only when `region.has_area()`.
// `_draw` is the plain entry, `Texture2D::draw` (texture.cpp:88-93, four arguments per the `GDVIRTUAL_BIND` at :148)
// behind `CanvasItem::draw_texture` (canvas_item.cpp:977-983). With it this fixture answers every virtual the pinned
// dump lists on Texture2D that a script can reach: `_get_width`/`_get_height`/`_has_alpha`/`_is_pixel_opaque`/
// `_draw_rect` came from P5-139, the other six from this scene.
package test.project

import godot.scripting.TextureImageHandoff
import godot.api.Image
import godot.api.Texture2D
import godot.scripting.Color
import godot.scripting.RID
import godot.scripting.Rect2
import godot.scripting.Vector2

/** 16x8 so a 32x8 TextureRect's covered-aspect math lands on whole numbers: source rect (0,2) size 16x4. */
class KotlinCustomTexture : Texture2D() {
    var widthReads = 0L
    var heightReads = 0L
    var formatReads = 0L
    var imageReads = 0L
    var flagReads = 0L
    var countReads = 0L
    var rectDraws = 0L
    var lastRect = ""
    var lastSrc = ""
    var lastAlpha = -1.0
    var lastTranspose = false
    var lastClipUv = false
    var canvasSeen = false
    var plainDraws = 0L
    var lastPos = ""
    var plainAlpha = -1.0
    var plainTranspose = false
    var plainCanvas = false

    fun _get_width(): Long {
        widthReads++
        return 16L
    }

    fun _get_height(): Long {
        heightReads++
        return 8L
    }

    /** `FORMAT_RGBA8`; the fallback the engine would answer instead is `FORMAT_MAX` (49). */
    fun _get_format(): Long {
        formatReads++
        return Image.Format.RGBA8.value
    }

    private var borrowedImage: Image? = null

    fun kotlin_set_borrowed_image(image: Image?) {
        borrowedImage = image
    }

    fun _get_image(): TextureImageHandoff? {
        imageReads++
        val image = borrowedImage ?: Image.create(this, 4L, 2L, false, Image.Format.RGBA8)
        return image?.let(::TextureImageHandoff)
    }

    fun _has_mipmaps(): Boolean {
        flagReads++
        return true
    }

    fun _get_mipmap_count(): Long {
        countReads++
        return 3L
    }

    fun _draw_rect_region(
        toCanvasItem: RID,
        rect: Rect2,
        srcRect: Rect2,
        modulate: Color,
        transpose: Boolean,
        clipUv: Boolean,
    ) {
        rectDraws++
        lastRect = "${rect.size.x.toInt()}x${rect.size.y.toInt()}"
        lastSrc = "${srcRect.position.x.toInt()}_${srcRect.position.y.toInt()}_" +
            "${srcRect.size.x.toInt()}x${srcRect.size.y.toInt()}"
        lastAlpha = modulate.a
        lastTranspose = transpose
        lastClipUv = clipUv
        canvasSeen = toCanvasItem.id != 0L
    }

    /**
     * The plain entry, `Texture2D::draw` (texture.cpp:88-93) behind `CanvasItem::draw_texture`
     * (scene/main/canvas_item.cpp:977-983): four arguments, and the same RenderingServer fallback with
     * `Rect2(pos, get_size())` and an empty RID.
     */
    fun _draw(toCanvasItem: RID, pos: Vector2, modulate: Color, transpose: Boolean) {
        plainDraws++
        lastPos = "${pos.x.toInt()}_${pos.y.toInt()}"
        plainAlpha = modulate.a
        plainTranspose = transpose
        plainCanvas = toCanvasItem.id != 0L
    }

    fun kotlin_state(): String =
        "script=KotlinCustomTexture width=$widthReads height=$heightReads format=$formatReads image=$imageReads " +
            "flag=$flagReads count=$countReads region_draws=$rectDraws rect=$lastRect src=$lastSrc alpha=$lastAlpha " +
            "transpose=$lastTranspose clip=$lastClipUv canvas=$canvasSeen plain=$plainDraws plain_pos=$lastPos " +
            "plain_alpha=$plainAlpha plain_transpose=$plainTranspose plain_canvas=$plainCanvas"
}

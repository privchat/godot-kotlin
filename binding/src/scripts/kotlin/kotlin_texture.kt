// Matrix 1.15 (P5-139) — a Texture2D written in Kotlin (C#: `partial class Checker : Texture2D`). The engine asks it
// for its size (`_get_width`/`_get_height`, through a TextureRect's minimum size and Sprite2D's rect), its alpha and
// per-pixel opacity (`_has_alpha`/`_is_pixel_opaque`, through Sprite2D.is_pixel_opaque), and draws it with
// `_draw_rect` from TextureRect's own draw. `_setup_local_to_scene` runs on the per-scene copy a PackedScene makes of
// a local-to-scene resource.
package test.project

import godot.api.Image
import godot.api.Texture2D
import godot.scripting.Color
import godot.scripting.RID
import godot.scripting.Rect2

class KotlinTexture : Texture2D() {
    private var fixture_width = 24L
    private var fixture_height = 16L
    private var fixture_mipmap_count = 0L

    private var fixture_format = Image.Format.MAX.value

    fun kotlin_set_fixture_format(value: Long) { fixture_format = value }

    fun kotlin_set_fixture_dimensions(first: Long, second: Long, third: Long) {
        fixture_width = first
        fixture_height = second
        fixture_mipmap_count = third
    }

    var sizeQueries = 0L
    var opaqueQueries = 0L
    var draws = 0L
    var lastRect = ""
    var lastAlpha = -1.0
    var canvasSeen = false
    var localSetups = 0L

    fun _get_width(): Long {
        sizeQueries++
        return fixture_width
    }

    fun _get_height(): Long {
        sizeQueries++
        return fixture_height
    }

    fun _get_mipmap_count(): Long = fixture_mipmap_count

    fun _get_format(): Long = fixture_format

    fun _has_alpha(): Boolean = true

    /** Opaque on the left half only, so the engine's answer depends on the coordinates it passed. */
    fun _is_pixel_opaque(x: Long, y: Long): Boolean {
        opaqueQueries++
        return x < 12L && y >= 0L
    }

    fun _draw_rect(toCanvasItem: RID, rect: Rect2, tile: Boolean, modulate: Color, transpose: Boolean) {
        draws++
        lastRect = "${rect.size.x.toLong()}x${rect.size.y.toLong()}"
        lastAlpha = modulate.a
        canvasSeen = toCanvasItem.id != 0L
    }

    fun _setup_local_to_scene() {
        localSetups++
    }

    fun kotlin_state(): String =
        "script=KotlinTexture sized=${sizeQueries > 0} opaque=${opaqueQueries > 0} draws=${draws > 0} rect=$lastRect alpha=$lastAlpha canvas=$canvasSeen local=$localSetups"
}

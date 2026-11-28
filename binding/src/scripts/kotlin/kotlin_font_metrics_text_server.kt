package test.project

import godot.api.TextServerExtension
import godot.scripting.FontSizeCacheInfo
import godot.scripting.RID
import godot.scripting.Vector2
import godot.scripting.Vector2i

class KotlinFontMetricsTextServer : TextServerExtension() {
    private var offered = RID(0L)
    private var active = false
    private var fontName = ""
    private var ascent = 0.0
    private var cacheTestMode = 0L
    private val advances = mutableMapOf<Long, Vector2>()
    private val kerning = mutableMapOf<Vector2i, Vector2>()

    fun kotlin_state(): String = "script=KotlinFontMetricsTextServer"

    fun kotlin_offer_font(font: RID) {
        if (!active) offered = font
    }

    // Ordinary List<Vector2i> methods keep the untyped Array boundary.
    fun kotlin_plain_pairs(): List<Vector2i> = listOf(Vector2i(65, 86))

    fun _get_name(): String = "Kotlin font metrics provider probe"
    fun _get_short_name(): String = "kotlin-font-metrics-probe"

    fun _create_font(): RID {
        if (active || !offered.isValid) return RID(0L)
        active = true
        return offered
    }

    fun _has(font: RID): Boolean = active && font == offered

    fun _free_rid(font: RID) {
        if (!_has(font)) return
        active = false
        offered = RID(0L)
        fontName = ""
        cacheTestMode = 0L
        ascent = 0.0
        advances.clear()
        kerning.clear()
    }

    fun _font_set_name(font: RID, name: String) {
        if (_has(font)) fontName = name
    }

    fun _font_get_name(font: RID): String = if (_has(font)) fontName else ""

    fun _font_set_ascent(font: RID, size: Long, value: Double) {
        if (_has(font) && size == 16L && value.isFinite()) ascent = value
    }

    fun _font_get_ascent(font: RID, size: Long): Double = if (_has(font) && size == 16L) ascent else 0.0

    fun _font_set_glyph_advance(font: RID, size: Long, glyph: Long, advance: Vector2) {
        if (_has(font) && size == 16L && glyph >= 0L) advances[glyph] = advance
    }

    fun _font_get_glyph_advance(font: RID, size: Long, glyph: Long): Vector2 =
        if (_has(font) && size == 16L) advances[glyph] ?: Vector2(0.0, 0.0) else Vector2(0.0, 0.0)

    fun kotlin_cache_test_mode(mode: Long) {
        cacheTestMode = mode
    }

    fun _font_get_size_cache_info(font: RID): FontSizeCacheInfo {
        if (!_has(font) || advances.isEmpty()) return FontSizeCacheInfo(emptyList())
        val regular = FontSizeCacheInfo.Entry(Vector2i(16, 0), advances.size.toLong(), 1, 65536)
        val viewport = FontSizeCacheInfo.Entry(Vector2i(16, 0), advances.size.toLong(), 2, 131072, 1.5)
        val entries = when (cacheTestMode) {
            1L -> listOf(regular, viewport.copy(viewportOversampling = Double.NaN))
            2L -> List(257) { regular }
            3L -> listOf(regular, viewport.copy(glyphs = -1L))
            4L -> listOf(regular, viewport.copy(sizePx = Vector2i(16, -1)))
            5L -> List(256) { regular }
            else -> listOf(regular, viewport)
        }
        return FontSizeCacheInfo(entries)
    }

    fun _font_remove_size_cache(font: RID, size: Vector2i) {
        if (_has(font) && size == Vector2i(16, 0)) advances.clear()
    }

    fun _font_clear_size_cache(font: RID) {
        if (_has(font)) advances.clear()
    }

    fun _font_set_kerning(font: RID, size: Long, pair: Vector2i, offset: Vector2) {
        if (_has(font) && size == 16L) kerning[pair] = offset
    }

    fun _font_get_kerning(font: RID, size: Long, pair: Vector2i): Vector2 =
        if (_has(font) && size == 16L) kerning[pair] ?: Vector2(0.0, 0.0) else Vector2(0.0, 0.0)

    fun _font_get_kerning_list(font: RID, size: Long): List<Vector2i> =
        if (_has(font) && size == 16L) kerning.keys.toList() else emptyList()

    fun _font_remove_kerning(font: RID, size: Long, pair: Vector2i) {
        if (_has(font) && size == 16L) kerning.remove(pair)
    }

    fun _font_clear_kerning_map(font: RID, size: Long) {
        if (_has(font) && size == 16L) kerning.clear()
    }
}

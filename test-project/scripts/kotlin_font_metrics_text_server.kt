package test.project

import godot.api.Font
import godot.api.FontFile
import godot.api.FontVariation
import godot.api.TextServer
import godot.api.TextServerExtension
import godot.api.VariantType
import godot.scripting.Color
import godot.scripting.FontFeatureOverrides
import godot.scripting.FontGlyphContours
import godot.scripting.FontGlyphContours.Contour
import godot.scripting.FontGlyphContours.Point
import godot.scripting.FontGlyphContours.Tag
import godot.scripting.FontSizeCacheInfo
import godot.scripting.FontSupportedFeatures
import godot.scripting.FontOpenTypeNames
import godot.scripting.FontVariationAxes
import godot.scripting.FontVariationAxes.Axis
import godot.scripting.FontVariationCoordinates
import godot.scripting.PackedColorArray
import godot.scripting.PackedInt32Array
import godot.scripting.RID
import godot.scripting.StringName
import godot.scripting.Vector2
import godot.scripting.Vector2i
import godot.scripting.Vector3i

class KotlinFontMetricsTextServer : TextServerExtension() {
    private var offered = RID(0L)
    private var active = false
    private var fontName = ""
    private var ascent = 0.0
    private var cacheTestMode = 0L
    private var glyphTestMode = 0L
    private var variationTestMode = 0L
    private var featureOverrides = FontFeatureOverrides()
    private var variationCoordinates = FontVariationCoordinates()
    private val advances = mutableMapOf<Long, Vector2>()
    private val kerning = mutableMapOf<Vector2i, Vector2>()

    private val languageOverrides = mutableMapOf<String, Boolean>()
    private val scriptOverrides = mutableMapOf<String, Boolean>()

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
        glyphTestMode = 0L
        variationTestMode = 0L
        featureOverrides = FontFeatureOverrides()
        variationCoordinates = FontVariationCoordinates()
        ascent = 0.0
        advances.clear()
        kerning.clear()
        languageOverrides.clear()
        scriptOverrides.clear()
    }

    fun _font_set_name(font: RID, name: String) {
        if (_has(font)) fontName = name
    }

    fun _font_get_name(font: RID): String = if (_has(font)) fontName else ""

    fun _font_set_language_support_override(font: RID, language: String, supported: Boolean) {
        if (_has(font) && language.isNotEmpty()) languageOverrides[language] = supported
    }

    fun _font_get_language_support_override(font: RID, language: String): Boolean =
        _has(font) && languageOverrides[language] == true

    fun _font_remove_language_support_override(font: RID, language: String) {
        if (_has(font)) languageOverrides.remove(language)
    }

    fun _font_get_language_support_overrides(font: RID): List<String> =
        if (_has(font)) languageOverrides.keys.toList() else emptyList()

    fun _font_set_script_support_override(font: RID, script: String, supported: Boolean) {
        if (_has(font) && script.isNotEmpty()) scriptOverrides[script] = supported
    }

    fun _font_get_script_support_override(font: RID, script: String): Boolean =
        _has(font) && scriptOverrides[script] == true

    fun _font_remove_script_support_override(font: RID, script: String) {
        if (_has(font)) scriptOverrides.remove(script)
    }

    fun _font_get_script_support_overrides(font: RID): List<StringName> =
        if (_has(font)) scriptOverrides.keys.map(::StringName) else emptyList()

    fun kotlin_font_coordinate_calls(primary: TextServer, font: RID): Boolean {
        val weight = 0x77676874L
        primary.fontSetVariationCoordinates(font, mapOf("slant" to -8L))
        val named = primary.fontGetVariationCoordinates(font) == mapOf("slant" to -8L)
        primary.fontSetVariationCoordinates(font, mapOf(weight to 615.5, "slant" to -8L))
        val mixed = primary.fontGetVariationCoordinates(font)
        val axes = fontSupportedVariationList(font)
        return named && mixed == mapOf(weight to 615.5, "slant" to -8L) &&
            axes[weight] == Vector3i(100, 900, 400) && axes[0x736c6e74L] == Vector3i(-12, 0, 0)
    }

    fun kotlin_refuse_font_coordinate_keys(primary: TextServer, font: RID): Boolean {
        val before = primary.fontGetVariationCoordinates(font)
        val tag = 0x77676874
        val rejectedKind = runCatching { primary.fontSetVariationCoordinates(font, mapOf(true to 500.0)) }.isFailure
        val rejectedDuplicate = runCatching {
            primary.fontSetVariationCoordinates(font, mapOf<Any, Any?>(tag to 500.0, tag.toLong() to 600.0))
        }.isFailure
        return rejectedKind && rejectedDuplicate && primary.fontGetVariationCoordinates(font) == before
    }

    fun kotlin_font_resource_calls(variation: FontVariation, file: FontFile, primary: TextServer, font: RID): Boolean {
        val weight = 0x77676874L
        val coordinates = mapOf<Any, Any?>(weight to 625.5, "slant" to -6L)
        val features = mapOf<Any, Any?>(0x6c696761L to 0L, "kerning" to 1L)
        variation.setVariationOpentype(coordinates)
        variation.setOpentypeFeatures(features)
        if (!kotlin_font_resource_matches(variation)) return false
        variation.variationOpentype = emptyMap()
        variation.opentypeFeatures = emptyMap()
        if (variation.getVariationOpentype().isNotEmpty() || variation.getOpentypeFeatures().isNotEmpty()) return false
        variation.variationOpentype = coordinates.mapKeys { it.key }
        variation.opentypeFeatures = features.mapKeys { it.key }
        file.setVariationCoordinates(0L, coordinates)
        primary.fontSetOpentypeFeatureOverrides(font, features)
        return kotlin_font_resource_matches(variation) && file.getVariationCoordinates(0L) == coordinates &&
            primary.fontGetOpentypeFeatureOverrides(font) == features
    }

    fun kotlin_variable_font_axes(primary: TextServer, file: Font, variation: Font, fontRid: RID): Boolean {
        val expected = mapOf(0x77676874L to Vector3i(100, 900, 400))
        val baseAxes = file.getSupportedVariationList()
        val variationAxes = variation.getSupportedVariationList()
        return baseAxes == expected && variationAxes == expected && primary.fontSupportedVariationList(fontRid) == expected
    }

    fun kotlin_find_font_variation(font: Font, weight: Double, spacing: Long): RID {
        val values = mutableMapOf(0x77676874L to FontVariationCoordinates.Coordinate.Floating(weight))
        val coordinates = FontVariationCoordinates(tags = values)
        values.clear()
        return font.findVariationWithCoordinates(coordinates, spacingTop = spacing)
    }

    fun kotlin_find_font_variation_name(font: Font, name: String, weight: Double): RID =
        font.findVariation(mapOf(name to weight))

    fun kotlin_refuse_font_variation_lookup(font: Font): Boolean {
        val weight = 0x77676874L
        val coordinate = FontVariationCoordinates.Coordinate.Integer(700)
        val malformedTags = listOf(-1L, UInt.MAX_VALUE.toLong() + 1L).map { tag ->
            FontVariationCoordinates(tags = mapOf(weight to coordinate, tag to coordinate))
        }
        val malformedNumbers = listOf(Double.NaN, Double.POSITIVE_INFINITY, 1e300).map {
            FontVariationCoordinates(tags = mapOf(weight to FontVariationCoordinates.Coordinate.Floating(it)))
        }
        val malformedName = FontVariationCoordinates(tags = mapOf(weight to coordinate), names = mapOf("bad\u0000name" to coordinate))
        return (malformedTags + malformedNumbers + malformedName).all {
            runCatching { font.findVariationWithCoordinates(it) }.exceptionOrNull() is IllegalArgumentException
        }
    }

    fun kotlin_font_resource_matches(variation: FontVariation): Boolean =
        variation.variationOpentype == mapOf(0x77676874L to 625.5, "slant" to -6L) &&
            variation.opentypeFeatures == mapOf(0x6c696761L to 0L, "kerning" to 1L)

    fun kotlin_refuse_font_resource_keys(variation: FontVariation): Boolean {
        val tag = 0x77676874
        val duplicate = runCatching {
            variation.variationOpentype = mapOf<Any?, Any?>(tag to 500.0, tag.toLong() to 600.0)
        }.isFailure
        val wrongKind = runCatching { variation.opentypeFeatures = mapOf(null to 0L) }.isFailure
        return duplicate && wrongKind && kotlin_font_resource_matches(variation)
    }

    fun kotlin_variation_test_mode(mode: Long) {
        variationTestMode = mode
    }

    fun _font_set_variation_coordinates(font: RID, coordinates: FontVariationCoordinates) {
        if (_has(font)) variationCoordinates = coordinates
    }

    fun _font_get_variation_coordinates(font: RID): FontVariationCoordinates =
        if (_has(font)) variationCoordinates else FontVariationCoordinates()

    fun kotlin_custom_font_coordinates_match(font: RID): Boolean {
        val expected = mapOf<Any, Any?>(0x77676874L to 650.25, "slant" to -7L, 0x63617365L to 9007199254740993L)
        fontSetVariationCoordinates(font, expected)
        return fontGetVariationCoordinates(font) == expected
    }

    fun _font_supported_feature_list(font: RID): FontSupportedFeatures {
        if (!_has(font)) return FontSupportedFeatures(emptyMap())
        val source = mutableMapOf(
            0x6c696761u to FontSupportedFeatures.Feature(VariantType.BOOL, false, "合字 🧪"),
            UInt.MAX_VALUE to FontSupportedFeatures.Feature(VariantType.INT, true),
        )
        val snapshot = FontSupportedFeatures(source)
        source.clear()
        return snapshot
    }

    fun kotlin_font_supported_features_match(primary: TextServer, font: Font, stockRid: RID, customRid: RID): Boolean {
        val generated = fontSupportedFeatureList(customRid)
        val stock = font.getSupportedFeatureList()
        return generated == mapOf(
            0x6c696761L to mapOf("type" to 1L, "hidden" to false, "label" to "合字 🧪"),
            4294967295L to mapOf("type" to 2L, "hidden" to true),
        ) && stock.isNotEmpty() && stock.keys.all { it is Long } &&
            stock == primary.fontSupportedFeatureList(stockRid)
    }

    fun _font_get_ot_name_strings(font: RID): FontOpenTypeNames {
        if (!_has(font)) return FontOpenTypeNames(emptyMap())
        val japanese = mutableMapOf("family_name" to "字形")
        val languages = mutableMapOf(
            "en" to mapOf("family_name" to "Fixture", "sample_text" to "Aa 🧪"),
            "ja" to japanese,
        )
        val snapshot = FontOpenTypeNames(languages)
        japanese["family_name"] = "changed"
        languages.clear()
        return snapshot
    }

    fun kotlin_font_names_matches(font: RID): Boolean = fontGetOtNameStrings(font) == mapOf(
        "en" to mapOf("family_name" to "Fixture", "sample_text" to "Aa 🧪"),
        "ja" to mapOf("family_name" to "字形"),
    )

    fun _font_supported_variation_list(font: RID): FontVariationAxes {
        if (!_has(font)) return FontVariationAxes(emptyList())
        val weight = Axis(0x77676874, 100, 900, 400)
        val slant = Axis(0x736c6e74, -12, 0, 0)
        val axes = when (variationTestMode) {
            1L -> listOf(weight, slant.copy(minimum = 1))
            2L -> listOf(weight, slant.copy(default = -13))
            3L -> listOf(weight, weight.copy(default = 500))
            4L -> List(257) { weight.copy(tag = weight.tag + it) }
            5L -> List(256) { weight.copy(tag = weight.tag + it) }
            else -> listOf(weight, slant)
        }
        return FontVariationAxes(axes)
    }

    fun _font_set_opentype_feature_overrides(font: RID, overrides: FontFeatureOverrides) {
        if (_has(font)) featureOverrides = overrides
    }

    fun _font_get_opentype_feature_overrides(font: RID): FontFeatureOverrides =
        if (_has(font)) featureOverrides else FontFeatureOverrides()

    fun _font_set_ascent(font: RID, size: Long, value: Double) {
        if (_has(font) && size == 16L && value.isFinite()) ascent = value
    }

    fun _font_get_ascent(font: RID, size: Long): Double = if (_has(font) && size == 16L) ascent else 0.0

    fun _font_set_glyph_advance(font: RID, size: Long, glyph: Long, advance: Vector2) {
        if (_has(font) && size == 16L && glyph >= 0L) advances[glyph] = advance
    }

    fun _font_get_glyph_advance(font: RID, size: Long, glyph: Long): Vector2 =
        if (_has(font) && size == 16L) advances[glyph] ?: Vector2(0.0, 0.0) else Vector2(0.0, 0.0)

    fun _font_get_size_cache_list(font: RID): List<Vector2i> =
        if (_has(font) && advances.isNotEmpty()) listOf(Vector2i(16, 0)) else emptyList()

    fun _font_get_glyph_list(font: RID, size: Vector2i): PackedInt32Array =
        PackedInt32Array(if (_has(font) && size == Vector2i(16, 0)) advances.keys.map(Long::toInt) else emptyList())

    fun _font_get_supported_glyphs(font: RID): PackedInt32Array =
        PackedInt32Array(if (_has(font)) listOf(65, 79, 0x1F3AE) else emptyList())

    fun _font_get_texture_offsets(font: RID, size: Vector2i, texture: Long): PackedInt32Array =
        PackedInt32Array(if (_has(font) && size == Vector2i(16, 0) && texture == 0L) listOf(0, 16, 32) else emptyList())

    fun _font_get_palette_colors(font: RID, index: Long): PackedColorArray =
        PackedColorArray(if (_has(font) && index == 1L)
            listOf(Color(2.0, 0.25, 0.5, 0.125), Color(0.0, 0.75, 1.0, 1.0)) else emptyList())

    fun kotlin_glyph_test_mode(mode: Long) {
        glyphTestMode = mode
    }

    private fun point(x: Double, y: Double, tag: Tag = Tag.ON): Point = Point(Vector2(x, y), tag)

    fun _font_get_glyph_contours(font: RID, size: Long, index: Long): FontGlyphContours {
        if (!_has(font) || size != 16L) return FontGlyphContours(emptyList(), false)
        if (index == 79L) {
            val quadratic = Contour(listOf(point(0.0, 2.0, Tag.QUADRATIC_CONTROL),
                point(0.0, 0.0), point(4.0, 0.0), point(4.0, 2.0, Tag.QUADRATIC_CONTROL)))
            val cubic = Contour(listOf(point(6.0, 0.0), point(8.0, 0.0, Tag.CUBIC_CONTROL),
                point(8.0, 4.0, Tag.CUBIC_CONTROL), point(6.0, 4.0)))
            return FontGlyphContours(listOf(quadratic, cubic), false)
        }
        if (index != 65L) return FontGlyphContours(emptyList(), false)
        val origin = point(0.0, 0.0)
        val triangle = Contour(listOf(origin, point(8.0, 0.0), point(0.0, 6.0)))
        val extra = when (glyphTestMode) {
            1L -> Contour(listOf(point(Double.MAX_VALUE, 0.0)))
            2L -> Contour(listOf(origin, point(1.0, 1.0, Tag.CUBIC_CONTROL), point(2.0, 0.0)))
            3L -> Contour(emptyList())
            4L -> Contour(listOf(origin, point(1.0, 0.0, Tag.QUADRATIC_CONTROL),
                point(2.0, 0.0, Tag.CUBIC_CONTROL), point(3.0, 0.0, Tag.CUBIC_CONTROL), point(4.0, 0.0)))
            5L -> Contour(List(4094) { origin })
            6L -> Contour(List(4093) { origin })
            7L -> Contour(listOf(point(1.0, 0.0, Tag.CUBIC_CONTROL), point(2.0, 0.0, Tag.CUBIC_CONTROL),
                point(4.0, 0.0), origin))
            else -> null
        }
        return FontGlyphContours(listOfNotNull(triangle, extra), true)
    }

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

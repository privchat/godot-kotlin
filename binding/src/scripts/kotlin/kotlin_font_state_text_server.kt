// P5-350 (matrix 1.15) — the font-metadata half of `TextServerExtension`: the 47 virtuals this class declares, taken
// from the accessor block at `servers/text/text_server_extension.cpp:518-1173` (weight, stretch, style, the four
// rasterizer enums, spacing, the boolean raster flags, the double metrics, the font transform, the palette table).
// Every one of them is the same four-line shim, and its shape is what makes this family worth driving:
// `int64_t ret = 400; GDVIRTUAL_CALL(_font_get_weight, p_font_rid, ret); return ret;` (:566-570) — the return slot is
// seeded with a hard-coded default and the script is asked to *overwrite* it. So a call has three distinguishable
// outcomes and this class is built to separate all three:
//  * the script's own answer (the table value, or the table's empty answer before anything was set);
//  * the engine's seed, which is what the caller sees when the name is absent from the script's virtual table
//    entirely. Seven of the 47 rows are those where the seed and this class's answered-empty value differ, and those
//    seven are what make "answered empty" separable from "never answered": `weight` 400 (:567) against 0,
//    `stretch` 100 (:577) against 0, `face_count` 1 (:537) against this class's 3,
//    `keep_rounding_remainders` true (:774) against false, `oversampling` -1.0 (:834) against 0.0,
//    `transform` the identity rather than the zero matrix (:814), and `palette_count`'s seed 0 (:713) against this
//    class's constant 2. Every other row's seed *is* the type's zero — `antialiasing` FONT_ANTIALIASING_NONE (:603),
//    `hinting` HINTING_NONE (:754), `subpixel_positioning` SUBPIXEL_POSITIONING_DISABLED (:764),
//    `fixed_size_scale_mode` FIXED_SIZE_SCALE_DISABLE
//    (:673), `style` 0 (:547), `style_name` empty (:557), `spacing` 0 (:794), `palette_custom_colors` empty (:734) — so
//    for those names only a written value tells the two outcomes apart, which is why the driver writes every row;
//  * the seed while the name *is* declared, which the driver treats as a failure rather than a default: the answering
//    fixture declares every name in the table, so a seed here means the call never reached the script. The binding's
//    shutdown counters make that visible from outside (`table_miss`, `err_invalid_method`) even though the driver can
//    only assert the values the script itself recorded.
// The quiet twin, `kotlin_font_state_quiet_text_server.kt`, is the fixture that produces the second outcome on purpose:
// same lifecycle, none of the 47 names, so every seed above is observable in one driver pass.
//
// Two fonts are offered rather than one, because `first`/`second` is what makes the tables prove isolation: a setter
// on one must not move the other's answer, which a single-font fixture cannot distinguish from a global variable.
// The RIDs themselves belong to the primary interface (`primary.create_font()` in the driver, offered through
// `kotlin_offer_font`) exactly as in the font-metrics provider: this class hands out a borrowed handle and never owns
// or frees it, so `TextServerAdvanced` still holds the real font data and the driver can read the *same* RID through
// `primary` to show that nothing the scripted setter was given landed in the native font.
//
// Excluded from this family, with the reason:
//  * `_font_get_global_oversampling` / `_font_set_global_oversampling` — their shims never reach a virtual:
//    `return 1.0;` (:1176-1178) and `// NOP` (:1180-1182), inside `#ifndef DISABLE_DEPRECATED` at :1175, with the
//    virtuals themselves only bound at :253-254; the census files both under `bound-not-called` accordingly. Nothing a
//    script declares can be observed through them.
//  * `_font_set_data_ptr` (`void(RID, int, int)` at :522) — the second `int` is a `GDExtensionPtr<const uint8_t>`
//    `native_ptr.h:68-74` is `struct GDExtensionPtr` with `operator Variant() const { return uint64_t(data); }`, and
//    :78-82 maps it to `Variant::INT` with `PROPERTY_HINT_INT_IS_POINTER`. A script would have to write through that
//    address, which belongs with the pointer-out-argument families (`_get_packet`, `_mix`, `_set_vertex`).
//  * `_font_set_data` (`PackedByteArray`, :518) is a real answer path but has no getter to read it back, so it is a
//    write-only cell; kept out to keep every cell here two-sided.
//  * the glyph/texture/shaping halves of the family (`_font_get_glyph_*`, `_font_*_texture_*`, `_shaped_text_*`) are
//    separate batches: they key on `Vector2i` sizes and glyph indices and, for the texture pair, return an `Image`
//    the driver would have to construct.
package test.project

import godot.api.TextServer
import godot.api.TextServerExtension
import godot.scripting.Color
import godot.scripting.PackedColorArray
import godot.scripting.RID
import godot.scripting.Transform2D

class KotlinFontStateTextServer : TextServerExtension() {
    private var first = RID(0L)
    private var second = RID(0L)
    private val a = HashMap<String, Any?>()
    private val b = HashMap<String, Any?>()
    private var queue = mutableListOf<RID>()
    private var asked = mutableListOf<String>()
    private var sets = 0L
    private var gets = 0L
    private var refused = 0L

    fun kotlin_offer_font(font: RID) {
        queue.add(font)
    }

    fun kotlin_clear_ledger() {
        asked.clear()
        sets = 0L
        gets = 0L
        refused = 0L
    }

    fun kotlin_state(): String = "script=KotlinFontStateTextServer first=${first.isValid} second=${second.isValid} " +
        "pending=${queue.size} sets=$sets gets=$gets refused=$refused"

    // The ledger is the ordered list of names touched since the last `kotlin_clear_ledger()`, with `=` marking a
    // setter, so the driver can assert that a read did not answer a write and that one font's write never appeared on
    // the other's row. Quoting each token keeps `asked=` (nothing) distinct from `asked='weight'`.
    fun kotlin_ledger(): String = "asked=${asked.joinToString(";") { "'$it'" }}"

    private fun table(font: RID): HashMap<String, Any?>? = when (font) {
        first -> a
        second -> b
        else -> null
    }

    private fun owns(font: RID): Boolean = table(font) != null

    private fun longOf(name: String, font: RID): Long = (table(font)?.get(name) as? Long) ?: 0L

    private fun doubleOf(name: String, font: RID): Double = (table(font)?.get(name) as? Double) ?: 0.0

    private fun boolOf(name: String, font: RID): Boolean = (table(font)?.get(name) as? Boolean) ?: false

    private fun stringOf(name: String, font: RID): String = (table(font)?.get(name) as? String) ?: ""

    // ---- lifecycle: the same borrowed-handle shape the font-metrics provider uses -------------------------------
    fun _get_name(): String = "Kotlin font state provider probe"

    fun _get_short_name(): String = "kotlin-font-state-probe"

    // Two slots only. The third handle a caller asks for is answered invalid, which is what lets the driver tell
    // "the provider refused" apart from "the provider handed back a handle it does not track".
    fun _create_font(): RID {
        val font = queue.removeFirstOrNull() ?: RID(0L)
        if (!font.isValid) {
            refused++
            return RID(0L)
        }
        if (!first.isValid) {
            first = font
            return font
        }
        if (!second.isValid) {
            second = font
            return font
        }
        refused++
        return RID(0L)
    }

    fun _has(font: RID): Boolean = owns(font)

    fun _free_rid(font: RID) {
        if (font == first) {
            first = RID(0L)
            a.clear()
        }
        if (font == second) {
            second = RID(0L)
            b.clear()
        }
    }

    fun _cleanup() {
        first = RID(0L)
        second = RID(0L)
        a.clear()
        b.clear()
        queue.clear()
    }

    // ---- integers ---------------------------------------------------------------------------------------------
    fun _font_set_weight(font: RID, weight: Long) {
        table(font)?.let { it["weight"] = weight; sets++ }
        asked.add("weight=")
    }

    fun _font_get_weight(font: RID): Long {
        asked.add("weight")
        gets++
        return longOf("weight", font)
    }

    fun _font_set_stretch(font: RID, stretch: Long) {
        table(font)?.let { it["stretch"] = stretch; sets++ }
        asked.add("stretch=")
    }

    fun _font_get_stretch(font: RID): Long {
        asked.add("stretch")
        gets++
        return longOf("stretch", font)
    }

    fun _font_set_msdf_pixel_range(font: RID, msdf_pixel_range: Long) {
        table(font)?.let { it["msdf_range"] = msdf_pixel_range; sets++ }
        asked.add("msdf_range=")
    }

    fun _font_get_msdf_pixel_range(font: RID): Long {
        asked.add("msdf_range")
        gets++
        return longOf("msdf_range", font)
    }

    fun _font_set_msdf_size(font: RID, msdf_size: Long) {
        table(font)?.let { it["msdf_size"] = msdf_size; sets++ }
        asked.add("msdf_size=")
    }

    fun _font_get_msdf_size(font: RID): Long {
        asked.add("msdf_size")
        gets++
        return longOf("msdf_size", font)
    }

    fun _font_set_fixed_size(font: RID, fixed_size: Long) {
        table(font)?.let { it["fixed_size"] = fixed_size; sets++ }
        asked.add("fixed_size=")
    }

    fun _font_get_fixed_size(font: RID): Long {
        asked.add("fixed_size")
        gets++
        return longOf("fixed_size", font)
    }

    fun _font_set_face_index(font: RID, face_index: Long) {
        table(font)?.let { it["face_index"] = face_index; sets++ }
        asked.add("face_index=")
    }

    fun _font_get_face_index(font: RID): Long {
        asked.add("face_index")
        gets++
        return longOf("face_index", font)
    }

    // Read-only, and the one getter whose answer this class does not take from the table: the shim seeds it with 1
    // (:537) because a font with no face enumeration has exactly one face, so an owned font answers 3 to make the
    // scripted answer unmixable with both the seed and the foreign-font 0.
    fun _font_get_face_count(font: RID): Long {
        asked.add("face_count")
        gets++
        return if (owns(font)) 3L else 0L
    }

    fun _font_get_used_palette(font: RID): Long {
        asked.add("used_palette")
        gets++
        return longOf("used_palette", font)
    }

    fun _font_set_used_palette(font: RID, index: Long) {
        table(font)?.let { it["used_palette"] = index; sets++ }
        asked.add("used_palette=")
    }

    fun _font_get_palette_count(font: RID): Long {
        asked.add("palette_count")
        gets++
        return if (owns(font)) 2L else 0L
    }

    // The token carries the index because the driver reads one row per palette: `palette_name0` then `palette_name1`
    // is only distinguishable from a repeated `palette_name` if the ledger records which row was asked.
    fun _font_get_palette_name(font: RID, index: Long): String {
        asked.add("palette_name$index")
        gets++
        return stringOf("palette_name:$index", font)
    }

    // No engine setter hands a palette a name (`font_set_palette_name` does not exist on TextServer), so the row is
    // seeded through this host-side call and read back through the virtual: the pair still crosses both directions.
    fun kotlin_name_palette(font: RID, index: Long, name: String) {
        table(font)?.let { it["palette_name:$index"] = name }
    }

    fun _font_set_spacing(font: RID, spacing: TextServer.SpacingType, value: Long) {
        table(font)?.let { it["spacing:${spacing.value}"] = value; sets++ }
        asked.add("spacing${spacing.value}=")
    }

    fun _font_get_spacing(font: RID, spacing: TextServer.SpacingType): Long {
        asked.add("spacing${spacing.value}")
        gets++
        return longOf("spacing:${spacing.value}", font)
    }

    // ---- strings ----------------------------------------------------------------------------------------------
    fun _font_set_style_name(font: RID, name_style: String) {
        table(font)?.let { it["style_name"] = name_style; sets++ }
        asked.add("style_name=")
    }

    fun _font_get_style_name(font: RID): String {
        asked.add("style_name")
        gets++
        return stringOf("style_name", font)
    }

    // ---- booleans ---------------------------------------------------------------------------------------------
    fun _font_set_keep_rounding_remainders(font: RID, keep_rounding_remainders: Boolean) {
        table(font)?.let { it["keep_rounding"] = keep_rounding_remainders; sets++ }
        asked.add("keep_rounding=")
    }

    // The asymmetric one: the shim seeds `true` (:774), so an owned font that was never set answers `false` and the
    // driver sees three distinct values across the three shapes (answered-false, seeded-true, unowned-false).
    fun _font_get_keep_rounding_remainders(font: RID): Boolean {
        asked.add("keep_rounding")
        gets++
        return boolOf("keep_rounding", font)
    }

    fun _font_set_generate_mipmaps(font: RID, generate_mipmaps: Boolean) {
        table(font)?.let { it["mipmaps"] = generate_mipmaps; sets++ }
        asked.add("mipmaps=")
    }

    fun _font_get_generate_mipmaps(font: RID): Boolean {
        asked.add("mipmaps")
        gets++
        return boolOf("mipmaps", font)
    }

    fun _font_set_multichannel_signed_distance_field(font: RID, msdf: Boolean) {
        table(font)?.let { it["msdf"] = msdf; sets++ }
        asked.add("msdf=")
    }

    fun _font_is_multichannel_signed_distance_field(font: RID): Boolean {
        asked.add("msdf")
        gets++
        return boolOf("msdf", font)
    }

    // ---- doubles ----------------------------------------------------------------------------------------------
    fun _font_set_embolden(font: RID, strength: Double) {
        table(font)?.let { it["embolden"] = strength; sets++ }
        asked.add("embolden=")
    }

    fun _font_get_embolden(font: RID): Double {
        asked.add("embolden")
        gets++
        return doubleOf("embolden", font)
    }

    fun _font_set_baseline_offset(font: RID, baseline_offset: Double) {
        table(font)?.let { it["baseline"] = baseline_offset; sets++ }
        asked.add("baseline=")
    }

    fun _font_get_baseline_offset(font: RID): Double {
        asked.add("baseline")
        gets++
        return doubleOf("baseline", font)
    }

    fun _font_set_oversampling(font: RID, oversampling: Double) {
        table(font)?.let { it["oversampling"] = oversampling; sets++ }
        asked.add("oversampling=")
    }

    // Seeded with -1.0 (:834), the engine's "inherit the global level" sentinel, so the answered-empty 0.0 is itself
    // an observable difference from the shim.
    fun _font_get_oversampling(font: RID): Double {
        asked.add("oversampling")
        gets++
        return doubleOf("oversampling", font)
    }

    // ---- enums and the bitfield -------------------------------------------------------------------------------
    fun _font_set_antialiasing(font: RID, antialiasing: TextServer.FontAntialiasing) {
        table(font)?.let { it["antialiasing"] = antialiasing.value; sets++ }
        asked.add("antialiasing=")
    }

    fun _font_get_antialiasing(font: RID): TextServer.FontAntialiasing =
        TextServer.FontAntialiasing(longOf("antialiasing", font).also { asked.add("antialiasing"); gets++ })

    fun _font_set_hinting(font: RID, hinting: TextServer.Hinting) {
        table(font)?.let { it["hinting"] = hinting.value; sets++ }
        asked.add("hinting=")
    }

    fun _font_get_hinting(font: RID): TextServer.Hinting =
        TextServer.Hinting(longOf("hinting", font).also { asked.add("hinting"); gets++ })

    fun _font_set_subpixel_positioning(font: RID, subpixel_positioning: TextServer.SubpixelPositioning) {
        table(font)?.let { it["subpixel"] = subpixel_positioning.value; sets++ }
        asked.add("subpixel=")
    }

    fun _font_get_subpixel_positioning(font: RID): TextServer.SubpixelPositioning =
        TextServer.SubpixelPositioning(longOf("subpixel", font).also { asked.add("subpixel"); gets++ })

    // One of the four `is_required` members of this family (`_font_set_fixed_size` and both `fixed_size_scale_mode`
    // halves), so a provider that leaves it out is not a complete TextServerExtension.
    fun _font_set_fixed_size_scale_mode(font: RID, fixed_size_scale_mode: TextServer.FixedSizeScaleMode) {
        table(font)?.let { it["fixed_size_scale_mode"] = fixed_size_scale_mode.value; sets++ }
        asked.add("fss_mode=")
    }

    fun _font_get_fixed_size_scale_mode(font: RID): TextServer.FixedSizeScaleMode =
        TextServer.FixedSizeScaleMode(longOf("fixed_size_scale_mode", font).also { asked.add("fss_mode"); gets++ })

    fun _font_set_style(font: RID, style: TextServer.FontStyle) {
        table(font)?.let { it["style"] = style.value; sets++ }
        asked.add("style=")
    }

    fun _font_get_style(font: RID): TextServer.FontStyle =
        TextServer.FontStyle(longOf("style", font).also { asked.add("style"); gets++ })

    // ---- the two shapes this family is first to carry through a virtual ---------------------------------------
    // `Transform2D`: proven as a property and a method argument (`break_store.kt` assigns it through a math setter),
    // never as a virtual slot. The shim seeds the identity, so the answered-empty zero transform separates the two.
    fun _font_set_transform(font: RID, transform: Transform2D) {
        table(font)?.let { it["transform"] = transform; sets++ }
        asked.add("transform=")
    }

    fun _font_get_transform(font: RID): Transform2D {
        asked.add("transform")
        gets++
        return (table(font)?.get("transform") as? Transform2D) ?: Transform2D(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    }

    // `PackedColorArray` in a virtual is already proven by the metrics provider's `_font_get_palette_colors`
    // (kotlin_font_metrics_text_server.kt:303), so this half of the pair is a repeat of a known shape on a new name.
    fun _font_set_palette_custom_colors(font: RID, colors: PackedColorArray) {
        table(font)?.let { it["palette_colors"] = colors.values; sets++ }
        asked.add("palette_colors=")
    }

    fun _font_get_palette_custom_colors(font: RID): PackedColorArray {
        asked.add("palette_colors")
        gets++
        val stored = table(font)?.get("palette_colors") as? List<Color>
        return PackedColorArray(stored ?: emptyList())
    }
}

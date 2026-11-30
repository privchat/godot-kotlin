package test.project

import godot.api.TextServer
import godot.api.TextServerExtension
import godot.scripting.PackedFloat32Array
import godot.scripting.PackedInt32Array
import godot.scripting.PackedVector2Array
import godot.scripting.RID
import godot.scripting.Vector2

class KotlinLocaleTextServer : TextServerExtension() {
    private var offered = RID(0L)
    private var selectionMode = 0

    fun kotlin_offer_shaped(value: RID) {
        offered = value
    }

    fun kotlin_selection_mode(value: Int) {
        selectionMode = value
    }

    fun _shaped_text_get_selection(shaped: RID, start: Long, end: Long): PackedVector2Array {
        if (!offered.isValid || offered != shaped || start != 1L || end != 4L) return PackedVector2Array(emptyList())
        val first = Vector2(-2.0, 1.25)
        val second = Vector2(4.0, 9.5)
        return PackedVector2Array(when (selectionMode) {
            1 -> listOf(first, Vector2(Double.NaN, 9.5))
            2 -> listOf(first, Vector2(0.0, Double.MAX_VALUE))
            3 -> listOf(first, Vector2(9.0, 8.0))
            4 -> List(4097) { first }
            else -> listOf(first, second)
        })
    }

    fun _shaped_text_get_line_breaks_adv(
        shaped: RID, widths: PackedFloat32Array, start: Long, once: Boolean, flags: TextServer.LineBreakFlag,
    ): PackedInt32Array =
        if (offered.isValid && offered == shaped && widths.values == listOf(8.5F, 16.25F) &&
            start == 1L && once && flags.value == 3L) PackedInt32Array(listOf(1, 3, 3, 6))
        else PackedInt32Array(emptyList())

    fun _shaped_text_get_character_breaks(shaped: RID): PackedInt32Array =
        if (offered.isValid && offered == shaped) PackedInt32Array(listOf(1, 2, 4, 5, 6))
        else PackedInt32Array(emptyList())

    fun kotlin_state(): String = "script=KotlinLocaleTextServer"

    fun _get_name(): String = "Kotlin locale provider probe"
    fun _get_short_name(): String = "kotlin-locale-probe"

    fun _is_locale_right_to_left(locale: String): Boolean = locale == "ar"

    fun _format_number(number: String, language: String): String =
        if (language == "ar" && number == "12.5") "١٢٫٥" else number

    fun _parse_number(number: String, language: String): String =
        if (language == "ar" && number == "١٢٫٥") "12.5" else number

    fun _percent_sign(language: String): String = if (language == "ar") "٪" else "%"

    fun _string_to_upper(value: String, language: String): String =
        if (language == "tr" && value == "istanbul") "İSTANBUL" else value

    fun _string_to_lower(value: String, language: String): String =
        if (language == "tr" && value == "İSTANBUL") "istanbul" else value

    fun _string_get_word_breaks(value: String, language: String, charsPerLine: Long): PackedInt32Array =
        if (value == "雪a b雪" && language == "ja" && charsPerLine == 2L) PackedInt32Array(listOf(0, 2, 3, 5))
        else PackedInt32Array(emptyList())
}

package test.project

import godot.api.TextServerExtension
import godot.scripting.PackedInt32Array

class KotlinLocaleTextServer : TextServerExtension() {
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

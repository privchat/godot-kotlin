// Matrix 3.9 (P5-181) — an EditorTranslationParserPlugin in Kotlin, registered by kotlin_translation_host.kt. When the
// editor generates a translation template (Project Settings → Localization → Template generation), it asks the
// registered parsers which extensions they read (`_get_recognized_extensions`: `ktr`), hands each listed `.ktr` source
// to `_parse_file` — which answers one entry per line, `msgid|msgctxt|plural|comment` — and offers every custom parser
// the whole list once (`_customize_strings`). Both cross as `List<List<String>>`, the binding's one nested spelling: a
// typed `Array[PackedStringArray]` (P5-187). The argument is a snapshot and the engine keeps what is returned
// (P5-186: editor_translation_parser.cpp:93-108), so this parser edits by returning: it upper-cases `bye-kotlin`,
// appends one entry of its own, and returns nothing at all when a source asks for `drop-all`.
package test.project

import godot.api.EditorTranslationParserPlugin
import godot.api.FileAccess
import godot.scripting.Tool

@Tool
class KotlinTranslationParser : EditorTranslationParserPlugin() {
    fun _get_recognized_extensions(): List<String> {
        PipelineLog.note("tr:extensions")
        return listOf("ktr")
    }

    fun _parse_file(path: String): List<List<String>> {
        val entries = FileAccess.getFileAsString(path).lines().filter { it.isNotBlank() }.map { line ->
            val fields = line.split("|")
            List(4) { fields.getOrElse(it) { "" } }
        }
        PipelineLog.note("tr:parse:$path entries=${entries.size}")
        return entries
    }

    fun _customize_strings(strings: List<List<String>>): List<List<String>> {
        PipelineLog.note("tr:customize given=${strings.size}")
        if (strings.any { it.firstOrNull() == "drop-all" }) {
            PipelineLog.note("tr:customize dropped all")
            return emptyList()
        }
        val edited = strings.map { row -> if (row.firstOrNull() == "bye-kotlin") listOf("BYE-KOTLIN") + row.drop(1) else row }
        return edited + listOf(listOf("from-customize", "", "", "added by _customize_strings"))
    }

    fun kotlin_state(): String = "script=KotlinTranslationParser"
}

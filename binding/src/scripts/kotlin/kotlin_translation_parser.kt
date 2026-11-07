// Matrix 3.9 (P5-181) — an EditorTranslationParserPlugin in Kotlin, registered by kotlin_translation_host.kt. When the
// editor generates a translation template (Project Settings → Localization → Template generation), it asks the
// registered parsers which extensions they read (`_get_recognized_extensions`: `ktr`), hands each listed `.ktr` source
// to `_parse_file` — which answers one entry per line, `msgid|msgctxt|plural|comment` — and offers every custom parser
// the whole list once (`_customize_strings`). That last call is this binding's boundary: its argument is an Array of
// PackedStringArray, a nested container the script argument reader refuses (`container_fail`), so the engine's call
// ends before this method runs and the list stays as parsed — verify-editor-translation shows it next to a GDScript twin.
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

    fun _parse_file(path: String): Any? {
        val entries = FileAccess.getFileAsString(path).lines().filter { it.isNotBlank() }.map { line ->
            val fields = line.split("|")
            List(4) { fields.getOrElse(it) { "" } }
        }
        PipelineLog.note("tr:parse:$path entries=${entries.size}")
        return entries
    }

    fun _customize_strings(strings: Any?): Any? {
        val given = (strings as? List<*>).orEmpty().map { entry -> (entry as? List<*>).orEmpty().map { it.toString() } }
        PipelineLog.note("tr:customize given=${given.size}")
        return given + listOf(listOf("from-customize", "", "", "added by _customize_strings"))
    }

    fun kotlin_state(): String = "script=KotlinTranslationParser"
}

package test.project

import godot.api.EditorTranslationParserPlugin
import godot.api.OS
import godot.scripting.Tool

@Tool
class KotlinTranslationRowGuard : EditorTranslationParserPlugin() {
    private var calls = 0

    fun _customize_strings(strings: List<List<String>>): List<List<String>> {
        calls++
        return when (OS.getEnvironment("GODOT_KOTLIN_TRANSLATION_ROW_CASE")) {
            "valid" -> changedOnSecondRead(strings)
            "recovered" -> strings + listOf(addition)
            "context-empty" -> strings + listOf(listOf("", "intentional context"))
            "empty-row" -> listOf(emptyList(), listOf("partial-change"))
            "empty-id" -> listOf(listOf(""), listOf("partial-change"))
            else -> emptyList()
        }
    }

    private val addition = listOf("added-message", "menu", "added-messages", "guard witness")

    private fun changedOnSecondRead(strings: List<List<String>>): List<List<String>> {
        val changedRow = object : AbstractList<String>() {
            private var idReads = 0
            override val size: Int get() = addition.size

            override fun get(index: Int): String {
                if (index == 0) idReads++
                return if (idReads > 1) "" else addition[index]
            }
        }
        return object : AbstractList<List<String>>() {
            private var editedRowReads = 0
            override val size: Int get() = strings.size + 1

            override fun get(index: Int): List<String> {
                if (index != strings.size) return strings[index]
                editedRowReads++
                return if (editedRowReads == 1) changedRow else listOf("")
            }
        }
    }

    fun dispatched(): Boolean = calls == 1
}

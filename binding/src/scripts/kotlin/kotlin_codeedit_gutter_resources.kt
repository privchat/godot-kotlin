package test.project

import godot.api.CodeEdit
import godot.api.VariantType
import godot.scripting.Node
import godot.scripting.PackedArray
import godot.scripting.RefCounted
import godot.scripting.getOwnedLineGutterMetadata

class KotlinCodeeditGutterResources : Node() {
    fun clear_icon(editor: CodeEdit, line: Long, gutter: Long) = editor.setLineGutterIcon(line, gutter, null)

    fun metadata_cycle(editor: CodeEdit, line: Long, gutter: Long, diagnosticId: Long): Boolean {
        val metadata = editor.getOwnedLineGutterMetadata(this, line, gutter) as? Map<*, *> ?: return false
        val diagnostic = metadata["detail"] as? RefCounted ?: return false
        try {
            val range = metadata["range"] as? PackedArray
            editor.setLineGutterMetadata(line, gutter, null)
            return diagnostic === metadata["repeat"] && diagnostic.ownsReference &&
                diagnostic.instanceId == diagnosticId && range?.variantType == VariantType.PACKED_INT32_ARRAY &&
                range == listOf(2L, 8L) && editor.getOwnedLineGutterMetadata(this, line, gutter) == null
        } finally {
            diagnostic.release()
        }
    }

    fun reject_invalid(editor: CodeEdit, line: Long, gutter: Long): Boolean {
        val offset = 1L shl 32
        val invalid = listOf(
            runCatching { editor.setLineGutterIcon(line + offset, gutter, null) },
            runCatching { editor.setLineGutterIcon(line, gutter + offset, null) },
            runCatching { editor.getOwnedLineGutterMetadata(this, line + offset, gutter) },
            runCatching { editor.getOwnedLineGutterMetadata(this, line, gutter + offset) },
            runCatching { editor.getOwnedLineGutterMetadata(this, -1L, gutter) },
            runCatching { editor.getOwnedLineGutterMetadata(this, line, editor.getGutterCount()) },
        ).all { it.exceptionOrNull() is IllegalArgumentException }
        val legacy = runCatching { editor.getLineGutterMetadata(line, gutter) }.exceptionOrNull()
        return invalid && legacy is IllegalStateException && legacy.message?.contains("RefCounted") == true
    }
}

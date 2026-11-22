package godot.scripting

import godot.api.Thread
import godot.binding.withBindingLock

/**
 * Text metadata for a synchronous EditorResourcePreviewGenerator callback.
 *
 * This object holds a detached snapshot. Edits become visible to Godot together when the
 * callback returns a live native ImageTexture. A refused edit discards the whole update.
 * Retaining the object does not retain any engine handle or permission to write.
 */
class PreviewMetadata internal constructor(internal val initial: Map<String, String>) {
    private var pending: MutableMap<String, String>? = initial.toMutableMap()

    operator fun get(name: String): String? = withBindingLock { pending?.get(name) ?: initial[name] }

    fun put(name: String, value: String): Boolean {
        if (withBindingLock { pending == null } || !Thread.isMainThread()) return false
        return withBindingLock {
            val current = pending ?: return@withBindingLock false
            current[name] = value
            if (validPreviewMetadata(current)) return@withBindingLock true
            pending = null
            false
        }
    }

    internal fun finish(): Map<String, String>? = withBindingLock {
        val result = pending
        pending = null
        result
    }
}

internal const val PREVIEW_METADATA_MAX_FIELDS = 32
internal const val PREVIEW_METADATA_MAX_NAME_POINTS = 128
internal const val PREVIEW_METADATA_MAX_VALUE_BYTES = 4096
private const val MAX_PREVIEW_METADATA_BYTES = 16 * 1024

internal fun validPreviewMetadata(fields: Map<String, String>): Boolean {
    if (fields.size > PREVIEW_METADATA_MAX_FIELDS) return false
    var total = 0
    for ((name, value) in fields) {
        if (name.isEmpty() || name.length > PREVIEW_METADATA_MAX_NAME_POINTS * 2 ||
            value.length > PREVIEW_METADATA_MAX_VALUE_BYTES || '\u0000' in name || '\u0000' in value
        ) return false
        val nameBytes = previewUtf8(name) ?: return false
        val valueBytes = previewUtf8(value) ?: return false
        val namePoints = nameBytes.count { (it.toInt() and 0xc0) != 0x80 }
        if (namePoints > PREVIEW_METADATA_MAX_NAME_POINTS || valueBytes.size > PREVIEW_METADATA_MAX_VALUE_BYTES) return false
        total += nameBytes.size + valueBytes.size
        if (total > MAX_PREVIEW_METADATA_BYTES) return false
    }
    return true
}

private fun previewUtf8(value: String): ByteArray? = try {
    value.encodeToByteArray(throwOnInvalidSequence = true)
} catch (_: kotlin.text.CharacterCodingException) {
    null
}

@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.scripting

import godot.api.EditorExportPlatform
import godot.api.EditorExportPreset
import godot.api.Engine
import godot.api.GodotError
import godot.api.Thread
import godot.binding.NodeAccess
import godot.binding.SArg
import godot.binding.readEditorExportArchive

enum class EditorExportArchiveKind {
    PACK,
    ZIP,
    EMBEDDED_PACK,
    PACK_PATCH,
    ZIP_PATCH,
}

/** The pre-append EOF and size added by an embedded PCK, including any alignment and trailer. */
data class EditorEmbeddedPack(val start: Long, val size: Long)

/** A complete detached archive result, or an engine error without partial metadata. */
sealed interface EditorExportArchiveResult {
    data class Saved(
        val sharedObjects: List<EditorExportSharedObject>,
        val embeddedPack: EditorEmbeddedPack?,
    ) : EditorExportArchiveResult

    data class Failed(val error: GodotError) : EditorExportArchiveResult
}

/**
 * Save an archive inside the corresponding editor export callback. The engine's patch callback has already
 * mounted the base packs before [EditorExportArchiveKind.PACK_PATCH] or [EditorExportArchiveKind.ZIP_PATCH].
 * The engine owns file creation. This function validates the returned metadata before publishing it.
 */
fun EditorExportPlatform.saveProjectArchive(
    preset: EditorExportPreset,
    debug: Boolean,
    path: String,
    kind: EditorExportArchiveKind,
): EditorExportArchiveResult {
    if (!Thread.isMainThread() || !Engine.isEditorHint()) {
        return EditorExportArchiveResult.Failed(GodotError.ERR_UNAVAILABLE)
    }
    if (path.isEmpty() || '\u0000' in path || !NodeAccess.isClassOf(instanceId, "EditorExportPlatform") ||
        !NodeAccess.isClassOf(preset.instanceId, "EditorExportPreset")
    ) return EditorExportArchiveResult.Failed(GodotError.ERR_INVALID_PARAMETER)

    val method = when (kind) {
        EditorExportArchiveKind.PACK, EditorExportArchiveKind.EMBEDDED_PACK -> "save_pack"
        EditorExportArchiveKind.ZIP -> "save_zip"
        EditorExportArchiveKind.PACK_PATCH -> "save_pack_patch"
        EditorExportArchiveKind.ZIP_PATCH -> "save_zip_patch"
    }
    val embedded = kind == EditorExportArchiveKind.EMBEDDED_PACK
    val pack = method == "save_pack"
    val args = listOf(SArg.Object(preset.instanceId), SArg.Flag(debug), SArg.Text(path))
    val arguments = if (pack) args + SArg.Flag(embedded) else args
    var result: EditorExportArchiveResult = EditorExportArchiveResult.Failed(GodotError.ERR_INVALID_DATA)
    NodeAccess.callGenerated(instanceId, "EditorExportPlatform", method, if (pack) 3420080977L else 1485052307L,
        arguments.size, arguments, consumeRaw = { result = readEditorExportArchive(it, embedded) })
    return result
}

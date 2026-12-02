package godot.binding

import godot.api.EditorInterface
import godot.api.Engine
import godot.api.FileAccess
import godot.api.GodotError
import godot.api.Thread
import godot.gdext.GDEXTENSION_VARIANT_TYPE_STRING_NAME
import godot.scripting.EditorImportValue
import godot.scripting.EditorWorkspaceState
import godot.scripting.EditorWorkspaceValue
import godot.scripting.StringName
import kotlin.native.concurrent.ThreadLocal

private class EditorImportCallback(
    val importerId: Long,
    val path: String,
    val previous: EditorImportCallback?,
) {
    val dispatched = HashSet<String>()
    var dispatching: String? = null
}

@ThreadLocal
private var activeEditorImport: EditorImportCallback? = null

internal fun <T> withEditorImportCallback(importerId: Long, path: String, invoke: () -> T): T {
    val previous = activeEditorImport
    activeEditorImport = EditorImportCallback(importerId, path, previous)
    return try {
        invoke()
    } finally {
        activeEditorImport = previous
    }
}

private fun canonicalProjectImportPath(path: String): Boolean =
    path.startsWith("res://") && path.length <= 4096 && path.none { it == '\u0000' || it == '\\' } &&
        path.substring(6).split('/').all { it.isNotEmpty() && it != "." && it != ".." && ':' !in it }

internal fun dispatchCompanionImport(
    importerId: Long,
    path: String,
    options: Map<StringName, EditorImportValue>,
    importer: String,
    generatorParameters: Map<StringName, EditorWorkspaceValue>?,
): GodotError {
    val callback = activeEditorImport
    if (callback == null || callback.importerId != importerId || !Thread.isMainThread() || !Engine.isEditorHint() ||
        !NodeAccess.isAlive(importerId) || EditorInterface.getResourceFilesystem()?.isImporting() != true
    ) return GodotError.ERR_UNAVAILABLE
    if (!canonicalProjectImportPath(path) || (importer.isNotEmpty() && !validImportOptionName(importer))) {
        return GodotError.ERR_INVALID_PARAMETER
    }
    var ancestor: EditorImportCallback? = callback
    while (ancestor != null) {
        if (path == ancestor.path || path == ancestor.dispatching) return GodotError.ERR_CYCLIC_LINK
        ancestor = ancestor.previous
    }
    if (callback.dispatching != null) return GodotError.ERR_BUSY
    if (path in callback.dispatched) return GodotError.ERR_ALREADY_IN_USE
    if (!FileAccess.fileExists(path)) return GodotError.ERR_FILE_NOT_FOUND
    if (options.size > MAX_VALUE_ROW_SIZE) return GodotError.ERR_INVALID_DATA
    val entries = options.map { (key, value) ->
        if (!validImportOptionName(key.text)) return GodotError.ERR_INVALID_DATA
        CValue.Name(key.text) to (editorImportCell(value) ?: return GodotError.ERR_INVALID_DATA)
    }
    val metadata = if (generatorParameters == null) SArg.Nil else {
        val copied = EditorWorkspaceState.copyOf(generatorParameters) ?: return GodotError.ERR_INVALID_DATA
        val encoded = editorWorkspaceDictionary(copied.values)
        SArg.Entries(encoded.entries, encoded.keyBuiltin, encoded.valueBuiltin, rejectDuplicateKeys = true)
    }
    callback.dispatched.add(path)
    callback.dispatching = path
    return try {
        GodotError(EngineCall.long(importerId, "EditorImportPlugin", "append_import_external_resource", 320493106L, 4,
            SArg.Text(path), SArg.Entries(entries, keyBuiltin = GDEXTENSION_VARIANT_TYPE_STRING_NAME.toLong(),
                rejectDuplicateKeys = true), SArg.Text(importer), metadata))
    } finally {
        callback.dispatching = null
    }
}

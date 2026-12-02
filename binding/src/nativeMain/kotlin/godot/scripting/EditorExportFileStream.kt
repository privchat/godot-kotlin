@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.scripting

import godot.api.EditorExportPlatform
import godot.api.EditorExportPreset
import godot.api.Engine
import godot.api.GodotError
import godot.api.Thread
import godot.binding.CallableBridge
import godot.binding.NodeAccess
import godot.binding.readEditorExportBytes
import godot.binding.readEditorExportFile
import godot.binding.readEditorExportSharedObject
import kotlinx.cinterop.get

private var streamingProjectFiles = false

/**
 * Run Godot's file exporter on the editor main thread. Each callback receives detached data and returns an engine
 * error to stop the export. A file larger than [maxFileBytes] yields ERR_INVALID_DATA before invoking [onFile].
 * Writes made by callers themselves are their responsibility. The core exporter streams each file in engine order.
 */
fun EditorExportPlatform.streamProjectFiles(
    owner: GodotScript,
    preset: EditorExportPreset,
    debug: Boolean,
    maxFileBytes: Int = 64 * 1024 * 1024,
    onSharedObject: ((EditorExportSharedObject) -> GodotError)? = null,
    onFile: (EditorExportFile, ByteArray) -> GodotError,
): GodotError {
    if (!Thread.isMainThread() || !Engine.isEditorHint()) return GodotError.ERR_UNAVAILABLE
    if (maxFileBytes < 0) return GodotError.ERR_INVALID_PARAMETER
    if (streamingProjectFiles) return GodotError.ERR_BUSY
    if (preset.instanceId == 0L || !NodeAccess.isClassOf(preset.instanceId, "EditorExportPreset") ||
        instanceId == 0L || !NodeAccess.isClassOf(instanceId, "EditorExportPlatform")
    ) return GodotError.ERR_INVALID_PARAMETER

    streamingProjectFiles = true
    var saveId = -1L
    var sharedId = -1L
    try {
        saveId = CallableBridge.makeExportResultHandout(owner.instanceId, "export-file") { args, count ->
            val info = if (count == 2L) readEditorExportFile(args?.get(0)) else null
            val bytes = if (info != null) readEditorExportBytes(args?.get(1), maxFileBytes) else null
            if (info == null || bytes == null) GodotError.ERR_INVALID_DATA else onFile(info, bytes)
        }
        if (saveId < 0) return GodotError.ERR_UNAVAILABLE
        if (onSharedObject != null) {
            sharedId = CallableBridge.makeExportResultHandout(owner.instanceId, "export-shared-object") { args, count ->
                val info = if (count == 3L) readEditorExportSharedObject(args?.get(0), args?.get(1), args?.get(2)) else null
                if (info == null) GodotError.ERR_INVALID_DATA else onSharedObject(info)
            }
            if (sharedId < 0) return GodotError.ERR_UNAVAILABLE
        }
        return exportProjectFiles(preset, debug, Callable.ofHandout(saveId),
            if (sharedId < 0) null else Callable.ofHandout(sharedId))
    } finally {
        if (sharedId >= 0) CallableBridge.releaseHandout(sharedId)
        if (saveId >= 0) CallableBridge.releaseHandout(saveId)
        streamingProjectFiles = false
    }
}

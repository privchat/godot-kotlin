package godot.scripting

import godot.api.GLTFState
import godot.api.GodotError
import godot.api.Thread
import godot.binding.readGltfDocumentExtras
import godot.binding.writeGltfDocumentExtras

/** Detached document-level extras and staged edits. A retained draft has no engine reference. */
class GltfDocumentExtras internal constructor(val previous: GltfNodeJson) {
    private val pending = PendingGltfExtras()

    fun setExtra(name: String, value: GltfNodeJson.Value) = pending.set(name, value)

    internal fun finish(): Map<String, GltfNodeJson.Value>? = pending.finish()
}

/**
 * Edit the top-level extras object of a GLTFState on the main thread.
 * During export, return this call's result directly from _export_post to write the completed GLB.
 * A non-OK result from [update] or an unrepresentable snapshot leaves all JSON unchanged.
 * The write merges only staged keys into the current extras object, preserving other document
 * fields and unrelated extras. It does not replace scalar or array extras with an object.
 */
fun GLTFState.editDocumentExtras(update: GltfDocumentExtras.() -> GodotError): GodotError {
    if (!Thread.isMainThread()) return GodotError.ERR_UNAVAILABLE
    val before = readGltfDocumentExtras(instanceId) ?: return GodotError.ERR_INVALID_DATA
    val draft = GltfDocumentExtras(before)
    val edits: Map<String, GltfNodeJson.Value>?
    val status = try {
        draft.update()
    } finally {
        edits = draft.finish()
    }
    if (status != GodotError.OK) return status
    return if (edits != null && writeGltfDocumentExtras(instanceId, edits)) GodotError.OK
    else GodotError.ERR_INVALID_DATA
}

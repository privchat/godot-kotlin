package godot.scripting

import godot.api.EditorInspector
import godot.api.Engine
import godot.api.Resource
import godot.api.Thread
import godot.binding.EngineCall
import godot.binding.serializedVariantSArg

/** Acquires the Inspector's copied Resource for [owner]. Release it explicitly or let the script release it on exit. */
fun EditorInspector.Companion.getPropertyClipboardResource(owner: GodotScript): Resource? {
    if (!Thread.isMainThread() || !Engine.isEditorHint()) return null
    val (id, ticket) = EngineCall.ownedRef(
        owner, 0L, "EditorInspector", "get_property_clipboard", 1460262497L, 0,
        requiredClass = "Resource",
    ) ?: return null
    return Resource.wrap(id).also { it.referenceTicket = ticket }
}


/** Copies the supported clipboard Variant and retains nested RefCounted objects for [owner]. */
fun EditorInspector.Companion.getPropertyClipboardSnapshot(owner: GodotScript): Any? {
    if (!Thread.isMainThread() || !Engine.isEditorHint()) return null
    return EngineCall.ownedVariant(
        owner, 0L, "EditorInspector", "get_property_clipboard", 1460262497L, 0,
        preservePacked = true,
    )
}

/**
 * Writes a clipboard Variant on the editor main thread, including typed container snapshots.
 * Invalid or released values are refused before replacing the current clipboard.
 */
fun EditorInspector.Companion.setPropertyClipboardSnapshot(value: Any?) {
    check(Thread.isMainThread() && Engine.isEditorHint()) { "Inspector clipboard writes require the editor main thread" }
    EngineCall.void(0L, "EditorInspector", "set_property_clipboard", 1114965689L, 1, serializedVariantSArg(value))
}

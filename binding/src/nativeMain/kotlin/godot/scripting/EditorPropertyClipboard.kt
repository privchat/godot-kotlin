package godot.scripting

import godot.api.EditorInspector
import godot.api.Engine
import godot.api.Resource
import godot.api.Thread
import godot.binding.EngineCall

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

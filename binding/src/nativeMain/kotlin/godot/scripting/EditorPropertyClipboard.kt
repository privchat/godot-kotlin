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

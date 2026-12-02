package godot.scripting

import godot.api.EditorPlugin
import godot.api.EditorUndoRedoManager
import godot.api.Engine
import godot.api.Thread
import godot.api.getPropertyValue
import godot.binding.NodeAccess
import godot.binding.SArg
import godot.binding.variantValue

private var inspectorHookDepth = 0

/** The proposed primary field and companion writes for the current Inspector edit. */
class InspectorUndoRedoEdit internal constructor(
    val targetId: Long,
    val property: StringName,
    val proposedValue: Any,
) {
    private var open = true
    private var refused = false
    private val staged = LinkedHashMap<StringName, CompanionWrite>()

    /**
     * Stage another field on the same object. A duplicate, unsupported value, or attempt to stage the primary field
     * refuses all companion writes. The normal Inspector edit remains in the editor's action.
     */
    fun stage(property: StringName, value: Any): Boolean {
        if (!Thread.isMainThread() || !open || refused) return false
        val write = prepareCompanion(property, value)
        if (write == null) {
            staged.clear()
            refused = true
            return false
        }
        staged[property] = write
        return true
    }

    private fun prepareCompanion(property: StringName, value: Any): CompanionWrite? {
        if (property == this.property || property in staged || !NodeAccess.isAlive(targetId)) return null
        val expected = inspectorEditableTypes(targetId, listOf(property))?.single() ?: return null
        if (!undoScalar(value) || inspectorEditValue(value, expected) == null) return null
        val previous = GodotObject.wrap(targetId).getPropertyValue(property) ?: return null
        if (!undoScalar(previous) || inspectorEditValue(previous, expected) == null) return null
        return CompanionWrite(property, previous, value)
    }

    internal fun finish(): List<CompanionWrite> {
        open = false
        val result = staged.values.toList()
        staged.clear()
        return result
    }
}

internal data class CompanionWrite(val property: StringName, val previous: Any, val value: Any)

/** One editor registration and its owned Kotlin Callable. Close it in the owning plugin's exit callback. */
class InspectorUndoRedoHook internal constructor(private val pluginId: Long, private var callback: Callable?) {
    fun close(): Boolean {
        if (!Thread.isMainThread() || !Engine.isEditorHint() || inspectorHookDepth != 0 ||
            !NodeAccess.isClassOf(pluginId, "EditorPlugin")
        ) return false
        val registered = callback ?: return false
        EditorPlugin.wrap(pluginId).removeUndoRedoInspectorHookCallback(registered)
        callback = null
        return registered.release()
    }
}

/**
 * Attach a typed hook to the Inspector's existing scene action. Call in the editor on the owning tool plugin.
 * Registration changes are refused during typed hook dispatch. The owner closes the result before leaving the editor.
 */
fun EditorPlugin.attachInspectorUndoRedoHook(handler: (InspectorUndoRedoEdit) -> Unit): InspectorUndoRedoHook? {
    if (!Thread.isMainThread() || !Engine.isEditorHint() || inspectorHookDepth != 0 ||
        !NodeAccess.isClassOf(instanceId, "EditorPlugin")
    ) return null
    val callback = Godot.makeCallableArgs(this, "inspector-undo-redo-hook") { args ->
        if (!Thread.isMainThread() || inspectorHookDepth != 0 || args.values.size != 4) return@makeCallableArgs
        val managerId = (args.values[0] as? SArg.Object)?.instanceId ?: return@makeCallableArgs
        val targetId = (args.values[1] as? SArg.Object)?.instanceId ?: return@makeCallableArgs
        val property = (args.values[2] as? SArg.Text)?.value?.takeIf(String::isNotEmpty) ?: return@makeCallableArgs
        if (!NodeAccess.isClassOf(managerId, "EditorUndoRedoManager") || !NodeAccess.isAlive(targetId)) {
            return@makeCallableArgs
        }
        val manager = EditorUndoRedoManager.wrap(managerId)
        val target = GodotObject.wrap(targetId)
        if (!hasSceneAction(manager, target)) return@makeCallableArgs
        val proposed = undoHookValue(args.values[3]) ?: return@makeCallableArgs
        val edit = InspectorUndoRedoEdit(targetId, StringName(property), proposed)
        val writes: List<CompanionWrite>
        inspectorHookDepth++
        try {
            handler(edit)
        } finally {
            writes = edit.finish()
            inspectorHookDepth--
        }
        if (writes.isEmpty() || !NodeAccess.isAlive(targetId) || !hasSceneAction(manager, target)) {
            return@makeCallableArgs
        }
        for (write in writes) {
            manager.addDoProperty(target, write.property, write.value)
            manager.addUndoProperty(target, write.property, write.previous)
        }
    }
    try {
        addUndoRedoInspectorHookCallback(callback)
    } catch (failure: Throwable) {
        callback.release()
        throw failure
    }
    return InspectorUndoRedoHook(instanceId, callback)
}

private fun hasSceneAction(manager: EditorUndoRedoManager, target: GodotObject): Boolean {
    val history = manager.getObjectHistoryId(target)
    return history > 0L && manager.getObjectHistoryId(manager) == history && !manager.isCommittingAction()
}

private fun undoHookValue(value: SArg): Any? = when (value) {
    is SArg.Flag, is SArg.Number, is SArg.Text, is SArg.Name, is SArg.Path -> variantValue(value) { "Inspector edit" }
    is SArg.Decimal -> value.value.takeIf(Double::isFinite)
    is SArg.Math -> if (value.components.all(Double::isFinite)) variantValue(value) { "Inspector edit" } else null
    else -> null
}

private fun undoScalar(value: Any): Boolean =
    value is Boolean || value is String || value is StringName || value is NodePath ||
        value is Number || godot.binding.mathComponents(value) != null

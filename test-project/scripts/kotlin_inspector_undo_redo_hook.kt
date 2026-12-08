package test.project

import godot.api.EditorPlugin
import godot.api.Engine
import godot.api.getMeta
import godot.api.setMeta
import godot.scripting.Color
import godot.scripting.InspectorUndoRedoEdit
import godot.scripting.InspectorUndoRedoHook
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.Vector2
import godot.scripting.attachInspectorUndoRedoHook

@Tool
class KotlinInspectorUndoRedoHook : EditorPlugin() {
    private val metaOwner = StringName("r151_hook_owner")
    private val metaClosed = StringName("r151_hook_closed")
    private val selected = StringName("r151_hook_target")
    private val offsetKey = StringName("offset")
    private val positionKey = StringName("position")
    private val colorKey = StringName("modulate")
    private var hook: InspectorUndoRedoHook? = null
    private var last: InspectorUndoRedoEdit? = null
    private var poison = false
    private var refusedClose = false
    private var ready = 0L
    private var rejected = 0L

    override fun _enter_tree() {
        hook = attachInspectorUndoRedoHook { edit ->
            if (edit.property != offsetKey || edit.targetId != Engine.getMeta(selected, 0L)) {
                return@attachInspectorUndoRedoHook
            }
            val value = edit.proposedValue as? Vector2 ?: return@attachInspectorUndoRedoHook
            last = edit
            refusedClose = hook?.close() == false
            if (!edit.stage(positionKey, Vector2(value.x * 4.0, value.y * 4.0))) return@attachInspectorUndoRedoHook
            if (poison) {
                if (!edit.stage(colorKey, StringName("wrong"))) rejected++
            } else if (edit.stage(colorKey, Color(0.25, 0.5, 0.75, 1.0))) {
                ready++
            }
        }
        if (hook != null) Engine.setMeta(metaOwner, instanceId)
    }

    override fun _exit_tree() {
        val registration = hook
        hook = null
        val closed = registration?.close() == true && !registration.close()
        Engine.setMeta(metaClosed, closed)
    }

    fun allow_poison(value: Boolean) { poison = value }
    fun staged_count(): Long = ready
    fun rejected_count(): Long = rejected
    fun guarded_close(): Boolean = refusedClose
    fun expired_draft(): Boolean = last?.stage(positionKey, Vector2(99.0, 99.0)) == false
}

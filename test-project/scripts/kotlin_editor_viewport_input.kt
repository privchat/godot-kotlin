package test.project

import godot.api.Camera3D
import godot.api.EditorPlugin
import godot.api.InputEvent
import godot.api.addToGroup
import godot.api.asInputEventMouseButtonOrNull
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.Vector2

@Tool
class KotlinEditorViewportInput : EditorPlugin() {
    private var response = 0L
    private var observations = 0

    override fun _enter_tree() {
        addToGroup(StringName("viewport_input_author"))
        setInputEventForwardingAlwaysEnabled()
    }

    fun select_input(value: Long) {
        response = value
        observations = 0
    }

    fun observed_input(): Boolean = observations == 2

    fun _forward_3d_gui_input(camera: Camera3D, event: InputEvent): Long {
        val mouse = event.asInputEventMouseButtonOrNull() ?: return EditorPlugin.AfterGUIInput.PASS.value
        if (camera.instanceId != 0L && mouse.getPosition() == Vector2(53.0, 47.0)) observations++
        return response
    }
}

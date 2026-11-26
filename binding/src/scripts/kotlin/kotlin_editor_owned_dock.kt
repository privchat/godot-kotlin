package test.project

import godot.api.EditorDock
import godot.api.EditorInterface
import godot.api.EditorPlugin
import godot.api.Engine
import godot.api.asEditorDock
import godot.api.asLabel
import godot.api.setMeta
import godot.scripting.Godot
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinEditorOwnedDock : EditorPlugin() {
    private val title = "ParityOwnedDock"
    private var dock: EditorDock? = null

    fun kotlin_state(): String = "script=KotlinEditorOwnedDock registered=${dock != null}"

    override fun _enter_tree() {
        val owned = Godot.instantiate("EditorDock").asEditorDock()
        owned.title = title
        owned.defaultSlot = EditorDock.DockSlot.MAIN_SCREEN
        owned.availableLayouts = EditorDock.DockLayout.MAIN_SCREEN
        val label = Godot.instantiate("Label").asLabel()
        label.name = "ParityOwnedDockLabel"
        label.text = "Owned by plugin"
        owned.addChild(label)
        addDock(owned)
        dock = owned
        Engine.setMeta(StringName("parity_owned_dock"), owned.instanceId)
        Engine.setMeta(StringName("parity_owned_label"), label.instanceId)
    }

    override fun _exit_tree() {
        val owned = dock ?: return
        removeDock(owned)
        Engine.setMeta(StringName("parity_owned_detached"), EditorInterface.getDockByName(title) == null)
        owned.free()
        dock = null
    }
}

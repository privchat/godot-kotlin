package test.project

import godot.api.EditorPlugin
import godot.api.Script
import godot.api.Texture2D
import godot.scripting.Tool

@Tool
class KotlinEditorCustomTypes : EditorPlugin() {
    fun register_type(name: String, script: Script, icon: Texture2D?) =
        addCustomType(name, "Node2D", script, icon)

    fun unregister_type(name: String) = removeCustomType(name)
}

// Matrix 3.9 (P5-202) — an EditorScript in Kotlin. Nothing registers it: the Command Palette lists every global class
// that inherits EditorScript (EditorScriptPlugin::command_palette_about_to_popup, editor_script_plugin.cpp:53-61), so
// this class is a `@GlobalClass`; choosing its entry makes the engine instantiate EditorScript, attach this script and
// call `run()` → `_run()` (:39-50), one instance per run, dropped afterwards. `_run` adds a node to the edited scene
// (owned by its root, so it is part of the scene) or notes that no scene is open.
package test.project

import godot.api.EditorInterface
import godot.api.EditorScript
import godot.api.owner
import godot.scripting.GlobalClass
import godot.scripting.Godot
import godot.scripting.Tool

@Tool
@GlobalClass
class KotlinEditorScriptProbe : EditorScript() {
    fun _run() {
        val editor = requireNotNull(getEditorInterface())
        check(editor === EditorInterface)
        val scene = getScene()
        check(editor.getEditedSceneRoot()?.instanceId == scene?.instanceId)
        if (scene == null) {
            PipelineLog.note("es:run scene=none")
            return
        }
        val child = Godot.instantiate("Node3D")
        child.name = "FromKotlinEditorScript"
        scene.addChild(child)
        child.owner = scene
        PipelineLog.note("es:run scene=${scene.name}")
    }

    fun kotlin_state(): String = "script=KotlinEditorScriptProbe"
}

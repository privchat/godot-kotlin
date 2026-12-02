package test.project

import godot.api.EditorSceneFormatImporter
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.SceneImportOptions
import godot.scripting.Tool

@Tool
class KotlinSceneImportRootScript : EditorSceneFormatImporter() {
    private val option = "nodes/root_script"
    private val received = mutableListOf<SceneImportOptions>()

    fun _get_extensions(): List<String> = listOf("r180scene")

    fun _import_scene(path: String, flags: Long, options: SceneImportOptions): Node {
        received.add(options)
        return Godot.instantiate("Node3D").apply { name = "ImportedRoot" }
    }

    fun import_calls(): Long = received.size.toLong()
    fun script_snapshot(index: Int): String = received.getOrNull(index)?.let {
        when (it.kind(option)) {
            "Nil" -> ""
            "Script" -> it.rootScriptPath ?: "<invalid>"
            else -> "<invalid>"
        }
    } ?: "<missing>"
}

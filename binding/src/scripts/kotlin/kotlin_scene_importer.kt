// Matrix 3.9 (P5-188) — an EditorSceneFormatImporter in Kotlin, registered by kotlin_scene_importer_host.kt, kept as
// the minimal reproduction of a measured boundary. The engine's scene importer (ResourceImporterScene, main thread)
// does take the format from Kotlin — `_get_extensions` answers `kscn` and the editor imports such files with the scene
// importer — but `_import_scene(path, flags, options)` never runs: `options` is the scene importer's option Dictionary,
// whose values include nested containers (`_subresources` is a Dictionary), and this binding refuses nested containers
// in a script argument (only the typed Array[PackedStringArray] of P5-187 is accepted). The call ends at the argument
// (`err_invalid_argument`, `container_fail`), the engine reports the virtual as not overridden and writes no scene.
// verify-editor-scene-importer pins that next to a GDScript twin that imports the same kind of file.
package test.project

import godot.api.EditorSceneFormatImporter
import godot.api.FileAccess
import godot.api.owner
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.Tool

@Tool
class KotlinSceneImporter : EditorSceneFormatImporter() {
    private var askedForExtensions = false

    // The scene importer asks once per scanned file; one log line says the engine asked at all.
    fun _get_extensions(): List<String> {
        if (!askedForExtensions) PipelineLog.note("scene:extensions")
        askedForExtensions = true
        return listOf("kscn")
    }

    fun _import_scene(path: String, flags: Long, options: Any?): Node? {
        val names = FileAccess.getFileAsString(path).lines().map { it.trim() }.filter { it.isNotEmpty() }
        val root = Godot.instantiate("Node3D")
        root.name = names.firstOrNull() ?: "Empty"
        for (childName in names.drop(1)) {
            val child = Godot.instantiate("Node3D")
            child.name = childName
            root.addChild(child)
            child.owner = root
        }
        PipelineLog.note("scene:import:$path nodes=${names.size}")
        return root
    }

    fun kotlin_state(): String = "script=KotlinSceneImporter"
}

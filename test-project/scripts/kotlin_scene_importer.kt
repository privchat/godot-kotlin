// Matrix 3.9 (P5-188/P5-193) — an EditorSceneFormatImporter in Kotlin, registered by kotlin_scene_importer_host.kt.
// The engine's scene importer (ResourceImporterScene, main thread) takes `_get_extensions` (`kscn`) and hands each such
// file to `_import_scene(path, flags, options)`. `options` is the importer's option Dictionary, which holds a nested
// Dictionary (`_subresources`); since P5-193 it arrives as a SceneImportOptions — a read-only deep copy, because the
// nested value is the engine's own (P5-192). The scene: one Node3D per non-empty line, the first line the root's name
// unless the `nodes/root_name` option names one, the others its children (owned by the root, so the importer packs
// them); a child is renamed when `_subresources` carries `kotlin` → `rename` → `<old>` = "<new>".
package test.project

import godot.api.EditorSceneFormatImporter
import godot.api.FileAccess
import godot.api.owner
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.SceneImportOptions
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

    fun _import_scene(path: String, flags: Long, options: SceneImportOptions): Node? {
        val names = FileAccess.getFileAsString(path).lines().map { it.trim() }.filter { it.isNotEmpty() }
        val rootName = options.string("nodes/root_name").orEmpty().ifEmpty { names.firstOrNull() ?: "Empty" }
        val renames = options.nested("_subresources")?.nested("kotlin")?.nested("rename")
        val root = Godot.instantiate("Node3D")
        root.name = rootName
        for (childName in names.drop(1)) {
            val child = Godot.instantiate("Node3D")
            child.name = renames?.string(childName) ?: childName
            root.addChild(child)
            child.owner = root
        }
        PipelineLog.note("scene:import:$path nodes=${names.size} root=$rootName keys=${options.size} " +
            "fps=${options.long("animation/fps")} scale=${options.double("nodes/root_scale")} " +
            "import=${options.bool("animation/import")} script_nil=${options.isNil("nodes/root_script")} " +
            "subresources=${options.kind("_subresources")} renames=${renames?.keys?.sorted()}")
        return root
    }

    fun kotlin_state(): String = "script=KotlinSceneImporter"
}

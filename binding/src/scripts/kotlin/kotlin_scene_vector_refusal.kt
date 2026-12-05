package test.project

import godot.api.EditorSceneFormatImporter
import godot.scripting.EditorImportSchema
import godot.scripting.EditorImportValue
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.SceneImportOptions
import godot.scripting.Tool
import godot.scripting.Vector2

@Tool
class KotlinSceneVectorRefusal : EditorSceneFormatImporter() {
    fun _get_extensions(): List<String> = listOf("r190scene")

    fun _get_import_options(path: String): EditorImportSchema = EditorImportSchema(
        if (path.endsWith(".r190scene")) listOf(
            EditorImportSchema.Option("sibling", EditorImportValue.Toggle(true)),
            EditorImportSchema.Option("crop_extent", EditorImportValue.Vector2(Vector2(Double.MAX_VALUE, 3.0))),
        ) else emptyList(),
    )

    fun _import_scene(path: String, flags: Long, options: SceneImportOptions): Node =
        Godot.instantiate("Node3D").apply { name = "SceneVectorRefusal" }
}

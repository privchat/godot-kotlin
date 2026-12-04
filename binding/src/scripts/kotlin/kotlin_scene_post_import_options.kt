package test.project

import godot.api.EditorScenePostImportPlugin
import godot.api.PropertyHint
import godot.api.setMeta
import godot.scripting.EditorImportSchema
import godot.scripting.EditorImportValue
import godot.scripting.Node
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinScenePostImportOptions : EditorScenePostImportPlugin() {
    private val mode = "rpost/layout"
    private val active = "rpost/enabled"

    fun _get_import_options(path: String): EditorImportSchema {
        val rows = listOf(
            EditorImportSchema.Option(mode, EditorImportValue.Integer(0), PropertyHint.ENUM, "Basic,Wide"),
            EditorImportSchema.Option(active, EditorImportValue.Toggle(true)),
        )
        return EditorImportSchema(when {
            path.endsWith("post-valid.gltf") -> rows
            path.endsWith("post-duplicate.gltf") -> rows + rows[0]
            path.endsWith("post-wide.gltf") -> listOf(rows[0], rows[1].copy(usage = 2_147_483_648L))
            else -> emptyList()
        })
    }

    fun _post_process(scene: Node?) {
        val root = scene ?: return
        if (root.name != "PostValid") return
        root.setMeta(StringName("schema_layout"), getOptionValue(StringName(mode)))
        root.setMeta(StringName("schema_enabled"), getOptionValue(StringName(active)))
    }
}

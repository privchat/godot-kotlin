package test.project

import godot.api.EditorScenePostImportPlugin
import godot.api.PropertyHint
import godot.api.setMeta
import godot.scripting.EditorImportSchema
import godot.scripting.EditorImportValue
import godot.scripting.Node
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.Vector2
import godot.scripting.Vector2i
import godot.scripting.Vector3
import godot.scripting.Vector3i
import godot.scripting.Rect2i
import godot.scripting.Color

@Tool
class KotlinScenePostImportOptions : EditorScenePostImportPlugin() {
    private val mode = "rpost/layout"
    private val active = "rpost/enabled"

    fun _get_import_options(path: String): EditorImportSchema {
        val rows = listOf(
            EditorImportSchema.Option(mode, EditorImportValue.Integer(0), PropertyHint.ENUM, "Basic,Wide"),
            EditorImportSchema.Option(active, EditorImportValue.Toggle(true)),
        )
        val math = listOf(
            EditorImportSchema.Option("rpost/offset", EditorImportValue.Vector2(Vector2(0.25, -0.5))),
            EditorImportSchema.Option("rpost/extent", EditorImportValue.Vector2i(Vector2i(2, 3))),
            EditorImportSchema.Option("rpost/direction", EditorImportValue.Vector3(Vector3(-1.0, 0.5, 0.25))),
            EditorImportSchema.Option("rpost/anchor", EditorImportValue.Vector3i(Vector3i(Int.MIN_VALUE, 0, Int.MAX_VALUE))),
            EditorImportSchema.Option("rpost/region", EditorImportValue.Rect2i(Rect2i(Vector2i(1, 2), Vector2i(3, 4)))),
            EditorImportSchema.Option("rpost/tint", EditorImportValue.Color(Color(1.0, 0.0, 0.0, 1.0))),
        )
        return EditorImportSchema(when {
            path.endsWith("post-valid.gltf") -> rows + math
            path.endsWith("post-duplicate.gltf") -> rows + rows[0]
            path.endsWith("post-wide.gltf") -> listOf(rows[0], rows[1].copy(usage = 2_147_483_648L))
            path.endsWith("post-overflow.gltf") -> rows + EditorImportSchema.Option(
                "rpost/offset", EditorImportValue.Vector2(Vector2(Double.MAX_VALUE, 0.0)),
            )
            else -> emptyList()
        })
    }

    fun _post_process(scene: Node?) {
        val root = scene ?: return
        if (root.name != "PostValid") return
        root.setMeta(StringName("schema_layout"), getOptionValue(StringName(mode)))
        root.setMeta(StringName("schema_enabled"), getOptionValue(StringName(active)))
        for (key in listOf("offset", "extent", "direction", "anchor", "region", "tint")) {
            root.setMeta(StringName("schema_$key"), getOptionValue(StringName("rpost/$key")))
        }
    }
}

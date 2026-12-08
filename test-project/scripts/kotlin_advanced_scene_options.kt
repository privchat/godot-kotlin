package test.project

import godot.api.EditorScenePostImportPlugin
import godot.api.EditorScenePostImportPlugin.InternalImportCategory
import godot.api.PropertyHint
import godot.api.Resource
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
class KotlinAdvancedSceneOptions : EditorScenePostImportPlugin() {
    private var refreshed = false
    private var schemaMode = 0

    fun kotlin_refresh_seen(): Boolean = refreshed

    fun set_schema_mode(mode: Int) {
        schemaMode = mode
    }

    fun _get_internal_import_options(category: EditorScenePostImportPlugin.InternalImportCategory): EditorImportSchema {
        if (category != InternalImportCategory.NODE) return EditorImportSchema(emptyList())
        val enabled = EditorImportSchema.Option("author/advanced_enabled", EditorImportValue.Toggle(false))
        val score = EditorImportSchema.Option("author/advanced_score", EditorImportValue.Integer(13), PropertyHint.RANGE, "0,100,1")
        val math = listOf(
            EditorImportSchema.Option("author/advanced_offset", EditorImportValue.Vector2(Vector2(0.25, -0.5))),
            EditorImportSchema.Option("author/advanced_extent", EditorImportValue.Vector2i(Vector2i(2, 3))),
            EditorImportSchema.Option("author/advanced_direction", EditorImportValue.Vector3(Vector3(-1.0, 0.5, 0.25))),
            EditorImportSchema.Option("author/advanced_anchor", EditorImportValue.Vector3i(Vector3i(Int.MIN_VALUE, 0, Int.MAX_VALUE))),
            EditorImportSchema.Option("author/advanced_region", EditorImportValue.Rect2i(Rect2i(Vector2i(1, 2), Vector2i(3, 4)))),
            EditorImportSchema.Option("author/advanced_tint", EditorImportValue.Color(Color(1.0, 0.0, 0.0, 1.0))),
        )
        return EditorImportSchema(when (schemaMode) {
            1 -> listOf(enabled, score, enabled)
            2 -> listOf(enabled, score.copy(usage = 2_147_483_648L))
            3 -> listOf(enabled, score, EditorImportSchema.Option(
                "author/advanced_offset", EditorImportValue.Vector2(Vector2(Double.MAX_VALUE, 0.0)),
            ))
            else -> listOf(enabled, score) + math
        })
    }

    fun _get_internal_option_visibility(category: Long, forAnimation: Boolean, option: String): Boolean? {
        if (schemaMode != 0 || category != InternalImportCategory.NODE.value || forAnimation || option != "author/advanced_score") return null
        return getOptionValue(StringName("author/advanced_enabled")) == true
    }

    fun _get_internal_option_update_view_required(category: Long, option: String): Boolean? {
        if (schemaMode != 0 || category != InternalImportCategory.NODE.value || option != "author/advanced_enabled") return null
        refreshed = getOptionValue(StringName("author/advanced_enabled")) == true
        return true
    }

    fun _internal_process(category: Long, root: Node?, node: Node?, resource: Resource?) {
        if (schemaMode != 0 || category != InternalImportCategory.NODE.value || root?.name != "ImportRoot" ||
            node == null || node.name != "Target" || resource != null
        ) return
        if (getOptionValue(StringName("author/advanced_enabled")) != true) return
        val score = getOptionValue(StringName("author/advanced_score")) as? Long ?: return
        node.setMeta(StringName("author_advanced_score"), score)
        for (key in listOf("offset", "extent", "direction", "anchor", "region", "tint")) {
            val name = StringName("author_advanced_$key")
            node.setMeta(name, getOptionValue(StringName("author/advanced_$key")))
        }
    }
}

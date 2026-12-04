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
        return EditorImportSchema(when (schemaMode) {
            1 -> listOf(enabled, score, enabled)
            2 -> listOf(enabled, score.copy(usage = 2_147_483_648L))
            else -> listOf(enabled, score)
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
    }
}

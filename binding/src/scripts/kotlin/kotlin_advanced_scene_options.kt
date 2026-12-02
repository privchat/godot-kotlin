package test.project

import godot.api.EditorScenePostImportPlugin
import godot.api.EditorScenePostImportPlugin.InternalImportCategory
import godot.api.Resource
import godot.api.setMeta
import godot.scripting.Node
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinAdvancedSceneOptions : EditorScenePostImportPlugin() {
    private var refreshed = false

    fun kotlin_refresh_seen(): Boolean = refreshed

    fun _get_internal_import_options(category: Long) {
        if (category != InternalImportCategory.NODE.value) return
        addImportOption("author/advanced_enabled", false)
        addImportOption("author/advanced_score", 13L)
    }

    fun _get_internal_option_visibility(category: Long, forAnimation: Boolean, option: String): Boolean? {
        if (category != InternalImportCategory.NODE.value || forAnimation || option != "author/advanced_score") return null
        return getOptionValue(StringName("author/advanced_enabled")) == true
    }

    fun _get_internal_option_update_view_required(category: Long, option: String): Boolean? {
        if (category != InternalImportCategory.NODE.value || option != "author/advanced_enabled") return null
        refreshed = getOptionValue(StringName("author/advanced_enabled")) == true
        return true
    }

    fun _internal_process(category: Long, root: Node?, node: Node?, resource: Resource?) {
        if (category != InternalImportCategory.NODE.value || root?.name != "ImportRoot" ||
            node == null || node.name != "Target" || resource != null
        ) return
        if (getOptionValue(StringName("author/advanced_enabled")) != true) return
        val score = getOptionValue(StringName("author/advanced_score")) as? Long ?: return
        node.setMeta(StringName("author_advanced_score"), score)
    }
}

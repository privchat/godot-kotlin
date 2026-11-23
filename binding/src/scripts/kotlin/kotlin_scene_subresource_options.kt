package test.project

import godot.api.EditorScenePostImportPlugin
import godot.api.EditorScenePostImportPlugin.InternalImportCategory
import godot.api.PropertyHint
import godot.api.Resource
import godot.api.VariantType
import godot.api.asAnimationOrNull
import godot.api.asAnimationPlayerOrNull
import godot.api.asNode3DOrNull
import godot.api.asStandardMaterial3DOrNull
import godot.api.setMeta
import godot.scripting.Node
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinSceneSubresourceOptions : EditorScenePostImportPlugin() {
    fun kotlin_state(): String = "script=KotlinSceneSubresourceOptions"

    fun _get_internal_import_options(category: Long) {
        when (category) {
            InternalImportCategory.NODE.value -> addImportOption("author/score", 13L)
            InternalImportCategory.MESH_3D_NODE.value -> addImportOption("author/hidden", false)
            InternalImportCategory.MATERIAL.value -> addImportOptionAdvanced(
                VariantType.FLOAT, "author/roughness", 0.25, PropertyHint.RANGE, "0,1,0.01",
            )
            InternalImportCategory.ANIMATION_NODE.value -> addImportOption("author/player_speed", 1.25)
            InternalImportCategory.ANIMATION.value -> addImportOptionAdvanced(
                VariantType.FLOAT, "author/clip_step", 0.2, PropertyHint.RANGE, "0.01,1,0.01",
            )
        }
    }

    fun _internal_process(category: Long, root: Node?, node: Node?, resource: Resource?) {
        if (root?.name != "ImportRoot") return
        when (category) {
            InternalImportCategory.NODE.value -> {
                if (resource != null || node == null || (node.name != "Target" && node.name != "Sibling")) return
                val score = getOptionValue(StringName("author/score")) as? Long ?: return
                if (score >= 0L) node.setMeta(StringName("author_score"), score)
            }
            InternalImportCategory.MESH_3D_NODE.value -> {
                val mesh = node?.asNode3DOrNull() ?: return
                if (mesh.name != "MeshNode") return
                val hidden = getOptionValue(StringName("author/hidden")) as? Boolean ?: return
                mesh.visible = !hidden
            }
            InternalImportCategory.MATERIAL.value -> {
                val material = resource?.asStandardMaterial3DOrNull() ?: return
                val amount = getOptionValue(StringName("author/roughness")) as? Double ?: return
                if (amount in 0.0..1.0) material.roughness = amount
            }
            InternalImportCategory.ANIMATION_NODE.value -> {
                val player = node?.asAnimationPlayerOrNull() ?: return
                val speed = getOptionValue(StringName("author/player_speed")) as? Double ?: return
                if (speed in 0.1..4.0) player.speedScale = speed
            }
            InternalImportCategory.ANIMATION.value -> {
                val clip = resource?.asAnimationOrNull() ?: return
                val step = getOptionValue(StringName("author/clip_step")) as? Double ?: return
                if (step in 0.01..1.0) clip.step = step
            }
        }
    }
}

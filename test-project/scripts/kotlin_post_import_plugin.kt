// Matrix 3.9 (P5-197) — an EditorScenePostImportPlugin in Kotlin, registered by kotlin_post_import_host.kt. During every
// scene import (ResourceImporterScene::import, main thread) the engine asks it for extra import options
// (`_get_import_options`: one option, `kotlin/marker`, default "post", which then lives in each scene's .import file),
// calls `_pre_process` with the imported scene, `_internal_process` for each node (category 0), and `_post_process`
// before saving — where this plugin adds a child named `Kotlin_<marker>`, owned by the root so it is saved with the
// scene. Option values are read with `get_option_value`, which the engine allows only inside those callbacks.
package test.project

import godot.api.EditorScenePostImportPlugin
import godot.api.owner
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinPostImportPlugin : EditorScenePostImportPlugin() {
    private var nodesSeen = 0

    private fun marker(): String = getOptionValue(StringName("kotlin/marker"))?.toString() ?: "none"

    fun _get_import_options(path: String) {
        addImportOption("kotlin/marker", "post")
        PipelineLog.note("post:options:${path.substringAfterLast('/')}")
    }

    fun _pre_process(scene: Node?) {
        nodesSeen = 0
        PipelineLog.note("post:pre:${scene?.name} marker=${marker()}")
    }

    fun _internal_process(category: Long, baseNode: Node?, node: Node?, resource: GodotObject?) {
        if (category == 0L) nodesSeen++
    }

    fun _post_process(scene: Node?) {
        val root = scene ?: return
        val marker = marker()
        val child = Godot.instantiate("Node3D")
        child.name = "Kotlin_$marker"
        root.addChild(child)
        child.owner = root
        PipelineLog.note("post:post:${root.name} marker=$marker nodes=$nodesSeen")
    }

    fun kotlin_state(): String = "script=KotlinPostImportPlugin"
}

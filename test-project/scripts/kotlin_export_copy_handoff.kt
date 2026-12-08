package test.project

import godot.api.EditorExportPlatform
import godot.api.EditorExportPlugin
import godot.api.Resource
import godot.api.setMeta
import godot.scripting.ExportResourceCopy
import godot.scripting.ExportSceneCopy
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.PackedStringArray
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinExportCopyHandoff : EditorExportPlugin() {
    private var lastCopy: Resource? = null
    private var bounded = true
    private var declinedResource = 0L
    private var discardedScene = 0L
    private var oldSource = 0L
    private var copiedScene = 0L
    private var resourceCount = 0L
    private var sceneCount = 0L

    private fun note(text: String) = PipelineLog.note("handoff:$text")

    fun _get_name(): String = "Export copy handoff"
    fun _get_customization_configuration_hash(): Long = 157L
    fun _begin_customize_resources(platform: EditorExportPlatform, features: PackedStringArray): Boolean = true
    fun _begin_customize_scenes(platform: EditorExportPlatform, features: PackedStringArray): Boolean = true

    fun _customize_resource(resource: Resource, path: String): ExportResourceCopy? {
        val name = resource.resourceName
        if (name !in setOf("AuthorDirect", "AuthorNested", "AuthorDeclined")) return null
        bounded = bounded && lastCopy?.ownsReference != true
        resourceCount++
        return ExportResourceCopy { copy ->
            lastCopy = copy
            copy.resourceName = name.replace("Author", "Export")
            if (name == "AuthorDeclined") declinedResource = copy.instanceId
            name != "AuthorDeclined"
        }
    }

    fun _customize_scene(scene: Node, path: String): ExportSceneCopy? {
        if (path !in setOf("res://customization/accepted.tscn", "res://customization/declined.tscn")) return null
        sceneCount++
        return ExportSceneCopy { copy ->
            if (path.endsWith("accepted.tscn")) {
                oldSource = scene.instanceId
                copiedScene = copy.instanceId
                copy.name = "ExportRoot"
                copy.setMeta(StringName("state"), "ExportScene")
                copy.getChild(0L).name = "ExportChild"
                true
            } else {
                discardedScene = copy.instanceId
                copy.name = "Discarded"
                false
            }
        }
    }

    fun _end_customize_resources() {
        val released = declinedResource == 0L || !Godot.isAlive(declinedResource)
        note("resources=$resourceCount declined=$released immediate=${bounded && lastCopy?.ownsReference != true}")
        lastCopy = null
    }

    fun _end_customize_scenes() {
        val released = sceneCount == 0L || (copiedScene != 0L && oldSource != 0L && discardedScene != 0L &&
            !Godot.isAlive(oldSource) && !Godot.isAlive(discardedScene))
        note("scenes=$sceneCount retired=$released")
    }
}

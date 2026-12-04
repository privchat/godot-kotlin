package test.project

import godot.api.EditorExportPlugin
import godot.api.OS
import godot.api.asResource
import godot.api.setMeta
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.PackedStringArray
import godot.scripting.RefCounted
import godot.scripting.StringName
import godot.scripting.Tool

/** Authoring fixture for the stock exporter's resource and scene customization phases. */
@Tool
class KotlinExportCustomization : EditorExportPlugin() {
    private var lastMade: RefCounted? = null
    private var madeCount = 0L
    private var mode = "one"

    private fun note(event: String) = PipelineLog.note("customize:$event")

    fun kotlin_state(): String = "script=KotlinExportCustomization"
    fun _get_name(): String = "KotlinExportCustomization"

    fun _begin_customize_resources(platform: GodotObject?, features: PackedStringArray): Boolean {
        mode = OS.getEnvironment("GODOT_KOTLIN_CUSTOMIZATION_MODE").ifBlank { "one" }
        check(mode == "one" || mode == "two")
        check(lastMade == null)
        madeCount = 0L
        note("resources:begin:$mode")
        return true
    }

    fun _begin_customize_scenes(platform: GodotObject?, features: PackedStringArray): Boolean {
        note("scenes:begin:$mode")
        return true
    }

    fun _get_customization_configuration_hash(): ULong =
        if (mode == "two") ULong.MAX_VALUE else 0x80000000_FFFFFFFFUL

    fun _customize_resource(resource: GodotObject?, path: String): RefCounted? {
        if (resource?.className != "Resource") return null
        val source = resource.asResource()
        if (source.resourceName != "AuthorResource") return null
        // The original belongs to the editor's export pass. Return a distinct owned copy.
        releaseLastMade()
        val copy = requireNotNull(source.duplicate(this, true))
        copy.resourceName = "ExportResource-$mode"
        lastMade = copy
        madeCount++
        note("resource:$mode:$path")
        return copy
    }

    fun _customize_scene(root: Node?, path: String): Node? {
        if (root == null || path != "res://customization/payload.tscn") return null
        // The exporter instantiated this temporary root with CACHE_MODE_IGNORE and owns its disposal.
        root.setMeta(StringName("customized"), "ExportScene-$mode")
        note("scene:$mode:$path")
        return root
    }

    private fun releaseLastMade() {
        lastMade?.let { copy ->
            // The return value reports destruction. The exporter can still own another reference.
            copy.release()
            check(!copy.ownsReference)
        }
        lastMade = null
    }

    fun _end_customize_resources() {
        releaseLastMade()
        note("resources:end:$mode:made=$madeCount")
    }

    fun _end_customize_scenes() = note("scenes:end:$mode")
}

package test.project

import godot.api.EditorImportPlugin
import godot.api.FileAccess
import godot.api.GodotError
import godot.api.ResourceSaver
import godot.api.asResource
import godot.scripting.EditorImportOutput
import godot.scripting.EditorImportSchema
import godot.scripting.EditorImportValues
import godot.scripting.Godot
import godot.scripting.PackedStringArray
import godot.scripting.Tool

@Tool
class KotlinImportPriority : EditorImportPlugin() {
    private var label = ""
    private var mode = 0L

    fun configure_priority(importerLabel: String, priorityMode: Long) {
        label = importerLabel
        mode = priorityMode
    }

    fun _get_importer_name(): String = "priority.$label"
    fun _get_visible_name(): String = "Priority $label"
    fun _get_recognized_extensions(): PackedStringArray = PackedStringArray(listOf("prioritydemo"))
    fun _get_save_extension(): String = "res"
    fun _get_resource_type(): String = "Resource"
    fun _get_preset_count(): Int = 0
    fun _get_preset_name(index: Int): String = ""
    fun _get_import_options(path: String, preset: Int): EditorImportSchema = EditorImportSchema(emptyList())
    fun _can_import_threaded(): Boolean = false

    fun _get_priority(): Double = when (mode) {
        1L -> 0.75
        2L -> 1.5
        3L -> 1.75
        4L -> 0.875
        5L -> Float.MAX_VALUE.toDouble()
        6L -> 0.0
        7L -> -0.5
        8L -> Double.MAX_VALUE
        9L -> -Double.MAX_VALUE
        10L -> Double.NaN
        11L -> Double.POSITIVE_INFINITY
        12L -> Double.NEGATIVE_INFINITY
        else -> 1.0
    }

    fun _import(
        sourceFile: String, savePath: String, options: EditorImportValues,
        platformVariants: EditorImportOutput, generatedFiles: EditorImportOutput,
    ): GodotError {
        val resource = Godot.instantiateRef("Resource", this)
        return try {
            val authored = resource.asResource()
            authored.resourceName = "$label:${FileAccess.getFileAsString(sourceFile)}"
            ResourceSaver.save(authored, "$savePath.res")
        } finally {
            resource.release()
        }
    }
}

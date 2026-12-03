package test.project

import godot.api.EditorImportPlugin
import godot.api.GodotError
import godot.api.Image
import godot.api.ResourceSaver
import godot.scripting.Color
import godot.scripting.EditorImportOutput
import godot.scripting.EditorImportSchema
import godot.scripting.EditorImportValue
import godot.scripting.EditorImportValues
import godot.scripting.Rect2i
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.Vector2i

@Tool
class KotlinEditorImportVector : EditorImportPlugin() {
    private val extent = StringName("crop_extent")
    private var imports = 0L
    private var shape = "none"

    fun _get_importer_name(): String = "parity.crop.extent"
    fun _get_visible_name(): String = "Crop extent"
    fun _get_recognized_extensions(): List<String> = listOf("r190crop")
    fun _get_save_extension(): String = "res"
    fun _get_resource_type(): String = "Image"
    fun _get_priority(): Double = 1.0
    fun _get_import_order(): Int = 0
    fun _get_preset_count(): Int = 1
    fun _get_preset_name(index: Int): String = "Default"
    fun _can_import_threaded(): Boolean = false

    fun _get_import_options(path: String, preset: Int): EditorImportSchema = EditorImportSchema(listOf(
        EditorImportSchema.Option("enabled", EditorImportValue.Toggle(true)),
        EditorImportSchema.Option(extent.text, EditorImportValue.Vector2i(Vector2i(2, 3))),
    ))

    fun _get_option_visibility(path: String, option: StringName, options: EditorImportValues): Boolean =
        options.boolean(StringName("enabled")) == true

    fun _import(
        path: String, savePath: String, options: EditorImportValues,
        platforms: EditorImportOutput, generated: EditorImportOutput,
    ): GodotError {
        imports++
        val size = options.vector2i(extent) ?: return GodotError.ERR_INVALID_DATA
        shape = "${size.x},${size.y}"
        if (size.x !in 1..7 || size.y !in 1..7) return GodotError.ERR_INVALID_DATA
        val atlas = Image.createEmpty(this, 8, 8, false, Image.Format.RGBA8) ?: return GodotError.FAILED
        try {
            atlas.fill(Color(1.0, 0.0, 0.0, 1.0))
            atlas.setPixel((size.x - 1).toLong(), (size.y - 1).toLong(), Color(1.0, 0.0, 1.0, 1.0))
            val crop = atlas.getRegion(this, Rect2i(Vector2i(0, 0), size)) ?: return GodotError.FAILED
            try {
                return ResourceSaver.save(crop, "$savePath.res")
            } finally {
                crop.release()
            }
        } finally {
            atlas.release()
        }
    }

    fun import_calls(): Long = imports
    fun last_shape(): String = shape
}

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
import godot.scripting.Vector2
import godot.scripting.Vector2i
import godot.scripting.Vector3
import godot.scripting.Vector3i

@Tool
class KotlinEditorImportVector : EditorImportPlugin() {
    private val extent = StringName("crop_extent")
    private var imports = 0L
    private var entries = 0L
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
        EditorImportSchema.Option("offset", EditorImportValue.Vector2(Vector2(if (path == "res://overflow.r190crop") Double.MAX_VALUE else 0.25, -0.5))),
        EditorImportSchema.Option("direction", EditorImportValue.Vector3(Vector3(-1.0, 0.5, 0.25))),
        EditorImportSchema.Option("anchor", EditorImportValue.Vector3i(Vector3i(Int.MIN_VALUE, 0, Int.MAX_VALUE))),
        EditorImportSchema.Option("region", EditorImportValue.Rect2i(Rect2i(Vector2i(1, 2), Vector2i(3, 4)))),
        EditorImportSchema.Option("tint", EditorImportValue.Color(Color(1.0, 0.0, 0.0, 1.0))),
    ))

    fun _get_option_visibility(path: String, option: StringName, options: EditorImportValues): Boolean =
        options.boolean(StringName("enabled")) == true && options.vector2i(extent) != null && mathTint(options) != null

    fun _import(
        path: String, savePath: String, options: EditorImportValues,
        platforms: EditorImportOutput, generated: EditorImportOutput,
    ): GodotError {
        entries++
        val size = options.vector2i(extent) ?: return GodotError.ERR_INVALID_DATA
        val tint = mathTint(options) ?: return GodotError.ERR_INVALID_DATA
        imports++
        shape = "${size.x},${size.y}"
        if (size.x !in 1..7 || size.y !in 1..7) return GodotError.ERR_INVALID_DATA
        val atlas = Image.createEmpty(this, 8, 8, false, Image.Format.RGBA8) ?: return GodotError.FAILED
        try {
            atlas.fill(tint)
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

    private fun mathTint(options: EditorImportValues): Color? {
        val offset = options.vector2(StringName("offset")) ?: return null
        val direction = options.vector3(StringName("direction")) ?: return null
        val anchor = options.vector3i(StringName("anchor")) ?: return null
        val region = options.rect2i(StringName("region")) ?: return null
        val tint = options.color(StringName("tint")) ?: return null
        if (offset == Vector2(0.25, -0.5) && direction == Vector3(-1.0, 0.5, 0.25) &&
            anchor == Vector3i(Int.MIN_VALUE, 0, Int.MAX_VALUE) && region == Rect2i(Vector2i(1, 2), Vector2i(3, 4)) &&
            tint == Color(1.0, 0.0, 0.0, 1.0)
        ) return tint
        if (offset == Vector2(-0.75, 0.5) && direction == Vector3(0.5, -0.25, -1.0) &&
            anchor == Vector3i(Int.MAX_VALUE, 1, Int.MIN_VALUE) && region == Rect2i(Vector2i(-1, 6), Vector2i(2, 3)) &&
            tint == Color(0.0, 1.0, 0.0, 1.0)
        ) return tint
        return null
    }

    fun import_calls(): Long = imports
    fun import_entries(): Long = entries
    fun last_shape(): String = shape
}

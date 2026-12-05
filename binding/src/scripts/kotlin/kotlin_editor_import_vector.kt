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
import godot.scripting.Rect2
import godot.scripting.Vector4
import godot.scripting.Vector4i
import godot.scripting.Quaternion
import godot.scripting.Plane
import godot.scripting.AABB
import godot.scripting.Transform2D
import godot.scripting.Basis
import godot.scripting.Transform3D
import godot.scripting.Projection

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
        EditorImportSchema.Option("offset", EditorImportValue.Vector2(Vector2(0.25, -0.5))),
        EditorImportSchema.Option("direction", EditorImportValue.Vector3(Vector3(-1.0, 0.5, 0.25))),
        EditorImportSchema.Option("anchor", EditorImportValue.Vector3i(Vector3i(Int.MIN_VALUE, 0, Int.MAX_VALUE))),
        EditorImportSchema.Option("region", EditorImportValue.Rect2i(Rect2i(Vector2i(1, 2), Vector2i(3, 4)))),
        EditorImportSchema.Option("tint", EditorImportValue.Color(Color(1.0, 0.0, 0.0, 1.0))),
    ) + additionalMath(edited = false, overflow = path == "res://overflow.r190crop").map { (name, value) ->
        EditorImportSchema.Option(name.text, value)
    })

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
            && additionalMathMatches(options, edited = false)
        ) return tint
        if (offset == Vector2(-0.75, 0.5) && direction == Vector3(0.5, -0.25, -1.0) &&
            anchor == Vector3i(Int.MAX_VALUE, 1, Int.MIN_VALUE) && region == Rect2i(Vector2i(-1, 6), Vector2i(2, 3)) &&
            tint == Color(0.0, 1.0, 0.0, 1.0)
            && additionalMathMatches(options, edited = true)
        ) return tint
        return null
    }

    private fun additionalMathMatches(options: EditorImportValues, edited: Boolean): Boolean =
        additionalMath(edited, overflow = false).all { (key, value) ->
            val actual: Any? = when (key.text) {
                "bounds" -> options.rect2(key)
                "weights" -> options.vector4(key)
                "grid" -> options.vector4i(key)
                "rotation" -> options.quaternion(key)
                "clip_plane" -> options.plane(key)
                "volume" -> options.aabb(key)
                "canvas" -> options.transform2D(key)
                "axes" -> options.basis(key)
                "pose" -> options.transform3D(key)
                "frustum" -> options.projection(key)
                else -> null
            }
            actual == value.value
        }

    private fun additionalMath(edited: Boolean, overflow: Boolean): Map<StringName, EditorImportValue.Math> = mapOf(
        StringName("bounds") to EditorImportValue.Rect2(if (edited) Rect2(-1.5, 2.25, 3.0, 7.0) else Rect2(0.25, -0.5, 4.0, 2.0)),
        StringName("weights") to EditorImportValue.Vector4(if (edited) Vector4(2.0, -0.25, 0.5, 1.0) else Vector4(-0.5, 0.25, 1.0, -2.0)),
        StringName("grid") to EditorImportValue.Vector4i(if (edited) Vector4i(Int.MAX_VALUE, 5, -7, Int.MIN_VALUE) else Vector4i(Int.MIN_VALUE, -3, 2, Int.MAX_VALUE)),
        StringName("rotation") to EditorImportValue.Quaternion(if (edited) Quaternion(0.5, -0.5, 0.5, 0.5) else Quaternion(0.0, 0.0, 0.0, 1.0)),
        StringName("clip_plane") to EditorImportValue.Plane(if (edited) Plane(0.0, -1.0, 0.0, 1.25) else Plane(1.0, 0.0, 0.0, if (overflow) Double.MAX_VALUE else -2.5)),
        StringName("volume") to EditorImportValue.AABB(if (edited) AABB(-5.0, 0.5, -2.0, 6.0, 4.0, 2.0) else AABB(1.0, 2.0, 3.0, 4.0, 5.0, 6.0)),
        StringName("canvas") to EditorImportValue.Transform2D(if (edited) Transform2D(0.0, 1.0, -1.0, 0.0, -2.0, 2.5) else Transform2D(1.0, 0.0, 0.0, 2.0, 3.0, -4.0)),
        StringName("axes") to EditorImportValue.Basis(if (edited) Basis(2.0, 0.0, -0.25, 0.5, 3.0, 0.0, 0.0, 0.25, 4.0) else Basis(1.0, 0.25, 0.0, 0.0, 2.0, 0.5, 0.5, 0.0, 3.0)),
        StringName("pose") to EditorImportValue.Transform3D(if (edited) Transform3D(2.0, 0.0, -0.25, 0.5, 3.0, 0.0, 0.0, 0.25, 4.0, -1.0, 2.5, -4.0) else Transform3D(1.0, 0.25, 0.0, 0.0, 2.0, 0.5, 0.5, 0.0, 3.0, 2.0, -4.0, 6.25)),
        StringName("frustum") to EditorImportValue.Projection(if (edited) Projection(Vector4(2.0, 0.5, 0.0, 0.0), Vector4(0.0, 3.0, -0.25, 0.0), Vector4(0.0, 0.0, 4.0, -1.0), Vector4(0.0, 0.0, -3.0, 1.0)) else Projection(Vector4(1.0, 0.0, 0.25, 0.0), Vector4(0.0, 2.0, 0.0, 0.0), Vector4(0.0, 0.0, 3.0, -1.0), Vector4(0.0, 0.0, -2.0, 1.0))),
    )

    fun import_calls(): Long = imports
    fun import_entries(): Long = entries
    fun last_shape(): String = shape
}

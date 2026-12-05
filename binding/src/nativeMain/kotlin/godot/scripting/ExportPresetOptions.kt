package godot.scripting

/**
 * Supported option defaults for a tool script's EditorExportPlatformExtension or EditorExportPlugin _get_export_options.
 * Godot stores the options on each EditorExportPreset and asks the declaring extension for visibility and warnings.
 * The entire answer is refused for duplicate or invalid names, or when a preset's option budget is exceeded.
 * A required option is a platform-extension feature. Plugin replies that declare one are refused.
 */
class ExportPresetOptions(val options: List<Option>) {
    sealed class Option {
        abstract val name: String
        abstract val updateVisibility: Boolean
        abstract val required: Boolean

        data class Toggle(
            override val name: String,
            val defaultValue: Boolean,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Text(
            override val name: String,
            val defaultValue: String,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Integer(
            override val name: String,
            val defaultValue: Long,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Decimal(
            override val name: String,
            val defaultValue: Double,
            val range: DecimalRange? = null,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Vector2i(
            override val name: String,
            val defaultValue: godot.scripting.Vector2i,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Color(
            override val name: String,
            val defaultValue: godot.scripting.Color,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Rect2i(
            override val name: String,
            val defaultValue: godot.scripting.Rect2i,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Transform3D(
            override val name: String,
            val defaultValue: godot.scripting.Transform3D,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Rect2(
            override val name: String,
            val defaultValue: godot.scripting.Rect2,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Vector4(
            override val name: String,
            val defaultValue: godot.scripting.Vector4,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Vector4i(
            override val name: String,
            val defaultValue: godot.scripting.Vector4i,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Quaternion(
            override val name: String,
            val defaultValue: godot.scripting.Quaternion,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Plane(
            override val name: String,
            val defaultValue: godot.scripting.Plane,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class AABB(
            override val name: String,
            val defaultValue: godot.scripting.AABB,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Transform2D(
            override val name: String,
            val defaultValue: godot.scripting.Transform2D,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Basis(
            override val name: String,
            val defaultValue: godot.scripting.Basis,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Projection(
            override val name: String,
            val defaultValue: godot.scripting.Projection,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Vector2(
            override val name: String,
            val defaultValue: godot.scripting.Vector2,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Vector3(
            override val name: String,
            val defaultValue: godot.scripting.Vector3,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Vector3i(
            override val name: String,
            val defaultValue: godot.scripting.Vector3i,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()

        data class Choice(
            override val name: String,
            val defaultValue: Int,
            val choices: List<String>,
            override val updateVisibility: Boolean = false,
            override val required: Boolean = false,
        ) : Option()
    }

    data class DecimalRange(val minimum: Double, val maximum: Double, val step: Double)
}

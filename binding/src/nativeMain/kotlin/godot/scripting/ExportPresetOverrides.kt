package godot.scripting

/**
 * Effective export options for EditorExportPlugin._get_export_options_overrides.
 * Godot hides these options and reads the overrides while retaining the user's configured values.
 * The bridge rejects an entire reply if an entry has an invalid name or value or repeats a key.
 */
class ExportPresetOverrides(val entries: List<Entry>) {
    sealed class Entry {
        abstract val name: String

        data class Toggle(override val name: String, val value: Boolean) : Entry()
        data class Text(override val name: String, val value: String) : Entry()
        data class Integer(override val name: String, val value: Long) : Entry()
        data class Decimal(override val name: String, val value: Double) : Entry()
        data class Vector2i(override val name: String, val value: godot.scripting.Vector2i) : Entry()
        data class Color(override val name: String, val value: godot.scripting.Color) : Entry()
        data class Rect2i(override val name: String, val value: godot.scripting.Rect2i) : Entry()
        data class Transform3D(override val name: String, val value: godot.scripting.Transform3D) : Entry()
        data class Rect2(override val name: String, val value: godot.scripting.Rect2) : Entry()
        data class Vector4(override val name: String, val value: godot.scripting.Vector4) : Entry()
        data class Vector4i(override val name: String, val value: godot.scripting.Vector4i) : Entry()
        data class Quaternion(override val name: String, val value: godot.scripting.Quaternion) : Entry()
        data class Plane(override val name: String, val value: godot.scripting.Plane) : Entry()
        data class AABB(override val name: String, val value: godot.scripting.AABB) : Entry()
        data class Transform2D(override val name: String, val value: godot.scripting.Transform2D) : Entry()
        data class Basis(override val name: String, val value: godot.scripting.Basis) : Entry()
        data class Projection(override val name: String, val value: godot.scripting.Projection) : Entry()
        data class Vector2(override val name: String, val value: godot.scripting.Vector2) : Entry()
        data class Vector3(override val name: String, val value: godot.scripting.Vector3) : Entry()
        data class Vector3i(override val name: String, val value: godot.scripting.Vector3i) : Entry()
    }
}

package godot.scripting

import godot.api.PropertyHint

/** Option defaults and values supported by a typed EditorImportPlugin. */
sealed interface EditorImportValue {
    data class Toggle(val value: Boolean) : EditorImportValue
    data class Integer(val value: Long) : EditorImportValue
    data class Decimal(val value: Double) : EditorImportValue
    data class Text(val value: String) : EditorImportValue
    data class Name(val value: StringName) : EditorImportValue
    sealed interface Math : EditorImportValue {
        val value: Any
    }

    /** Two native signed Int32 components. */
    data class Vector2i(override val value: godot.scripting.Vector2i) : Math
    data class Vector2(override val value: godot.scripting.Vector2) : Math
    data class Vector3(override val value: godot.scripting.Vector3) : Math
    data class Vector3i(override val value: godot.scripting.Vector3i) : Math
    data class Rect2i(override val value: godot.scripting.Rect2i) : Math
    data class Color(override val value: godot.scripting.Color) : Math
    data class Rect2(override val value: godot.scripting.Rect2) : Math
    data class Vector4(override val value: godot.scripting.Vector4) : Math
    data class Vector4i(override val value: godot.scripting.Vector4i) : Math
    data class Quaternion(override val value: godot.scripting.Quaternion) : Math
    data class Plane(override val value: godot.scripting.Plane) : Math
    data class AABB(override val value: godot.scripting.AABB) : Math
    data class Transform2D(override val value: godot.scripting.Transform2D) : Math
    data class Basis(override val value: godot.scripting.Basis) : Math
    data class Transform3D(override val value: godot.scripting.Transform3D) : Math
    data class Projection(override val value: godot.scripting.Projection) : Math
}

/** Declarations for `EditorImportPlugin._get_import_options` and `EditorSceneFormatImporter._get_import_options`.
 * An invalid row refuses the whole schema. Scene format importers accept usage flags through `Int.MAX_VALUE`,
 * the positive range of the native `add_import_option_advanced` parameter. */
class EditorImportSchema(val options: List<Option>) {
    data class Option(
        val name: String,
        val defaultValue: EditorImportValue,
        val hint: PropertyHint = PropertyHint.NONE,
        val hintString: String = "",
        val usage: Long = 6L,
    )
}

/** A detached copy of native option values for import or visibility callbacks. */
class EditorImportValues internal constructor(private val values: Map<StringName, EditorImportValue>) {
    val size: Int get() = values.size

    operator fun get(name: StringName): EditorImportValue? = values[name]

    fun boolean(name: StringName): Boolean? = (values[name] as? EditorImportValue.Toggle)?.value
    fun integer(name: StringName): Long? = (values[name] as? EditorImportValue.Integer)?.value
    fun decimal(name: StringName): Double? = (values[name] as? EditorImportValue.Decimal)?.value
    fun string(name: StringName): String? = (values[name] as? EditorImportValue.Text)?.value
    fun name(key: StringName): StringName? = (values[key] as? EditorImportValue.Name)?.value
    fun vector2i(name: StringName): Vector2i? = (values[name] as? EditorImportValue.Vector2i)?.value
    fun vector2(name: StringName): Vector2? = (values[name] as? EditorImportValue.Vector2)?.value
    fun vector3(name: StringName): Vector3? = (values[name] as? EditorImportValue.Vector3)?.value
    fun vector3i(name: StringName): Vector3i? = (values[name] as? EditorImportValue.Vector3i)?.value
    fun rect2i(name: StringName): Rect2i? = (values[name] as? EditorImportValue.Rect2i)?.value
    fun color(name: StringName): Color? = (values[name] as? EditorImportValue.Color)?.value
    fun rect2(name: StringName): Rect2? = (values[name] as? EditorImportValue.Rect2)?.value
    fun vector4(name: StringName): Vector4? = (values[name] as? EditorImportValue.Vector4)?.value
    fun vector4i(name: StringName): Vector4i? = (values[name] as? EditorImportValue.Vector4i)?.value
    fun quaternion(name: StringName): Quaternion? = (values[name] as? EditorImportValue.Quaternion)?.value
    fun plane(name: StringName): Plane? = (values[name] as? EditorImportValue.Plane)?.value
    fun aabb(name: StringName): AABB? = (values[name] as? EditorImportValue.AABB)?.value
    fun transform2D(name: StringName): Transform2D? = (values[name] as? EditorImportValue.Transform2D)?.value
    fun basis(name: StringName): Basis? = (values[name] as? EditorImportValue.Basis)?.value
    fun transform3D(name: StringName): Transform3D? = (values[name] as? EditorImportValue.Transform3D)?.value
    fun projection(name: StringName): Projection? = (values[name] as? EditorImportValue.Projection)?.value
}

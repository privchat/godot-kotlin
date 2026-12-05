package godot.scripting

/**
 * P5-193 — the option Dictionary `EditorSceneFormatImporter._import_scene(path, flags, options)` receives, as a
 * **read-only deep copy**.
 *
 * Why a copy and nothing more (P5-192, logs/development/scene-import-options-semantics.txt): the engine builds a new
 * top-level Dictionary per call (resource_importer_scene.cpp:72-80), but a nested value such as `_subresources` is the
 * engine's own Dictionary — a GDScript importer that writes into it changes the next import and the saved `.import`
 * file. Here every value is copied out during the call, so there is nothing to write through and nothing that refers
 * into the engine's map once the call returns; a Kotlin importer reads, and answers with the scene it builds.
 *
 * The values include: `Long` (int), `Double` (float), `Boolean`, `String` (String or StringName),
 * `null` (Nil, e.g. `nodes/root_script` when no script is set), and a nested `SceneImportOptions` for a
 * string-keyed Dictionary (bounded depth). The top-level `nodes/root_script` may hold a Script whose path is
 * detached during the callback. Options also preserve the fixed-size Godot math types exposed by [EditorImportValue.Math].
 * Other objects, arrays and unsupported or nonfinite math values refuse the whole argument (the call ends with an invalid-argument error, as for every refused parameter).
 */
class SceneImportOptions internal constructor(private val values: Map<String, Any?>) {
    internal class RootScript(val path: String)

    /** The path of the selected Script, null when unset. A Script without a saved path has an empty path. */
    val rootScriptPath: String? get() = (values["nodes/root_script"] as? RootScript)?.path

    val keys: Set<String> get() = values.keys
    val size: Int get() = values.size

    fun has(key: String): Boolean = key in values

    /** True when [key] is present and holds Nil. */
    fun isNil(key: String): Boolean = key in values && values[key] == null

    fun long(key: String): Long? = values[key] as? Long
    fun double(key: String): Double? = values[key] as? Double
    fun bool(key: String): Boolean? = values[key] as? Boolean
    fun string(key: String): String? = values[key] as? String
    fun nested(key: String): SceneImportOptions? = values[key] as? SceneImportOptions
    fun vector2(key: String): Vector2? = values[key] as? Vector2
    fun vector2i(key: String): Vector2i? = values[key] as? Vector2i
    fun vector3(key: String): Vector3? = values[key] as? Vector3
    fun vector3i(key: String): Vector3i? = values[key] as? Vector3i
    fun rect2i(key: String): Rect2i? = values[key] as? Rect2i
    fun color(key: String): Color? = values[key] as? Color
    fun rect2(key: String): Rect2? = values[key] as? Rect2
    fun vector4(key: String): Vector4? = values[key] as? Vector4
    fun vector4i(key: String): Vector4i? = values[key] as? Vector4i
    fun quaternion(key: String): Quaternion? = values[key] as? Quaternion
    fun plane(key: String): Plane? = values[key] as? Plane
    fun aabb(key: String): AABB? = values[key] as? AABB
    fun transform2D(key: String): Transform2D? = values[key] as? Transform2D
    fun basis(key: String): Basis? = values[key] as? Basis
    fun transform3D(key: String): Transform3D? = values[key] as? Transform3D
    fun projection(key: String): Projection? = values[key] as? Projection

    /** The Godot kind of each value, for diagnostics. */
    fun kind(key: String): String? = if (key !in values) null else when (values[key]) {
        null -> "Nil"
        is Long -> "int"
        is Double -> "float"
        is Boolean -> "bool"
        is String -> "String"
        is SceneImportOptions -> "Dictionary"
        is RootScript -> "Script"
        is Vector2 -> "Vector2"
        is Vector2i -> "Vector2i"
        is Vector3 -> "Vector3"
        is Vector3i -> "Vector3i"
        is Rect2i -> "Rect2i"
        is Color -> "Color"
        is Rect2 -> "Rect2"
        is Vector4 -> "Vector4"
        is Vector4i -> "Vector4i"
        is Quaternion -> "Quaternion"
        is Plane -> "Plane"
        is AABB -> "AABB"
        is Transform2D -> "Transform2D"
        is Basis -> "Basis"
        is Transform3D -> "Transform3D"
        is Projection -> "Projection"
        else -> "?"
    }

    override fun toString(): String = values.entries.sortedBy { it.key }.joinToString(",", "{", "}") { (k, v) -> "$k=$v" }
}

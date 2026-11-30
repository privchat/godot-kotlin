package godot.scripting

/**
 * Localized OpenType names reported by `TextServerExtension._font_get_ot_name_strings`.
 * Each language maps OpenType field names to their text as in Godot's built-in TextServer.
 */
class FontOpenTypeNames(languages: Map<String, Map<String, String>>) {
    val languages: Map<String, Map<String, String>> =
        languages.mapValues { (_, names) -> names.toMap() }
}

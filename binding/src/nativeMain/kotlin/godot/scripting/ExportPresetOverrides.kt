package godot.scripting

/**
 * Effective export options for EditorExportPlugin._get_export_options_overrides.
 * Godot hides these options and reads the overrides while retaining the user's configured values.
 * The bridge rejects an entire reply if an entry has an invalid name or text or repeats a key.
 */
class ExportPresetOverrides(val entries: List<Entry>) {
    sealed class Entry {
        abstract val name: String

        data class Toggle(override val name: String, val value: Boolean) : Entry()
        data class Text(override val name: String, val value: String) : Entry()
    }
}

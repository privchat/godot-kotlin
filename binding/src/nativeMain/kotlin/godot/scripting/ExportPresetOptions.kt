package godot.scripting

/**
 * Scalar defaults declared by a tool script in EditorExportPlatformExtension._get_export_options.
 * Godot stores the options on each EditorExportPreset and asks the platform for visibility and warnings.
 * The entire answer is refused for duplicate or invalid names, or when a preset's option budget is exceeded.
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
    }
}

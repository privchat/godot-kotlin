package test.project

import godot.api.EditorImportPlugin
import godot.api.FileAccess
import godot.api.GodotError
import godot.api.PropertyHint
import godot.api.ResourceSaver
import godot.api.Thread
import godot.api.asResource
import godot.scripting.EditorImportOutput
import godot.scripting.EditorImportSchema
import godot.scripting.EditorImportValue
import godot.scripting.EditorImportValues
import godot.scripting.Godot
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinTypedEditorImport : EditorImportPlugin() {
    private val enabled = StringName("enabled")
    private val mode = StringName("mode")
    private val basis = StringName("basis")
    private val weight = StringName("weight")
    private val suffix = StringName("suffix")
    private var first: EditorImportValues? = null
    private var imports = 0L
    private var visibleCalls = 0L
    private var hiddenCalls = 0L
    private var mainThread = true

    fun _get_importer_name(): String = "parity.typed.editor.import"
    fun _get_visible_name(): String = "Typed import options"
    fun _get_recognized_extensions(): List<String> = listOf("r144schema")
    fun _get_save_extension(): String = "res"
    fun _get_resource_type(): String = "Resource"
    fun _get_priority(): Double = 1.0
    fun _get_import_order(): Long = 0L
    fun _get_format_version(): Long = 3L
    fun _get_preset_count(): Long = 2L
    fun _get_preset_name(index: Long): String = if (index == 1L) "Upper output" else "Plain output"
    fun _can_import_threaded(): Boolean = false

    fun _get_import_options(path: String, preset: Long): EditorImportSchema {
        val toggle = EditorImportSchema.Option("enabled", EditorImportValue.Toggle(true))
        if (path.endsWith("malformed.r144schema")) {
            return EditorImportSchema(listOf(toggle, toggle.copy(defaultValue = EditorImportValue.Toggle(false))))
        }
        return EditorImportSchema(listOf(
            toggle,
            EditorImportSchema.Option("mode", EditorImportValue.Integer(preset), PropertyHint.ENUM, "Plain,Upper"),
            EditorImportSchema.Option("basis", EditorImportValue.Name(StringName("导入"))),
            EditorImportSchema.Option("weight", EditorImportValue.Decimal(1.25), PropertyHint.RANGE, "0,2,0.25"),
            EditorImportSchema.Option("suffix", EditorImportValue.Text("!")),
        ))
    }

    fun _get_option_visibility(path: String, option: StringName, options: EditorImportValues): Boolean {
        if (option != suffix) return true
        val visible = options.boolean(enabled) == true && options.name(basis) != null
        if (visible) visibleCalls++ else hiddenCalls++
        return visible
    }

    fun _import(
        path: String, savePath: String, options: EditorImportValues,
        platforms: EditorImportOutput, generated: EditorImportOutput,
    ): GodotError {
        imports++
        mainThread = mainThread && Thread.isMainThread()
        if (path.endsWith("malformed.r144schema")) {
            return if (options.size == 0) save("empty-schema", savePath) else GodotError.ERR_INVALID_DATA
        }
        val on = options.boolean(enabled) ?: return GodotError.ERR_INVALID_DATA
        val choice = options.integer(mode) ?: return GodotError.ERR_INVALID_DATA
        val name = options.name(basis) ?: return GodotError.ERR_INVALID_DATA
        val number = options.decimal(weight) ?: return GodotError.ERR_INVALID_DATA
        val end = options.string(suffix) ?: return GodotError.ERR_INVALID_DATA
        if (first == null) first = options
        val content = FileAccess.getFileAsString(path).trim()
        val changed = if (choice == 1L) content.uppercase() else content
        val text = "${name.text}:$changed:${if (on) end else ""}:$number"
        return save(text, savePath)
    }

    private fun save(text: String, path: String): GodotError {
        val resource = Godot.instantiateRef("Resource", this)
        return try {
            resource.asResource().resourceName = text
            ResourceSaver.save(resource.asResource(), "$path.res")
        } finally {
            resource.release()
        }
    }

    fun import_calls(): Long = imports
    fun visibility_calls(): Long = visibleCalls
    fun hidden_calls(): Long = hiddenCalls
    fun declaration_detached(): Boolean = first?.name(basis) == StringName("导入") && first?.integer(mode) == 0L
    fun main_thread(): Boolean = mainThread
}

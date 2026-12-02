// Matrix 3.9 (P5-174) — an EditorImportPlugin in Kotlin for `.kimp` text files: the editor's filesystem scan offers it
// every `.kimp`, `_import` reads the source and saves a Resource whose name is the file's text to
// `<save_path>.res` under `.godot/imported/`, which is what `load("res://….kimp")` then answers. Single-threaded
// (`_can_import_threaded` false), so the import runs on the editor's main thread.
// P5-183 — two presets: 0 "Plain" (suffix "", upper false) and 1 "Shout" (suffix "!", upper true). The editor asks
// `_get_import_options(path, preset)` for a preset's defaults when the Import dock applies it; the chosen values are
// written to that file's own `.import` and reach `_import` as its options, so each file keeps its own.
package test.project

import godot.api.EditorImportPlugin
import godot.api.FileAccess
import godot.api.GodotError
import godot.api.ResourceSaver
import godot.api.asResource
import godot.scripting.EditorImportOutput
import godot.scripting.Godot
import godot.scripting.PackedStringArray
import godot.scripting.Tool

@Tool
class KotlinImportPlugin : EditorImportPlugin() {
    private var rejectedImportOutputs: Pair<EditorImportOutput, EditorImportOutput>? = null
    private var rejectedImportStaged = false
    private var recognizedExtension = "kimp"
    private var importOrder = 0L
    private var formatVersion = 1L

    fun kotlin_set_import_metadata(extension: String, order: Long, version: Long) {
        recognizedExtension = extension
        importOrder = order
        formatVersion = version
    }

    fun rejected_import_closed_outputs(): Boolean {
        val (platformVariants, genFiles) = rejectedImportOutputs ?: return false
        rejectedImportOutputs = null
        val expected = "EditorImportOutput is only writable during its import callback"
        val closedPlatforms = try {
            platformVariants.add("late_platform")
            false
        } catch (error: IllegalStateException) {
            error.message == expected
        }
        val closedFiles = try {
            genFiles.add("res://late_import_artifact.txt")
            false
        } catch (error: IllegalStateException) {
            error.message == expected
        }
        return rejectedImportStaged && closedPlatforms && closedFiles
    }

    fun _get_importer_name(): String = "kotlin.$recognizedExtension"
    fun _get_visible_name(): String = "Kotlin text"
    fun _get_recognized_extensions(): List<String> {
        PipelineLog.note("import:extensions")
        return listOf(recognizedExtension)
    }
    fun _get_save_extension(): String = "res"
    fun _get_resource_type(): String = "Resource"
    private var presetCount = 2L

    fun kotlin_set_preset_count(count: Long) {
        presetCount = count
    }

    fun _get_preset_count(): Long = presetCount
    fun _get_preset_name(presetIndex: Long): String = if (presetIndex == 1L) "Shout" else "Plain"
    fun _get_import_options(path: String, presetIndex: Long): Any? {
        if (presetIndex != 0L) PipelineLog.note("import:options:${path.substringAfterLast('/')} preset=$presetIndex")
        val shout = presetIndex == 1L
        return listOf(mapOf("name" to "suffix", "default_value" to if (shout) "!" else ""),
                      mapOf("name" to "upper", "default_value" to shout))
    }
    fun _get_build_dependencies(path: String): PackedStringArray =
        if (path == "res://profile_import_witness.kimp")
            PackedStringArray(listOf("res://profile_dependency.tres"))
        else PackedStringArray(emptyList())

    fun _get_option_visibility(path: String, optionName: String, options: Any?): Boolean = true
    fun _get_priority(): Double = 1.0
    fun _get_import_order(): Long = importOrder
    fun _get_format_version(): Long = formatVersion
    fun _can_import_threaded(): Boolean = false

    fun _import(
        sourceFile: String, savePath: String, options: Any?,
        platformVariants: EditorImportOutput, genFiles: EditorImportOutput,
    ): GodotError {
        val malformed = if (sourceFile.startsWith("res://editor_import_wide_")) {
            val index = sourceFile.removePrefix("res://editor_import_wide_").removeSuffix(".kimp").toIntOrNull()
            index?.let { listOf(4294967296L, -4294967296L, 4294967300L, -4294967292L, -1L, 49L).getOrNull(it) }
        } else null
        if (sourceFile == "res://editor_import_rejected_output.kimp" ||
            sourceFile == "res://editor_import_throw_output.kimp" || malformed != null) {
            rejectedImportOutputs = platformVariants to genFiles
            rejectedImportStaged = platformVariants.add("rejected_platform") &&
                genFiles.add("res://rejected_import_artifact.txt")
            if (sourceFile == "res://editor_import_throw_output.kimp") error("editor-import-output-witness")
            return malformed?.let(::GodotError) ?: GodotError.ERR_INVALID_DATA
        }
        if (sourceFile == "res://editor_import_platform_output.kimp") {
            val windows = saveResource("WINDOWS_ONLY", "$savePath.windows.res")
            if (windows != GodotError.OK) return windows
            val macos = saveResource("MACOS_ONLY", "$savePath.macos.res")
            if (macos != GodotError.OK) return macos
            val added = platformVariants.add("windows") && platformVariants.add("macos")
            return if (added) GodotError.OK else GodotError.ERR_INVALID_DATA
        }
        val suffix = ((options as? Map<*, *>)?.get("suffix") as? String).orEmpty()
        val upper = (options as? Map<*, *>)?.get("upper") == true
        val read = FileAccess.getFileAsString(sourceFile).trim()
        val text = (if (upper) read.uppercase() else read) + suffix
        val saved = saveResource(text, "$savePath.res")
        if (recognizedExtension != "kimp") println("IMPORT_WIDTHS_VISIT $recognizedExtension")
        PipelineLog.note("import:$sourceFile=$text:${saved.value}")
        if (saved != GodotError.OK || sourceFile != "res://work.kimp") return saved
        val sidecarPath = "$savePath.note.txt"
        val sidecar = FileAccess.open(this, sidecarPath, FileAccess.ModeFlags.WRITE) ?: return GodotError.ERR_CANT_CREATE
        val completed = try {
            sidecar.storeString(text)
        } finally {
            sidecar.close()
            sidecar.release()
        }
        return if (completed && genFiles.add(sidecarPath)) GodotError.OK else GodotError.ERR_CANT_CREATE
    }

    private fun saveResource(text: String, path: String): GodotError {
        val resource = Godot.instantiateRef("Resource", this)
        return try {
            resource.asResource().resourceName = text
            ResourceSaver.save(resource.asResource(), path)
        } finally {
            resource.release()
        }
    }

    fun kotlin_state(): String = "script=KotlinImportPlugin"
}

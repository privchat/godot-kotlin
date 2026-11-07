// Matrix 3.9 (P5-175) — an EditorExportPlugin in Kotlin: `_export_begin` (with the debug flag the exporter passes)
// adds a marker file to the package, `_export_file` is offered every exported file and skips `res://pipeline/skip_me.txt`,
// `_export_end` closes the run. Each callback is logged to GODOT_KOTLIN_PIPELINE_LOG.
package test.project

import godot.api.EditorExportPlugin
import godot.scripting.GodotObject
import godot.scripting.Tool

@Tool
class KotlinExportPlugin : EditorExportPlugin() {
    private var offered = 0L

    fun _get_name(): String = "KotlinExport"

    fun _supports_platform(platform: GodotObject?): Boolean = true

    fun _export_begin(features: Any?, isDebug: Boolean, path: String, flags: Long) {
        offered = 0L
        PipelineLog.note("export:begin debug=$isDebug")
        val bytes = "written by the Kotlin export plugin".encodeToByteArray().map { it.toLong() }
        addFile("res://kotlin_export_marker.txt", bytes, false)
    }

    fun _export_file(path: String, type: String, features: Any?) {
        offered++
        if (path == "res://pipeline/skip_me.txt") {
            skip()
            PipelineLog.note("export:skip $path")
        }
    }

    fun _export_end() = PipelineLog.note("export:end offered=${offered > 0}")

    fun kotlin_state(): String = "script=KotlinExportPlugin"
}

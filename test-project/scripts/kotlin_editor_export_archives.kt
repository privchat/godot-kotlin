package test.project

import godot.api.EditorExportPlatform
import godot.api.EditorExportPreset
import godot.api.GodotError
import godot.scripting.EditorExportArchiveKind
import godot.scripting.EditorExportArchiveResult
import godot.scripting.Node
import godot.scripting.Tool
import godot.scripting.saveProjectArchive

@Tool
class KotlinEditorExportArchives : Node() {
    private var latest: EditorExportArchiveResult.Saved? = null
    private var retained: EditorExportArchiveResult.Saved? = null

    fun kotlin_state(): String = "script=KotlinEditorExportArchives"

    fun save_round(platform: EditorExportPlatform, preset: EditorExportPreset, path: String, mode: String): Long {
        latest = null
        val kind = when (mode) {
            "zip", "empty" -> EditorExportArchiveKind.ZIP
            "embedded" -> EditorExportArchiveKind.EMBEDDED_PACK
            "pack_patch" -> EditorExportArchiveKind.PACK_PATCH
            "zip_patch" -> EditorExportArchiveKind.ZIP_PATCH
            else -> EditorExportArchiveKind.PACK
        }
        if (mode == "legacy") {
            val report = platform.savePack(preset, true, path)
            val rows = report["so_files"] as? List<*> ?: return GodotError.FAILED.value
            val row = rows.firstOrNull() as? Map<*, *> ?: return GodotError.FAILED.value
            return if (row["tags"] is List<*>) GodotError.OK.value else GodotError.FAILED.value
        }
        return when (val answer = platform.saveProjectArchive(preset, true, path, kind)) {
            is EditorExportArchiveResult.Failed -> answer.error.value
            is EditorExportArchiveResult.Saved -> {
                latest = answer
                if (mode == "pack") retained = answer
                GodotError.OK.value
            }
        }
    }

    fun has_legacy(): Boolean = true
    fun has_result(): Boolean = latest != null
    fun has_embedded(): Boolean = latest?.embeddedPack != null
    fun embedded_start(): Long = latest?.embeddedPack?.start ?: -1L
    fun embedded_size(): Long = latest?.embeddedPack?.size ?: -1L
    fun empty_objects(): Boolean = latest?.sharedObjects?.isEmpty() == true
    fun objects_match(): Boolean = latest?.let(::matches) == true
    fun retained_match(): Boolean = retained?.let(::matches) == true

    private fun matches(result: EditorExportArchiveResult.Saved): Boolean {
        val rows = result.sharedObjects
        return rows.size == 2 && rows[0].path == "res://fixture/libalpha.dylib" &&
            rows[0].tags == listOf("arm64", "tooling") && rows[0].targetFolder == "bin/r149" &&
            rows[1].path == "res://fixture/libbeta.dylib" && rows[1].tags.isEmpty() && rows[1].targetFolder.isEmpty()
    }
}

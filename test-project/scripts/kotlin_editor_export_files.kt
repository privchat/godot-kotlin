package test.project

import godot.api.EditorExportPlatform
import godot.api.EditorExportPreset
import godot.api.GodotError
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.Tool
import godot.scripting.streamProjectFiles

@Tool
class KotlinEditorExportFiles : Node() {
    private val payload = byteArrayOf(0, 127, -128, -1)
    private val extra = byteArrayOf(-1, 0, -128, 127)
    private var original: ByteArray? = null

    fun kotlin_state(): String = "script=KotlinEditorExportFiles"

    fun run_round(platform: EditorExportPlatform, preset: EditorExportPreset, mode: String): Boolean {
        var visits = 0
        var payloadOkay = false
        var emptyOkay = false
        var extraOkay = false
        var projectOkay = false
        var sharedOkay = false
        var nestedOkay = false
        var sharedVisits = 0

        val result = platform.streamProjectFiles(this, preset, debug = true,
            maxFileBytes = when (mode) { "budget" -> 0; "parameter" -> -1; else -> 64 * 1024 * 1024 },
            onSharedObject = if (mode == "optional") null else { shared ->
                sharedVisits++
                if (shared.path == "res://fixture/libsample.dylib" && shared.tags == listOf("arm64", "macos") &&
                    shared.targetFolder == "tooling/r148"
                ) sharedOkay = true
                if (mode == "shared") GodotError.ERR_CANT_CREATE else GodotError.OK
            },
        ) { entry, bytes ->
            visits++
            if (mode == "cancel") return@streamProjectFiles GodotError.ERR_SKIP
            if (mode == "unknown") return@streamProjectFiles GodotError(Long.MAX_VALUE)
            if (mode == "success" && visits == 1) {
                nestedOkay = platform.streamProjectFiles(this, preset, true) { _, _ -> GodotError.FAILED } ==
                    GodotError.ERR_BUSY
            }
            when (entry.path) {
                "res://fixture/payload.probe" -> {
                    payloadOkay = bytes.contentEquals(payload) && entry.sourcePath == entry.path &&
                        entry.fileIndex >= 0 && entry.fileCount > 0
                    if (mode == "success") original = bytes
                }
                "res://fixture/empty.probe" -> emptyOkay = bytes.isEmpty()
                "res://fixture/sidecar.bin" -> extraOkay = bytes.contentEquals(extra)
                "res://project.binary" -> projectOkay = bytes.size > 4 && entry.sourcePath == "res://project.godot"
            }
            GodotError.OK
        }
        return when (mode) {
            "cancel" -> result == GodotError.ERR_SKIP && visits == 1
            "unknown" -> result == GodotError.FAILED && visits == 1
            "budget" -> result == GodotError.ERR_INVALID_DATA && visits <= 1 && !projectOkay
            "parameter" -> result == GodotError.ERR_INVALID_PARAMETER && visits == 0 && sharedVisits == 0
            "shared" -> result == GodotError.ERR_CANT_CREATE && sharedOkay && sharedVisits == 1 && !projectOkay
            "optional" -> result == GodotError.OK && sharedVisits == 0 && payloadOkay && emptyOkay && extraOkay && projectOkay &&
                original?.contentEquals(payload) == true
            else -> result == GodotError.OK && sharedOkay && sharedVisits == 1 && payloadOkay && emptyOkay && extraOkay &&
                projectOkay && nestedOkay
        }
    }

    fun legacy_continues(platform: EditorExportPlatform, preset: EditorExportPreset): Boolean {
        var visits = 0
        val save = Godot.makeCallableArgs(this, "export-unit-red") { visits++ }
        try {
            return platform.exportProjectFiles(preset, true, save) == GodotError.OK && visits > 1
        } finally {
            save.release()
        }
    }
}

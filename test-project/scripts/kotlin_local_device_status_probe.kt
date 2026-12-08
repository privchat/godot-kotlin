package test.project

import godot.api.EditorExportPlatformExtension
import godot.api.EditorExportPreset
import godot.api.GodotError
import godot.api.Image
import godot.api.ImageTexture
import godot.scripting.GodotObject
import godot.scripting.PackedStringArray
import godot.scripting.Tool

/** An inert editor device that only reports a result for the native menu. */
@Tool
class KotlinLocalDeviceStatusProbe : EditorExportPlatformExtension() {
    private var result = 0L
    private var calls = 0
    private var observation = ""
    private var offered = true
    private var changed = true
    private var logo: ImageTexture? = null

    fun _initialize() {
        val image = requireNotNull(Image.create(this, 2, 2, false, Image.Format.RGBA8))
        try {
            logo = requireNotNull(ImageTexture.createFromImage(this, image))
        } finally {
            image.release()
        }
    }

    fun _cleanup() {
        logo?.release()
        logo = null
    }

    fun _get_name(): String = "Local Preview Fixture"
    fun _get_os_name(): String = "LocalPreview"
    fun _get_logo(): GodotObject? = logo
    fun _get_options_count(): Long = if (offered) 1L else 0L
    fun _get_option_label(device: Long): String = if (device == 0L) "Inert Preview Device" else ""
    fun _get_platform_features(): PackedStringArray = PackedStringArray(emptyList())
    fun _get_preset_features(preset: EditorExportPreset): PackedStringArray = PackedStringArray(emptyList())
    fun _get_binary_extensions(preset: EditorExportPreset): PackedStringArray = PackedStringArray(emptyList())
    fun _has_valid_export_configuration(preset: EditorExportPreset, debug: Boolean): Boolean = true
    fun _has_valid_project_configuration(preset: EditorExportPreset): Boolean = true
    fun _export_project(preset: EditorExportPreset, debug: Boolean, path: String, flags: Long): GodotError =
        GodotError.ERR_UNAVAILABLE

    fun _poll_export(): Boolean {
        val pending = changed
        changed = false
        return pending
    }

    fun configure(code: Long, available: Boolean) {
        result = code
        offered = available
        changed = true
    }

    fun state(): String = "$calls:$observation"

    fun _run(preset: EditorExportPreset, device: Long, flags: Long): Long {
        calls++
        observation = "${preset.getCustomFeatures()}:$device:$flags"
        return result
    }
}

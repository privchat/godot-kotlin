package test.project

import godot.api.EditorExportPlatformExtension
import godot.api.EditorExportPreset
import godot.api.Image
import godot.api.ImageTexture
import godot.api.GodotError
import godot.scripting.Color
import godot.scripting.GodotObject
import godot.scripting.PackedStringArray
import godot.scripting.Tool

/** A data-only pack platform. Its output runs with a compatible Godot executable. */
@Tool
class KotlinCustomExportPlatform : EditorExportPlatformExtension() {
    private var logo: ImageTexture? = null

    fun _initialize() {
        if (logo != null) return
        val image = requireNotNull(Image.create(this, 2, 2, false, Image.Format.RGBA8))
        try {
            image.fill(Color(0.2, 0.5, 0.8, 1.0))
            logo = requireNotNull(ImageTexture.createFromImage(this, image))
        } finally {
            image.release()
        }
        PipelineLog.note("custom_platform:initialize")
    }

    fun _cleanup() {
        val texture = logo ?: return
        logo = null
        texture.release()
        PipelineLog.note("custom_platform:cleanup")
    }

    fun _get_name(): String = "Kotlin Pack"
    fun _get_os_name(): String = "KotlinPack"
    fun _get_logo(): GodotObject? = logo
    fun _get_platform_features(): PackedStringArray {
        PipelineLog.note("custom_platform:features:platform")
        return PackedStringArray(listOf("kotlin_platform"))
    }

    fun _get_preset_features(preset: EditorExportPreset): PackedStringArray {
        PipelineLog.note("custom_platform:features:preset")
        return PackedStringArray(if (hasPackFeature(preset)) listOf("kotlin_pack") else emptyList())
    }

    private fun hasPackFeature(preset: EditorExportPreset): Boolean =
        preset.getCustomFeatures().split(",").any { it.trim() == "kotlin_pack" }

    fun _get_binary_extensions(preset: EditorExportPreset): PackedStringArray =
        PackedStringArray(listOf("pck"))

    fun _has_valid_project_configuration(preset: EditorExportPreset): Boolean = true

    fun _has_valid_export_configuration(preset: EditorExportPreset, debug: Boolean): Boolean {
        val valid = hasPackFeature(preset)
        if (!valid) setConfigError("Kotlin Pack requires the kotlin_pack preset feature.")
        PipelineLog.note("custom_platform:validate:debug=$debug:valid=$valid")
        return valid
    }

    fun _export_project(preset: EditorExportPreset, debug: Boolean, path: String, flags: Long): Long {
        if (!path.endsWith(".pck")) {
            PipelineLog.note("custom_platform:reject_suffix")
            return GodotError.ERR_INVALID_PARAMETER.value
        }
        val result = savePack(preset, debug, path)["result"] as? Long ?: GodotError.FAILED.value
        PipelineLog.note("custom_platform:export:debug=$debug:result=$result")
        return result
    }

    fun packed_strings_echo(value: PackedStringArray): PackedStringArray = value
    fun kotlin_state(): String = "script=KotlinCustomExportPlatform"
}

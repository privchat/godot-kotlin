package test.project

import godot.api.GLTFDocumentExtension
import godot.api.GLTFState
import godot.api.GLTFTexture
import godot.api.GodotError
import godot.api.OS
import godot.api.Image
import godot.scripting.GltfImageExport
import godot.scripting.GltfTextureExport
import godot.scripting.PackedByteArray
import godot.scripting.PackedStringArray

class KotlinGltfImageExport : GLTFDocumentExtension() {
    private val format = "Probe PNG"
    private var invalidReply = false

    fun kotlin_state(): String = "script=KotlinGltfImageExport"

    fun configure_bad_reply() {
        invalidReply = true
    }

    fun _get_saveable_image_formats(): PackedStringArray = PackedStringArray(listOf(format))
    fun _get_image_file_extension(): String = ".png"

    fun _serialize_image_to_bytes(
        state: GLTFState, image: Image, metadata: GltfImageExport, selected: String, quality: Float,
    ): PackedByteArray {
        if (selected != format || metadata.name != "proof" || quality != 0.75f) return PackedByteArray(emptyList())
        if (!invalidReply) println("GLTF_IMAGE_EXPORT_CALLBACK embedded")
        metadata.setMimeType(if (invalidReply) "invalid/mime" else "image/png")
        return PackedByteArray(image.savePngToBuffer().map { it.toUByte() })
    }

    fun _save_image_at_path(state: GLTFState, image: Image, path: String, selected: String, quality: Float): GodotError {
        if (selected != format || quality != 0.75f) return GodotError.ERR_SKIP
        println("GLTF_IMAGE_EXPORT_CALLBACK external")
        return image.savePng(path)
    }

    fun _serialize_texture_json(
        state: GLTFState, metadata: GltfTextureExport, texture: GLTFTexture, selected: String,
    ): GodotError {
        if (selected != format) return GodotError.ERR_SKIP
        if (!invalidReply) println("GLTF_IMAGE_EXPORT_CALLBACK texture")
        metadata.setSource(if (invalidReply) texture.srcImage + 1L else texture.srcImage)
        return OS.getEnvironment("GODOT_KOTLIN_GLTF_EXPORT_ERROR").toLongOrNull()?.let(::GodotError) ?: GodotError.OK
    }
}

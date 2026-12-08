package test.project

import godot.api.GLTFDocumentExtension
import godot.api.GLTFNode
import godot.api.GLTFState
import godot.api.GLTFTexture
import godot.api.GodotError
import godot.api.Image
import godot.api.OS
import godot.scripting.GltfNodeJson
import godot.scripting.Node
import godot.scripting.PackedByteArray
import godot.scripting.PackedStringArray

class KotlinGltfErrorEdges : GLTFDocumentExtension() {
    private fun reply(stage: String): GodotError {
        if (OS.getEnvironment("GODOT_KOTLIN_GLTF_EDGE_STAGE") != stage) return GodotError.OK
        OS.setEnvironment("GODOT_KOTLIN_GLTF_EDGE_REACHED", stage)
        return GodotError(OS.getEnvironment("GODOT_KOTLIN_GLTF_EDGE_CODE").toLong())
    }

    fun _import_preflight(state: GLTFState, extensions: PackedStringArray): GodotError = reply("import_preflight")

    fun _parse_node_extensions(state: GLTFState, node: GLTFNode, extensions: GltfNodeJson): GodotError =
        reply("parse_node_extensions")

    fun _parse_image_data(state: GLTFState, bytes: PackedByteArray, mime: String, image: Image): GodotError =
        reply("parse_image_data")

    fun _parse_texture_json(state: GLTFState, json: GltfNodeJson, texture: GLTFTexture): GodotError =
        reply("parse_texture_json")

    fun _import_pre_generate(state: GLTFState): GodotError = reply("import_pre_generate")

    fun _import_node(state: GLTFState, node: GLTFNode, json: GltfNodeJson, target: Node): GodotError =
        reply("import_node")

    fun _import_post(state: GLTFState, root: Node?): GodotError = reply("import_post")

    fun _export_preflight(state: GLTFState, root: Node): GodotError = reply("export_preflight")

    fun _export_post(state: GLTFState): GodotError {
        OS.setEnvironment("GODOT_KOTLIN_GLTF_EDGE_SERIALIZED", "true")
        return reply("export_post")
    }

    fun _get_saveable_image_formats(): PackedStringArray = PackedStringArray(listOf("EdgePNG"))

    fun _get_image_file_extension(): String = ".png"

    fun _save_image_at_path(state: GLTFState, image: Image, path: String, format: String, quality: Float): GodotError {
        val code = reply("save_image_at_path")
        return if (code == GodotError.OK) image.savePng(path) else code
    }
}

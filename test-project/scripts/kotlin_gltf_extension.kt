package test.project

import godot.api.GLTFDocumentExtension
import godot.api.GLTFNode
import godot.api.GLTFState
import godot.api.GLTFTexture
import godot.api.GodotError
import godot.api.Image
import godot.scripting.GltfNodeJson
import godot.scripting.GltfNodeExport
import godot.scripting.GltfNodeJson.Value
import godot.scripting.Node
import godot.scripting.PackedByteArray
import godot.scripting.PackedStringArray
import godot.scripting.Vector3

class KotlinGltfExtension : GLTFDocumentExtension() {
    private var lastNodeJson: GltfNodeJson? = null
    private var lastExtensions: GltfNodeJson? = null
    private var lastTextureJson: GltfNodeJson? = null
    private var lastExport: GltfNodeExport? = null

    private var decodedImages = 0L
    private var imageExtensions = 0L
    private var lastPixels: List<Long> = emptyList()

    fun kotlin_state(): String = "script=KotlinGltfExtension"

    fun _get_supported_extensions(): PackedStringArray = PackedStringArray(listOf("EXT_kotlin_probe"))

    fun _import_preflight(state: GLTFState, extensions: PackedStringArray): GodotError =
        if (state.instanceId != 0L && "EXT_kotlin_probe" in extensions.values) GodotError.OK else GodotError.ERR_SKIP

    fun _parse_node_extensions(state: GLTFState, gltfNode: GLTFNode, extensions: GltfNodeJson): GodotError {
        if (state.instanceId == 0L || gltfNode.instanceId == 0L) return GodotError.ERR_INVALID_PARAMETER
        val position = extensionPosition(extensions) ?: return GodotError.OK
        lastExtensions = extensions
        gltfNode.position = position
        return GodotError.OK
    }

    fun kotlin_extension_snapshot_position(): Vector3 = lastExtensions?.let(::extensionPosition) ?: Vector3(0.0, 0.0, 0.0)

    private fun extensionPosition(extensions: GltfNodeJson): Vector3? {
        val payload = (extensions["EXT_kotlin_probe"] as? Value.Object)?.value ?: return null
        if (payload["enabled"] != Value.Flag(true)) return null
        val offset = payload["offset"] as? Value.Array ?: return null
        if (offset.size != 3) return null
        val x = (offset[0] as? Value.Number)?.value ?: return null
        val y = (offset[1] as? Value.Number)?.value ?: return null
        val z = (offset[2] as? Value.Number)?.value ?: return null
        return Vector3(x, y, z)
    }

    fun _parse_image_data(state: GLTFState, bytes: PackedByteArray, mime: String, image: Image): GodotError {
        val raw = bytes.values
        if (state.instanceId == 0L || image.instanceId == 0L || mime != "image/x-kotlin-rgba8" ||
            raw.size != 12 || raw.take(4) != listOf(75u.toUByte(), 84u.toUByte(), 76u.toUByte(), 78u.toUByte())
        ) return GodotError.OK
        image.setData(2L, 1L, false, Image.Format.FORMAT_RGBA8, raw.drop(4).map { it.toLong() })
        lastPixels = image.getData()
        decodedImages++
        return GodotError.OK
    }

    fun _get_image_file_extension(): String {
        imageExtensions++
        return ".ktpx"
    }

    fun kotlin_image_decode_witness(): String =
        "$decodedImages/$imageExtensions:" + lastPixels.joinToString(",")

    fun _parse_texture_json(state: GLTFState, json: GltfNodeJson, texture: GLTFTexture): GodotError {
        if (state.instanceId == 0L || texture.instanceId == 0L) return GodotError.ERR_INVALID_PARAMETER
        val source = replacementImage(json) ?: return GodotError.OK
        lastTextureJson = json
        texture.srcImage = source
        return GodotError.OK
    }

    fun kotlin_texture_snapshot_source(): Long = lastTextureJson?.let(::replacementImage) ?: -1L

    private fun replacementImage(json: GltfNodeJson): Long? {
        val extensions = (json["extensions"] as? Value.Object)?.value ?: return null
        val payload = (extensions["EXT_kotlin_probe"] as? Value.Object)?.value ?: return null
        if (payload["enabled"] != Value.Flag(true) || payload["replacement"] != Value.Number(1.0)) return null
        return 1L
    }

    fun _import_node(state: GLTFState, gltfNode: GLTFNode, json: GltfNodeJson, node: Node): GodotError {
        if (state.instanceId == 0L || gltfNode.instanceId == 0L) return GodotError.ERR_INVALID_PARAMETER
        val marker = marker(json) ?: return GodotError.OK
        lastNodeJson = json
        node.name = marker
        return GodotError.OK
    }

    fun kotlin_snapshot_marker(): String = lastNodeJson?.let(::marker).orEmpty()

    fun _export_preflight(state: GLTFState, root: Node): GodotError {
        lastExport = null
        return if (state.instanceId != 0L && root.name.startsWith("GltfExport")) GodotError.OK else GodotError.ERR_SKIP
    }

    fun _export_node(state: GLTFState, gltfNode: GLTFNode, json: GltfNodeExport, node: Node?): GodotError {
        if (state.instanceId == 0L || gltfNode.instanceId == 0L || node == null) return GodotError.OK
        val name = (json.json["name"] as? Value.Text)?.value ?: return GodotError.ERR_INVALID_DATA
        json.setExtra("kotlin_export_marker", Value.Text(name))
        json.setExtra("kotlin_export_enabled", Value.Flag(true))
        lastExport = json
        if (node.name == "GltfExportInvalid") json.setExtra("bad_number", Value.Number(Double.NaN))
        if (node.name == "GltfExportTooMany") {
            repeat(4097) { json.setExtra("field_$it", Value.Flag(false)) }
        }
        return if (node.name == "GltfExportCancelled") GodotError.ERR_SKIP else GodotError.OK
    }

    fun _export_post(state: GLTFState): GodotError {
        // A retained snapshot has no current writeback frame.
        lastExport?.setExtra("late_write", Value.Flag(true))
        lastExport = null
        return if (state.instanceId != 0L) GodotError.OK else GodotError.ERR_INVALID_PARAMETER
    }

    private fun marker(json: GltfNodeJson): String? {
        val extras = (json["extras"] as? Value.Object)?.value ?: return null
        val payload = extras["payload"] as? Value.Array ?: return null
        if (payload.size != 3 || payload[0] != Value.Flag(true) || payload[1] != Value.Nil) return null
        val score = (payload[2] as? Value.Object)?.value?.get("score")
        if (score != Value.Number(2.5)) return null
        return (extras["marker"] as? Value.Text)?.value
    }
}

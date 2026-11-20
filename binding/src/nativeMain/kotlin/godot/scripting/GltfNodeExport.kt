package godot.scripting

/**
 * Detached node JSON and staged custom extras for GLTFDocumentExtension._export_node.
 * Godot receives the edits together when the callback returns OK. This object carries no engine reference.
 */
class GltfNodeExport internal constructor(val json: GltfNodeJson) {
    internal val extras = LinkedHashMap<String, GltfNodeJson.Value>()

    fun setExtra(name: String, value: GltfNodeJson.Value) {
        extras[name] = value
    }
}

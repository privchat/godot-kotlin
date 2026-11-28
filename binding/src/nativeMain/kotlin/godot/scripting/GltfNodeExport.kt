package godot.scripting

import godot.binding.withBindingLock

/**
 * Detached node JSON and staged custom extras for GLTFDocumentExtension._export_node.
 * Godot receives the edits together when the callback returns OK. A retained object carries
 * no engine reference, and writes attempted after the callback ends are ignored.
 */
class GltfNodeExport internal constructor(val json: GltfNodeJson) {
    private val pending = PendingGltfExtras()

    fun setExtra(name: String, value: GltfNodeJson.Value) = pending.set(name, value)

    internal fun finish(): Map<String, GltfNodeJson.Value>? = pending.finish()
}

internal class PendingGltfExtras {
    private var edits: MutableMap<String, GltfNodeJson.Value>? = LinkedHashMap()

    fun set(name: String, value: GltfNodeJson.Value) {
        withBindingLock {
            val current = edits ?: return
            if (name !in current && current.size == 4096) {
                edits = null
                return
            }
            current[name] = value
        }
    }

    fun finish(): Map<String, GltfNodeJson.Value>? = withBindingLock {
        val result = edits
        edits = null
        result
    }
}

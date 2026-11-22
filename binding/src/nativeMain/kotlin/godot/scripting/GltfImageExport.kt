package godot.scripting

import godot.binding.withBindingLock

/** Staged MIME metadata for the payload of GLTFDocumentExtension._serialize_image_to_bytes. */
class GltfImageExport internal constructor(val name: String) {
    private val mime = GltfExportValue<String>()

    fun setMimeType(value: String) = mime.set(value)

    internal fun finish(): String? = mime.finish()
}

/** Staged texture-to-image association for GLTFDocumentExtension._serialize_texture_json. */
class GltfTextureExport internal constructor() {
    private val source = GltfExportValue<Long>()

    fun setSource(index: Long) = source.set(index)

    internal fun finish(): Long? = source.finish()
}

private class GltfExportValue<T> {
    private var open = true
    private var value: T? = null

    fun set(updated: T) = withBindingLock {
        if (open) value = updated
    }

    fun finish(): T? = withBindingLock {
        open = false
        val staged = value
        value = null
        staged
    }
}

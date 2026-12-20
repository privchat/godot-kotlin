package godot.binding

internal expect object KotlinGitStatus {
    fun register()
    fun unregister()
}

internal expect fun canonicalLocalPath(path: String): String?
internal expect fun readCanonicalLocalText(path: String, maxBytes: Int): String?

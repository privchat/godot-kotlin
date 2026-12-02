package godot.scripting

/** Property declarations for a glTF export extension's settings inspector. */
class GltfExportProperties(val properties: List<Property>) {
    data class Property(
        val name: String,
        val type: Long,
        val hint: Long,
        val hintString: String = "",
        val className: String = "",
        val usage: Long = 4L,
    )
}

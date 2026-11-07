package godot.scripting

/** An owned string snapshot that crosses the Kotlin script boundary as a Godot PackedStringArray. */
class PackedStringArray(values: List<String>) {
    val values: List<String> = values.toList()
}

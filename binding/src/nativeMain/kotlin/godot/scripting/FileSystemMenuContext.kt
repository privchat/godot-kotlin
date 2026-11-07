package godot.scripting

/**
 * A snapshot of the selected resource paths passed to the FileSystem dock's modern context menu.
 * The packed array is copied during the callback and the snapshot does not retain any engine value.
 */
class FileSystemMenuContext internal constructor(private val paths: List<String>) {
    val selectedFiles: List<String> get() = paths.toList()
}

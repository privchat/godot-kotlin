// The FileSystem dock offers both the modern Dictionary callback and the legacy PackedStringArray callback.
// Distinct labels and marker files let the probe verify each real menu action independently.
package test.project

import godot.api.EditorContextMenuPlugin
import godot.api.FileAccess
import godot.scripting.Callable
import godot.scripting.FileSystemMenuContext
import godot.scripting.Godot
import godot.scripting.Tool

@Tool
class KotlinContextMenu : EditorContextMenuPlugin() {
    private var mark: Callable? = null
    private var modernMark: Callable? = null

    private fun markFiles(paths: List<String>, suffix: String, event: String) {
        for (path in paths) {
            val file = FileAccess.open(this, "$path.$suffix", FileAccess.ModeFlags.WRITE)
            file?.storeString("marked by Kotlin: $path")
            file?.close()
            file?.release()
        }
        PipelineLog.note("ctx:$event:${paths.joinToString(",")}")
    }

    private fun markCallable(): Callable = mark ?: Godot.makeCallableArgs(this, "ctx_mark") { args ->
        markFiles(args.stringList(0), "kotlin-mark", "mark")
    }.also { mark = it }

    fun kotlin_modern_action(): Callable = modernMark ?: Godot.makeFileSystemMenuCallable(this, "ctx_modern_mark") { data ->
        val paths = data.selectedFiles
        if (isTextSelection(paths)) markFiles(paths, "kotlin-modern-mark", "modern-mark")
    }.also { modernMark = it }

    private fun isTextSelection(paths: List<String>): Boolean = paths.isNotEmpty() && paths.all { it.endsWith(".txt") }

    fun _get_menu_options(data: FileSystemMenuContext) {
        val paths = data.selectedFiles
        val offered = isTextSelection(paths)
        PipelineLog.note("ctx:options:${paths.joinToString(",")} offered=$offered")
        if (offered) addContextMenuItem("Mark with Kotlin (modern)", kotlin_modern_action())
    }

    fun _popup_menu(paths: List<String>) {
        val offered = isTextSelection(paths)
        PipelineLog.note("ctx:popup:${paths.joinToString(",")} offered=$offered")
        if (offered) addContextMenuItem("Mark with Kotlin", markCallable())
    }

    fun kotlin_state(): String = "script=KotlinContextMenu"
}

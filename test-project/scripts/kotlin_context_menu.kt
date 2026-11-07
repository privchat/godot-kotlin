// Matrix 3.9 (P5-201) — an EditorContextMenuPlugin in Kotlin for the FileSystem dock, registered by
// kotlin_context_menu_host.kt. When the dock's context menu opens for a selection, the engine asks the plugin for its
// items through `_popup_menu(paths)` (the bound PackedStringArray form; filesystem_dock.cpp:3767-3773 offers it next to
// `_get_menu_options(data)`, whose Dictionary carries the paths as a nested PackedStringArray this binding does not read
// — see logs/development/extension-point-selection-p5-201.txt). The plugin adds one item, "Mark with Kotlin", only when
// every selected path is a .txt file; choosing it makes the engine call the item's Kotlin Callable with the paths, which
// writes `<file>.kotlin-mark` next to each one. The Callable is made once per plugin instance and dies with it.
package test.project

import godot.api.EditorContextMenuPlugin
import godot.api.FileAccess
import godot.scripting.Callable
import godot.scripting.Godot
import godot.scripting.Tool

@Tool
class KotlinContextMenu : EditorContextMenuPlugin() {
    private var mark: Callable? = null

    private fun markCallable(): Callable = mark ?: Godot.makeCallableArgs(this, "ctx_mark") { args ->
        val paths = args.stringList(0)
        for (path in paths) {
            val file = FileAccess.open(this, "$path.kotlin-mark", FileAccess.ModeFlags.WRITE)
            file?.storeString("marked by Kotlin: $path")
            file?.close()
            file?.release()
        }
        PipelineLog.note("ctx:mark:${paths.joinToString(",")}")
    }.also { mark = it }

    fun _popup_menu(paths: List<String>) {
        val offered = paths.isNotEmpty() && paths.all { it.endsWith(".txt") }
        PipelineLog.note("ctx:popup:${paths.joinToString(",")} offered=$offered")
        if (offered) addContextMenuItem("Mark with Kotlin", markCallable())
    }

    fun kotlin_state(): String = "script=KotlinContextMenu"
}

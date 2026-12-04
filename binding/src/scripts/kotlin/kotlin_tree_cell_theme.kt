package test.project

import godot.api.EditorPlugin
import godot.api.Font
import godot.api.StyleBox
import godot.api.TreeItem
import godot.scripting.Tool

@Tool
class KotlinTreeCellTheme : EditorPlugin() {
    fun install_theme(item: TreeItem, column: Long, font: Font, style: StyleBox) {
        item.setCustomFont(column, font)
        item.setCustomStylebox(column, style)
    }

    fun clear_theme(item: TreeItem, column: Long) {
        item.setCustomFont(column, null)
        item.setCustomStylebox(column, null)
    }
}

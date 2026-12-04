package test.project

import godot.api.ItemList
import godot.api.PopupMenu
import godot.api.Texture2D
import godot.api.TreeItem
import godot.scripting.Node

class KotlinUiItemIconClear : Node() {
    fun set_icons(list: ItemList, menu: PopupMenu, item: TreeItem, texture: Texture2D?) {
        list.setItemIcon(-1, texture)
        menu.setItemIcon(-1, texture)
        item.setIcon(1, texture)
        item.setIconOverlay(1, texture)
    }

    fun reject_overwide(list: ItemList, menu: PopupMenu, item: TreeItem): Boolean {
        val wrapToLast = (1L shl 32) - 1
        val wrapToSecondColumn = (1L shl 32) + 1
        return listOf(
            runCatching { list.setItemIcon(wrapToLast, null) },
            runCatching { menu.setItemIcon(wrapToLast, null) },
            runCatching { item.setIcon(wrapToSecondColumn, null) },
            runCatching { item.setIconOverlay(wrapToSecondColumn, null) },
        ).all { it.exceptionOrNull() is IllegalArgumentException }
    }
}

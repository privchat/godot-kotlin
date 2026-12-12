package test.project

import godot.api.PopupMenu
import godot.api.TabContainer
import godot.api.moveChild
import godot.scripting.Node

class KotlinTabMenuTooltip : Node() {
    fun mutateTabs(tabs: TabContainer, action: String) {
        when (action) {
            "other" -> tabs.setTabTooltip(1, "Party updated")
            "update" -> tabs.setTabTooltip(0, "Inventory updated")
            "hide" -> tabs.setTabHidden(0, true)
            "show" -> tabs.setTabHidden(0, false)
            "reorder" -> tabs.moveChild(requireNotNull(tabs.getTabControl(0)), 2)
            "clear" -> tabs.setTabTooltip(0, "")
            else -> error("Unknown tab action: $action")
        }
    }

    fun mutateMenu(menu: PopupMenu, action: String) {
        when (action) {
            "other" -> menu.setItemTooltip(1, "Inspect updated")
            "update" -> menu.setItemTooltip(0, "Equip updated")
            "remove" -> menu.removeItem(0)
            "clear" -> menu.setItemTooltip(0, "")
            "restore" -> menu.setItemTooltip(0, "Inspect restored")
            "hide" -> menu.hide()
            else -> error("Unknown menu action: $action")
        }
    }
}

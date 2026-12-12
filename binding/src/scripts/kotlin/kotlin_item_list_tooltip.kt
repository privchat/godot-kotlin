package test.project

import godot.api.ItemList
import godot.scripting.Node

class KotlinItemListTooltip : Node() {
    fun mutate(list: ItemList, action: String) {
        when (action) {
            "other" -> list.setItemTooltip(1, "Updated other details")
            "update" -> list.setItemTooltip(0, "Updated item details")
            "fallback" -> list.setItemTooltip(0, "")
            "rename" -> list.setItemText(0, "Renamed token")
            "move" -> list.moveItem(1, 0)
            "remove" -> list.removeItem(0)
            "disable" -> list.setItemTooltipEnabled(0, false)
            "enable" -> list.setItemTooltipEnabled(0, true)
            "clear" -> list.clear()
            else -> error("Unknown item tooltip action: $action")
        }
    }
}

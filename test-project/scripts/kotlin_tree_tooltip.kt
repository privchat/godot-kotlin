package test.project

import godot.api.Tree
import godot.api.TreeItem
import godot.scripting.Node

class KotlinTreeTooltip : Node() {
    fun mutate(tree: Tree, item: TreeItem, action: String) {
        when (action) {
            "other" -> item.setTooltipText(0, "Changed left column")
            "cell" -> item.setTooltipText(1, "Updated status details")
            "fallback" -> item.setTooltipText(1, "")
            "rename" -> item.setText(1, "Updated status")
            "disable" -> tree.setAutoTooltip(false)
            "enable" -> tree.setAutoTooltip(true)
            "button" -> item.setButtonTooltipText(1, 0, "Updated row action")
            "header" -> tree.setColumnTitleTooltipText(1, "Updated column details")
            "clear-header" -> tree.setColumnTitleTooltipText(1, "")
            "collapse" -> item.setCollapsed(true)
            "expand" -> item.setCollapsed(false)
            "remove" -> requireNotNull(item.getParent()).removeChild(item)
            "clear" -> tree.clear()
            else -> error("Unknown tree tooltip action: $action")
        }
    }
}

package test.project

import godot.api.TabBar
import godot.api.TabContainer
import godot.scripting.Node

class KotlinTabNullIcons : Node() {
    fun clear_icons(bar: TabBar, container: TabContainer, index: Long) {
        bar.setTabIcon(index, null)
        bar.setTabButtonIcon(index, null)
        container.setTabIcon(index, null)
        container.setTabButtonIcon(index, null)
    }

    fun reject_overwide(bar: TabBar, container: TabContainer): Boolean {
        val invalid = (1L shl 32) + 2
        val results = listOf(
            runCatching { bar.setTabIcon(invalid, null) },
            runCatching { bar.setTabButtonIcon(invalid, null) },
            runCatching { container.setTabIcon(invalid, null) },
            runCatching { container.setTabButtonIcon(invalid, null) },
        )
        return results.all { it.exceptionOrNull() is IllegalArgumentException }
    }
}

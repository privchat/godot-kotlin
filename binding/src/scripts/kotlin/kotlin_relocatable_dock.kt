package test.project

import godot.api.EditorDock
import godot.scripting.Tool

@Tool
class KotlinRelocatableDock : EditorDock() {
    private val events = mutableListOf<String>()

    fun _update_layout_and_slot(layout: Long, slot: Long) {
        events += "$slot:$layout"
    }

    fun native_trail(): String = events.joinToString(",")
}

package test.project

import godot.api.EditorContextMenuPlugin
import godot.api.setMeta
import godot.scripting.Callable
import godot.scripting.EditorObjectMenuContext
import godot.scripting.Godot
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.Vector2

@Tool
class KotlinEditorObjectMenus : EditorContextMenuPlugin() {
    private var action: Callable? = null
    private var listing = ""
    private var received = ""
    private var position: Vector2? = null
    private var samePosition = false
    private var calls = 0L

    fun _get_menu_options(data: EditorObjectMenuContext) {
        listing = when (data) {
            is EditorObjectMenuContext.Canvas -> {
                position = data.mousePosition
                "canvas:${data.hoveredItems?.joinToString(",") { it.name }.orEmpty()}"
            }
            is EditorObjectMenuContext.InspectorProperty ->
                "property:${data.propertyName.text}:${data.editedObject?.asNodeOrNull()?.name.orEmpty()}"
        }
        if (listing == "canvas:" || data is EditorObjectMenuContext.InspectorProperty && data.row == null) return
        addContextMenuItem("Apply object menu action", menuAction())
    }

    private fun menuAction(): Callable = action ?: Godot.makeEditorObjectMenuCallable(this) { data ->
        calls++
        when (data) {
            is EditorObjectMenuContext.Canvas -> {
                val items = requireNotNull(data.hoveredItems)
                samePosition = data.mousePosition == position && data.mousePosition.x.isFinite() && data.mousePosition.y.isFinite()
                received = "canvas:${items.joinToString(",") { it.name }}"
                for (item in items) item.setMeta(StringName("object_menu_marks"), calls)
            }
            is EditorObjectMenuContext.InspectorProperty -> {
                val row = requireNotNull(data.row)
                val target = data.editedObject?.asNodeOrNull()?.name.orEmpty()
                received = "property:${data.propertyName.text}:$target"
                if (!row.isReadOnly()) row.emitChanged(data.propertyName, 4.5)
            }
        }
    }.also { action = it }

    fun listed_context(): String = listing
    fun activated_context(): String = received
    fun position_matches(): Boolean = samePosition
    fun action_calls(): Long = calls
}

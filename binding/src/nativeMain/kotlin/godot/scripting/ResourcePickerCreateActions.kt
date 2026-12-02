package godot.scripting

import godot.api.EditorResourcePicker
import godot.api.Engine
import godot.api.PopupMenu
import godot.api.Thread
import godot.binding.KotlinScriptType
import godot.binding.userBoundary

private const val FIRST_PICKER_ACTION_ID = 1_073_741_824L
private var nextPickerActionId = Int.MAX_VALUE.toLong()

/**
 * Creation actions scoped to one Kotlin picker script and the most recent native popup.
 *
 * Call [publish] from `_set_create_options` and return [handle] from `_handle_menu_selected`.
 * The high positive ID range starting at 2^30 is reserved for these actions. Use built-in
 * IDs and independent custom IDs below that range for other menu entries.
 */
class ResourcePickerCreateActions(private val picker: EditorResourcePicker) {
    class Item(val label: String, internal val onSelect: () -> Unit)

    private var popup: PopupMenu? = null
    private var actions: Map<Long, Item> = emptyMap()

    /** Replace the available actions. Invalid input clears the previous registration. */
    fun publish(menu: PopupMenu?, choices: List<Item>): Boolean {
        if (!canEdit() || menu == null || !menu.isAlive || menu.parent?.instanceId != picker.instanceId) return false
        clear()
        val items = choices.toList()
        val names = HashSet<String>()
        if (items.any { it.label.isBlank() || !names.add(it.label) }) return false
        if (items.size.toLong() > nextPickerActionId - FIRST_PICKER_ACTION_ID + 1) return false

        val staged = LinkedHashMap<Long, Item>()
        for ((offset, item) in items.withIndex()) {
            val id = nextPickerActionId - offset
            if (menu.getItemIndex(id) >= 0L) return false
            staged[id] = item
        }

        nextPickerActionId -= items.size
        for ((id, item) in staged) menu.addItem(item.label, id)
        popup = menu
        actions = staged
        return true
    }

    /** Consume a reserved ID even if its menu was rebuilt, removed or already used. */
    fun handle(id: Long): Boolean {
        if (id !in FIRST_PICKER_ACTION_ID..Int.MAX_VALUE.toLong()) return false
        if (!canEdit()) return true
        val item = actions[id] ?: return true
        val menu = popup ?: return true
        clear()
        if (!menu.isAlive || menu.parent?.instanceId != picker.instanceId) return true
        val index = menu.getItemIndex(id)
        if (index < 0L || menu.isItemDisabled(index) || menu.getItemText(index) != item.label ||
            (0L until menu.itemCount).count { menu.getItemId(it) == id } != 1
        ) return true

        userBoundary("EditorResourcePicker.createAction", Unit, block = item.onSelect)
        return true
    }

    private fun clear() {
        popup = null
        actions = emptyMap()
    }

    private fun canEdit(): Boolean =
        Thread.isMainThread() && Engine.isEditorHint() && picker.isAlive && picker.isEditable() &&
            KotlinScriptType.instanceState(picker.instanceId)?.scriptUser?.referenceIdentity === picker.referenceIdentity
}

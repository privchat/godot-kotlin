// Matrix 1.2/1.3 (P5-158) — the six Callable reads that need a real macOS display server: DisplayServer's global
// menu item / key callbacks and NativeMenu's item / key / popup-open / popup-close callbacks. The driver
// (scene/native_menu_probe.gd) sets each callback through the engine's public setter; this script reads it back as a
// Callable kept for this instance (P5-155's owner rule), calls the held copy, reads a fresh copy after the engine
// side replaced it, sees it go invalid when its target is freed, and releases it.
package test.project

import godot.api.DisplayServer
import godot.api.NativeMenu
import godot.scripting.Callable
import godot.scripting.Node
import godot.scripting.RID

class MenuStore : Node() {
    private val held = HashMap<String, Callable>()

    private fun read(kind: String, root: String, rid: RID, idx: Long): Callable? = when (kind) {
        "ds_item" -> DisplayServer.globalMenuGetItemCallback(this, root, idx)
        "ds_key" -> DisplayServer.globalMenuGetItemKeyCallback(this, root, idx)
        "nm_item" -> NativeMenu.getItemCallback(this, rid, idx)
        "nm_key" -> NativeMenu.getItemKeyCallback(this, rid, idx)
        "nm_open" -> NativeMenu.getPopupOpenCallback(this, rid)
        "nm_close" -> NativeMenu.getPopupCloseCallback(this, rid)
        else -> error("unknown kind $kind")
    }

    /** Reads [kind] and keeps it (releasing any copy kept before); answers what was read. */
    fun kotlin_hold(kind: String, root: String, rid: RID, idx: Long): String {
        held.remove(kind)?.release()
        val copy = read(kind, root, rid, idx) ?: return "null"
        held[kind] = copy
        return "held retained=${copy.isRetained} valid=${copy.isValid()}"
    }

    fun kotlin_call_held(kind: String, value: Long): Boolean = held[kind]?.callWith(value) ?: false

    /** A fresh read, called and released at once: what the engine holds *now*. */
    fun kotlin_call_fresh(kind: String, root: String, rid: RID, idx: Long, value: Long): String {
        val fresh = read(kind, root, rid, idx) ?: return "fresh=null"
        val ran = fresh.callWith(value)
        return "fresh_ran=$ran fresh_released=${fresh.release()}"
    }

    fun kotlin_valid(kind: String): Boolean = held[kind]?.isValid() ?: false

    fun kotlin_release(kind: String): String {
        val copy = held.remove(kind) ?: return "released=none"
        return "released=${copy.release()} again=${copy.release()}"
    }

    fun kotlin_state(): String = "script=MenuStore held=${held.keys.sorted().joinToString(",")}"
}

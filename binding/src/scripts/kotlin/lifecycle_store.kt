// P5-17 — engine virtuals beyond the four lifecycle callbacks, on a Node2D script (matrix 1.15):
//  * `_notification(what)` — every notification `Object::notification` hands the script instance, including a custom
//    number sent with `node.notification(…)`, as GDScript's and C#'s `_notification` receive them;
//  * `_input` / `_unhandled_input` / `_unhandled_key_input` / `_shortcut_input` — Node turns input processing on for
//    each one the script answers `has_method` for, and the viewport delivers events in that order;
//  * `_draw` (a CanvasItem virtual) on a Node2D, not only on a Control.
package test.project

import godot.api.InputEvent
import godot.api.asInputEventKeyOrNull
import godot.scripting.Node2D

class LifecycleStore : Node2D() {
    var notes = ArrayList<Long>()
    var inputs = 0L
    var unhandled = 0L
    var unhandledKeys = 0L
    var shortcuts = 0L
    var lastKey = 0L
    var draws = 0L

    fun _notification(what: Long) {
        // Only the numbers the probe asserts on, so the list does not depend on the engine's internal traffic.
        if (what == 9001L || what == 13L /* READY */ || what == 10L /* ENTER_TREE */ || what == 11L /* EXIT_TREE */) {
            notes.add(what)
        }
    }

    fun _input(event: InputEvent) {
        val key = event.asInputEventKeyOrNull() ?: return
        if (key.pressed) {
            inputs += 1L
            lastKey = key.keycode.value
        }
    }

    fun _shortcut_input(event: InputEvent) {
        if (event.asInputEventKeyOrNull()?.pressed == true) shortcuts += 1L
    }

    fun _unhandled_key_input(event: InputEvent) {
        if (event.asInputEventKeyOrNull()?.pressed == true) unhandledKeys += 1L
    }

    fun _unhandled_input(event: InputEvent) {
        if (event.asInputEventKeyOrNull()?.pressed == true) unhandled += 1L
    }

    fun _draw() {
        draws += 1L
    }

    fun kotlin_state(): String =
        "script=LifecycleStore notes=${notes.joinToString(",")} inputs=$inputs shortcuts=$shortcuts unhandled_keys=$unhandledKeys " +
            "unhandled=$unhandled key=$lastKey draws=$draws"
}

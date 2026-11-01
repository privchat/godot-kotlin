// Second script for multi-script loading verification.
// The generated resource-path registry maps this file to Enemy; no filename convention is required.
package test.project

import godot.scripting.Export
import godot.scripting.GodotScript

class Enemy : GodotScript() {
    @Export var health: Long = 100

    @Export(range = "0.0,10.0,0.5") var speed: Double = 2.0

    var attackPower = 10L
    var targetName = "player"

    fun _ready() {
        attackPower = 15L
    }

    fun _enter_tree() {
    }

    fun _exit_tree() {
    }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName health=$health speed=$speed attack=$attackPower target=$targetName"
    }

    fun kotlin_attack(): String {
        return "enemy attacks for $attackPower"
    }

    fun kotlin_set_target(name: String): String {
        targetName = name
        return "target=$targetName"
    }

    fun _get_property_warning(property: String): String {
        return if (property == "health") "kotlin: health is managed by the script" else ""
    }

    fun _is_read_only(): Boolean = false
}

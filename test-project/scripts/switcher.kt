// P2-16 — a whole-scene change requested from Kotlin: `SceneTree.change_scene_to_packed` with a scene this script
// loaded for itself. The node running this script is freed by the change, so the outcome is checked by the *target*
// scene (`scene/scene_change_target.gd`), which also mounts this same script on one of its nodes to show a Kotlin
// script comes up in the scene that replaced the old one.
package test.project

import godot.api.ResourceLoader
import godot.api.asPackedScene
import godot.api.getTree
import godot.scripting.Export
import godot.scripting.Node2D

class Switcher : Node2D() {
    @Export var role: String = "caller"
    var readyCount = 0L

    override fun _ready() {
        readyCount += 1L
    }

    /** Loads [path] for this instance and asks the tree to switch to it; answers the engine's `Error` code. */
    fun kotlin_switch(path: String): Long {
        val loaded = ResourceLoader.load(this, path) ?: return -1L
        val tree = getTree() ?: return -2L
        val error = tree.changeSceneToPacked(loaded.asPackedScene())
        loaded.release()
        return error.value
    }

    fun kotlin_state(): String = "script=Switcher role=$role ready=$readyCount"
}

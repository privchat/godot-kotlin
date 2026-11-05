// Title screen: shows the saved best score; Start switches to the level.
package dodge

import godot.api.asLabel
import godot.api.getTree
import godot.scripting.Godot
import godot.api.Control

class TitleScreen : Control() {
    override fun _ready() {
        getNode("Best").asLabel().text = "Best ${Records.best(this)}"
        Godot.connectArgs(getNode("Start"), "pressed", this) { start() }
    }

    fun start() {
        getTree()?.changeSceneToFile("res://scenes/game.tscn")
    }

    fun kotlin_state(): String = "script=TitleScreen best=${Records.best(this)}"
}

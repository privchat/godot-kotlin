// Game over: the run's score and the best; Again returns to the title.
package dodge

import godot.api.Control
import godot.api.asLabel
import godot.api.getTree
import godot.scripting.Godot

class GameOverScreen : Control() {
    override fun _ready() {
        getNode("Result").asLabel().text = "Score ${Records.lastScore}  Best ${Records.best(this)}"
        Godot.connectArgs(getNode("Again"), "pressed", this) { getTree()?.changeSceneToFile("res://scenes/title.tscn") }
    }

    fun kotlin_state(): String = "script=GameOverScreen last=${Records.lastScore} best=${Records.best(this)}"
}

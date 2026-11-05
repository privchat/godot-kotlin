// The game's tuning, as a Kotlin custom Resource authored in the editor (res://data/normal.tres): the game root
// exports `settings: DodgeSettings?`, so the field it reads is this Kotlin object itself.
package dodge

import godot.api.Resource
import godot.scripting.Export
import godot.scripting.GlobalClass

@GlobalClass
class DodgeSettings : Resource() {
    @Export var lives: Long = 3
    @Export var enemySpeed: Double = 160.0
    @Export var spawnEvery: Double = 0.8
    @Export var playerSpeed: Double = 260.0
}

// The level: spawns enemies from a PackedScene, counts survived time as score, shows score and lives in the HUD, and
// on the last hit records the score and switches to the game-over screen.
package dodge

import godot.api.PackedScene
import godot.api.asArea2D
import godot.api.asLabel
import godot.api.getTree
import godot.binding.asDodgeEnemy
import godot.binding.asDodgePlayer
import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.Node2D
import godot.scripting.Vector2
import kotlin.random.Random

class GameRoot : Node2D() {
    @Export var settings: DodgeSettings? = null
    @Export var enemyScene: PackedScene? = null
    @Export var seed: Long = 7

    var elapsed = 0.0
    var spawned = 0L
    var over = false
    private var leaving = false
    private var sinceSpawn = 0.0
    private var random = Random(7)

    val score: Long get() = (elapsed * 10.0).toLong()

    override fun _ready() {
        random = Random(seed)
        val tuning = settings
        val player = getNode("Player").asDodgePlayer() ?: return
        if (tuning != null) {
            player.lives = tuning.lives
            player.speed = tuning.playerSpeed
        }
        Godot.connectArgs(player, "damaged", this) { args -> onDamaged(args.long(0)) }
        refreshHud(player.lives)
    }

    override fun _process(delta: Double) {
        if (over) {
            if (!leaving) {
                leaving = true
                Records.submit(this, score)
                getTree()?.changeSceneToFile("res://scenes/game_over.tscn")
            }
            return
        }
        elapsed += delta
        sinceSpawn += delta
        val every = settings?.spawnEvery ?: 0.8
        if (sinceSpawn >= every) {
            sinceSpawn = 0.0
            spawn(40.0 + random.nextDouble() * 560.0)
        }
        refreshHud(getNode("Player").asDodgePlayer()?.lives ?: 0L)
    }

    /** One enemy at [x] on the top edge (the autoplay driver also calls it to aim one at the player). */
    fun spawn(x: Double): Long {
        val scene = enemyScene ?: return -1L
        val node = scene.instantiate() ?: return -1L
        val enemy = node.asArea2D()
        enemy.position = Vector2(x, -20.0)
        node.asDodgeEnemy()?.speed = settings?.enemySpeed ?: 160.0
        getNode("Enemies").addChild(node)
        spawned += 1L
        return spawned
    }

    private fun onDamaged(livesLeft: Long) {
        refreshHud(livesLeft)
        // The hit arrives inside a physics callback (body_entered), where the engine forbids removing collision
        // objects; the scene change happens on the next idle frame instead.
        if (livesLeft <= 0L) over = true
    }

    private fun refreshHud(lives: Long) {
        getNode("HUD/Score").asLabel().text = "Score $score"
        getNode("HUD/Lives").asLabel().text = "Lives $lives"
    }

    fun kotlin_state(): String = "script=GameRoot score=$score spawned=$spawned over=$over"
}

// Helper code (not a script): the best score on disk and the last run's score in memory across scene changes.
package dodge

import godot.api.ResourceLoader
import godot.api.ResourceSaver
import godot.api.asResource
import godot.api.getMeta
import godot.api.setMeta
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.StringName

object Records {
    const val PATH = "user://kotlin_dodge_best.tres"
    var lastScore = 0L

    fun best(owner: GodotScript): Long {
        if (!ResourceLoader.exists(PATH)) return 0L
        val saved = ResourceLoader.load(owner, PATH, "", ResourceLoader.CacheMode.IGNORE) ?: return 0L
        val value = saved.getMeta(StringName("best"), 0L) as? Long ?: 0L
        saved.release()
        return value
    }

    /** Saves [score] if it beats the stored best; answers the best after the call. */
    fun submit(owner: GodotScript, score: Long): Long {
        lastScore = score
        val best = best(owner)
        if (score <= best) return best
        val record = Godot.instantiateRef("Resource", owner)
        record.setMeta(StringName("best"), score)
        ResourceSaver.save(record.asResource(), PATH)
        record.release()
        return score
    }
}

// P3-2d — exports typed as wrapper classes: the Inspector offers a resource picker filtered to `Texture2D` /
// `PackedScene` / `LabelSettings` and a node picker filtered to `CharacterBody2D`, and the Kotlin field is that
// wrapper type, so `icon.getWidth()` and `level.instantiate()` are ordinary calls. A resource export owns one reference
// through the same property lease a `RefCounted?` export takes; a write of the wrong class is refused.
package test.project

import godot.api.CharacterBody2D
import godot.api.LabelSettings
import godot.api.PackedScene
import godot.api.Texture2D
import godot.scripting.Export
import godot.scripting.Node2D

class Loadout : Node2D() {
    @Export var icon: Texture2D? = null
    @Export var level: PackedScene? = null
    @Export var settings: LabelSettings? = null
    @Export var body: CharacterBody2D? = null

    var spawned = 0L

    fun kotlin_icon_width(): Long = icon?.getWidth() ?: -1L

    fun kotlin_spawn(): Long {
        val scene = level ?: return -1L
        val node = scene.instantiate() ?: return -2L
        addChild(node)
        spawned += 1L
        return childCount
    }

    fun kotlin_body_name(): String = body?.name ?: "none"

    fun kotlin_set_icon(texture: Texture2D?) {
        icon = texture
    }

    fun kotlin_state(): String =
        "script=Loadout icon=${icon?.instanceId ?: 0L} level=${level?.instanceId ?: 0L} " +
            "settings=${settings?.instanceId ?: 0L} body=${kotlin_body_name()} spawned=$spawned"
}

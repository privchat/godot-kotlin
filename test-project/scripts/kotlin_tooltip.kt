package test.project

import godot.api.EditorResourceTooltipPlugin
import godot.api.asControlOrNull
import godot.api.asLabel
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.Tool
import godot.scripting.Vector2i

@Tool
class KotlinTooltip : EditorResourceTooltipPlugin() {
    fun _handles(type: String): Boolean = type == "CompressedTexture2D"

    fun _make_tooltip_for_path(path: String, metadata: Map<String, Vector2i>, base: GodotObject?): GodotObject? {
        val tooltip = base?.asControlOrNull() ?: return null
        val marker = Godot.instantiate("Label").asLabel()
        marker.name = "KotlinTooltipParityLabel"
        val size = metadata["dimensions"]
        marker.text = if (size == null) "Kotlin tooltip" else "Kotlin tooltip ${size.x}x${size.y}"
        tooltip.addChild(marker)
        PipelineLog.note("tooltip:$path:${marker.text}")
        return tooltip
    }

    fun kotlin_state(): String = "script=KotlinTooltip"
}

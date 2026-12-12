package test.project

import godot.api.RichTextLabel
import godot.api.Texture2D
import godot.scripting.Node

class KotlinRichImageTooltip : Node() {
    fun add_icon(label: RichTextLabel, texture: Texture2D, key: String, tooltip: String) {
        label.addImage(texture, width = 32.0, height = 24.0, key = key, tooltip = tooltip)
    }

    fun change_tip(label: RichTextLabel, key: String, tooltip: String) {
        label.updateImage(key, RichTextLabel.ImageUpdateMask.TOOLTIP, null, tooltip = tooltip)
    }

    fun clear_log(label: RichTextLabel) {
        label.clear()
    }
}

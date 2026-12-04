package test.project

import godot.api.AudioStream
import godot.api.EditorPlugin
import godot.api.Font
import godot.api.StyleBox
import godot.api.Texture2D
import godot.api.Theme
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinThemeEmptyResourceSlots : EditorPlugin() {
    private val item = StringName("KotlinParityCustom")
    private val type = StringName("Button")

    fun install_slots(theme: Theme, icon: Texture2D, font: Font, style: StyleBox, sound: AudioStream) {
        theme.setIcon(item, type, icon)
        theme.setFont(item, type, font)
        theme.setStylebox(item, type, style)
        theme.setSound(item, type, sound)
    }

    fun clear_slots(theme: Theme) {
        theme.setIcon(item, type, null)
        theme.setFont(item, type, null)
        theme.setStylebox(item, type, null)
        theme.setSound(item, type, null)
    }
}

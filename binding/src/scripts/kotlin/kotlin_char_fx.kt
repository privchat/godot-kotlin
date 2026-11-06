// Matrix 1.15 (P5-159) — a RichTextEffect written in Kotlin: RichTextLabel calls `_process_custom_fx` for every glyph
// inside `[kfx]…[/kfx]` while it draws, handing the engine's CharFXTransform; the effect tints and offsets the glyph.
package test.project

import godot.api.CharFXTransform
import godot.api.RichTextEffect
import godot.scripting.Color
import godot.scripting.Export
import godot.scripting.Vector2

class KotlinCharFx : RichTextEffect() {
    @Export var bbcode: String = "kfx"
    var glyphs = 0L
    var maxIndex = -1L

    fun _process_custom_fx(charFx: CharFXTransform): Boolean {
        glyphs++
        if (charFx.relativeIndex > maxIndex) maxIndex = charFx.relativeIndex
        charFx.color = Color(1.0, 0.0, 0.0, 1.0)
        charFx.offset = Vector2(0.0, 2.0)
        return true
    }

    fun kotlin_state(): String = "script=KotlinCharFx glyphs=${glyphs > 0} max_index=$maxIndex"
}

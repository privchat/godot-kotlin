package test.project

import godot.api.AnimationNodeExtension
import godot.scripting.Tool

@Tool
class KotlinAnimationCaption : AnimationNodeExtension() {
    private var caption = "Preview 初"
    private var calls = 0L

    fun _get_caption(): String {
        calls += 1
        return caption
    }

    fun kotlin_set_caption(value: String) {
        caption = value
        emitChanged()
    }

    fun kotlin_caption_calls(): Long = calls
    fun kotlin_state(): String = "script=KotlinAnimationCaption"
}

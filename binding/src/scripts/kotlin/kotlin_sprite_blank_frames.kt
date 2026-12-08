package test.project

import godot.api.AnimatedTexture
import godot.api.SpriteFrames
import godot.api.Texture2D
import godot.scripting.Node
import godot.scripting.StringName

class KotlinSpriteBlankFrames : Node() {
    fun add_blank(frames: SpriteFrames, clip: StringName) =
        frames.addFrame(clip, null, 2.0, 1)

    fun clear_frame(frames: SpriteFrames, clip: StringName) =
        frames.setFrame(clip, 2, null, 3.0)

    fun set_animated_texture_frame(animation: AnimatedTexture, frame: Long, texture: Texture2D?) =
        animation.setFrameTexture(frame, texture)

    fun reject_overwide_animated_frame(animation: AnimatedTexture): Boolean =
        runCatching { animation.setFrameTexture((1L shl 32) + 1, null) }.exceptionOrNull() is IllegalArgumentException

    fun reject_overwide(frames: SpriteFrames, clip: StringName): Boolean {
        val offset = 1L shl 32
        val addResult = runCatching { frames.addFrame(clip, null, 2.0, offset + 1) }
        val clearResult = runCatching { frames.setFrame(clip, offset + 2, null, 3.0) }
        return addResult.exceptionOrNull() is IllegalArgumentException &&
            clearResult.exceptionOrNull() is IllegalArgumentException
    }
}

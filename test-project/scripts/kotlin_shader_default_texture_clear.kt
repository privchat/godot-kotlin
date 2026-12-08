package test.project

import godot.api.EditorPlugin
import godot.api.Shader
import godot.api.Texture
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinShaderDefaultTextureClear : EditorPlugin() {
    private val sampler = StringName("layers")

    fun bind_defaults(shader: Shader, first: Texture, second: Texture) {
        shader.setDefaultTextureParameter(sampler, first)
        shader.setDefaultTextureParameter(sampler, second, 1L)
    }

    fun clear_default(shader: Shader, index: Long) =
        shader.setDefaultTextureParameter(sampler, null, index)

    fun bind_default(shader: Shader, value: Texture) =
        shader.setDefaultTextureParameter(sampler, value)
}

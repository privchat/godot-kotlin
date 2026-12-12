package test.project

import godot.api.Shader
import godot.api.Texture
import godot.scripting.Node
import godot.scripting.StringName

class KotlinShaderDefaultTextureRender : Node() {
    private val sampler = StringName("layers")

    fun set_default(shader: Shader, index: Long, texture: Texture?) =
        shader.setDefaultTextureParameter(sampler, texture, index)
}

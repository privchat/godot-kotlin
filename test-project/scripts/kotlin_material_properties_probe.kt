package test.project

import godot.api.Material
import godot.api.Shader
import godot.api.notifyPropertyListChanged
import godot.scripting.RID

class KotlinMaterialPropertiesProbe : Material() {
    private var pass = false
    private var priority = false
    private var shaderMode = Shader.Mode.TEXTURE_BLIT.value
    private var modeQueries = 0L
    private var shaderQueries = 0L

    fun kotlin_material_options(nextPass: Boolean, renderPriority: Boolean) {
        pass = nextPass
        priority = renderPriority
        notifyPropertyListChanged()
    }

    fun _can_do_next_pass(): Boolean = pass
    fun _can_use_render_priority(): Boolean = priority

    fun kotlin_shader_mode(textureBlit: Boolean) {
        shaderMode = if (textureBlit) Shader.Mode.TEXTURE_BLIT.value else Shader.Mode.CANVAS_ITEM.value
    }

    fun kotlin_shader_mode_raw(mode: Long) {
        shaderMode = mode
    }

    fun kotlin_shader_queries(): String = "$modeQueries:$shaderQueries"

    fun _get_shader_mode(): Shader.Mode {
        modeQueries += 1L
        return Shader.Mode(shaderMode)
    }

    fun _get_shader_rid(): RID {
        shaderQueries += 1L
        // The native inspection request reaches this callback; an invalid RID suppresses the visualizer.
        return RID(0L)
    }

    fun kotlin_state(): String = "script=KotlinMaterialPropertiesProbe"
}

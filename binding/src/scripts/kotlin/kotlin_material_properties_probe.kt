package test.project

import godot.api.Material
import godot.api.notifyPropertyListChanged

class KotlinMaterialPropertiesProbe : Material() {
    private var pass = false
    private var priority = false

    fun kotlin_material_options(nextPass: Boolean, renderPriority: Boolean) {
        pass = nextPass
        priority = renderPriority
        notifyPropertyListChanged()
    }

    fun _can_do_next_pass(): Boolean = pass
    fun _can_use_render_priority(): Boolean = priority

    fun kotlin_state(): String = "script=KotlinMaterialPropertiesProbe"
}

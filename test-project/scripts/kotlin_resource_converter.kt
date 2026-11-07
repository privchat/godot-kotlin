// Matrix 3.9 (P5-189) — an EditorResourceConversionPlugin in Kotlin, registered by kotlin_converter_host.kt. When the
// Inspector's resource picker opens its menu for a property, the editor asks every registered conversion plugin
// whether it `_handles` the edited resource (BoxShape3D only here) and what it `_converts_to` (SphereShape3D), and adds
// "Convert to SphereShape3D"; choosing it calls `_convert`, whose answer the picker assigns to the property.
//
// Ownership: the sphere is made through an owned ticket (`instantiateRef(…, this)`) and returned — the engine's Variant
// takes its own reference on return. The ticket is kept until the next conversion releases it, or until this
// instance dies and the owner rule returns it, so nothing outlives the plugin.
package test.project

import godot.api.EditorResourceConversionPlugin
import godot.api.asBoxShape3D
import godot.api.asSphereShape3D
import godot.scripting.Godot
import godot.scripting.GodotObject
import godot.scripting.RefCounted
import godot.scripting.Tool

@Tool
class KotlinResourceConverter : EditorResourceConversionPlugin() {
    private var lastMade: RefCounted? = null

    fun _converts_to(): String {
        PipelineLog.note("convert:to")
        return "SphereShape3D"
    }

    fun _handles(resource: GodotObject?): Boolean {
        val handles = resource?.className == "BoxShape3D"
        PipelineLog.note("convert:handles:${resource?.className}=$handles")
        return handles
    }

    fun _convert(resource: GodotObject?): RefCounted? {
        val box = resource?.asBoxShape3D() ?: return null
        val radius = box.size.x / 2.0
        lastMade?.release()
        val made = Godot.instantiateRef("SphereShape3D", this)
        made.asSphereShape3D().radius = radius
        lastMade = made
        PipelineLog.note("convert:convert:BoxShape3D size.x=${box.size.x} -> SphereShape3D radius=$radius")
        return made
    }

    fun kotlin_state(): String = "script=KotlinResourceConverter"
}

package test.project

import godot.api.EditorResourceConversionPlugin
import godot.api.Engine
import godot.api.Resource
import godot.api.asBoxShape3DOrNull
import godot.api.asSphereShape3D
import godot.api.getMeta
import godot.api.setMeta
import godot.scripting.EditorResourceConversionResult
import godot.scripting.GodotObject
import godot.scripting.StringName
import godot.scripting.Tool
import godot.scripting.prepareConvertedResource

@Tool
class KotlinConverterOwnership : EditorResourceConversionPlugin() {
    private var previousConversion: EditorResourceConversionResult? = null

    fun _converts_to(): String = "SphereShape3D"

    fun _handles(resource: GodotObject?): Boolean {
        note("outside_refused", prepareConvertedResource("SphereShape3D") == null)
        return resource?.asBoxShape3DOrNull() != null
    }

    fun _convert(resource: Resource): EditorResourceConversionResult? {
        val box = resource.asBoxShape3DOrNull() ?: return null
        check(prepareConvertedResource("Node") == null)
        check(prepareConvertedResource("SphereShape3D") {
            note("discard_id", it.instanceId)
            false
        } == null)
        prepareConvertedResource("SphereShape3D") {
            note("spare_id", it.instanceId)
            true
        }
        val decline = Engine.getMeta(StringName("converter_ownership_decline")) == true
        if (decline) {
            note("selected_id", 0L)
            return previousConversion.also { previousConversion = null }
        }
        val selected = prepareConvertedResource("SphereShape3D") {
            it.asSphereShape3D().radius = box.size.x / 2.0
            note("selected_id", it.instanceId)
            true
        }
        previousConversion = selected
        return selected
    }

    private fun note(name: String, value: Any) {
        Engine.setMeta(StringName("converter_ownership_" + name), value)
    }
}

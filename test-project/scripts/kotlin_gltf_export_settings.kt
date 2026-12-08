package test.project

import godot.api.GLTFDocumentExtension
import godot.scripting.GltfExportProperties
import godot.scripting.Node
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinGltfExportSettings : GLTFDocumentExtension() {
    private var strength = 7L

    fun _get(property: StringName): Any? = if (property.text == "parity_strength") strength else null

    fun _set(property: StringName, value: Any?): Boolean {
        if (property.text != "parity_strength" || value !is Long || value !in 0L..10L) return false
        strength = value
        return true
    }

    private var invalid = false

    fun kotlin_set_invalid(value: Boolean) {
        invalid = value
    }

    fun _export_get_property_list(root: Node): GltfExportProperties {
        if (root.name != "ExportPropertyWitness") return GltfExportProperties(emptyList())
        val strength = GltfExportProperties.Property("parity_strength", 2L, 1L, "0,10,1")
        val properties = if (invalid) listOf(strength, strength.copy(name = "parity_invalid", type = Long.MAX_VALUE))
            else listOf(strength)
        return GltfExportProperties(properties)
    }
}

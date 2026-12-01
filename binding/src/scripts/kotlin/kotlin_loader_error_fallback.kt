package test.project

import godot.api.ResourceFormatLoader
import godot.api.asResource
import godot.scripting.Godot
import godot.scripting.PackedStringArray
import godot.scripting.StringName

class KotlinLoaderErrorFallback : ResourceFormatLoader() {
    fun _get_recognized_extensions(): PackedStringArray = PackedStringArray(listOf("kerror"))

    fun _handles_type(type: StringName): Boolean = true

    fun _load(path: String, originalPath: String, useSubThreads: Boolean, cacheMode: Int): Any? {
        return Godot.instantiateRef("Resource", this).asResource().apply {
            resourceName = "fallback resource"
        }
    }
}

package test.project

import godot.api.GodotError
import godot.api.ResourceFormatLoader
import godot.api.asResource
import godot.scripting.Godot
import godot.scripting.PackedStringArray
import godot.scripting.StringName

class KotlinLoaderErrorDomain : ResourceFormatLoader() {
    fun _get_recognized_extensions(): PackedStringArray = PackedStringArray(listOf("kerror"))

    fun _handles_type(type: StringName): Boolean = true

    fun _load(path: String, originalPath: String, useSubThreads: Boolean, cacheMode: Int): Any? {
        val mode = path.substringAfterLast('/').removeSuffix(".kerror").substringBefore('-')
        return when (mode) {
            "success", "fallback" -> Godot.instantiateRef("Resource", this).asResource().apply {
                resourceName = "authored resource"
            }
            "legal" -> 30L
            "unsigned" -> 4294967296uL
            "wide" -> 4294967296L
            "negative" -> -4294967296L
            "invalid" -> 49
            "numericzero" -> 0
            "text" -> "no resource"
            "float" -> 1.0
            "wrongobject" -> Godot.instantiateRef("RefCounted", this)
            "typed" -> GodotError.ERR_INVALID_DATA
            else -> null
        }
    }

    fun kotlin_plain_reply(): Any? = 4294967296L
}

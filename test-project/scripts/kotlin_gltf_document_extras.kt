package test.project

import godot.api.GLTFDocumentExtension
import godot.api.GLTFState
import godot.api.GodotError
import godot.scripting.GltfDocumentExtras
import godot.scripting.GltfNodeJson
import godot.scripting.GltfNodeJson.Value
import godot.scripting.StringName
import godot.scripting.editDocumentExtras

class KotlinGltfDocumentExtras : GLTFDocumentExtension() {
    fun _export_post(state: GLTFState): GodotError {
        val mode = state.getAdditionalData(StringName("fixture_mode")) as? Long ?: return GodotError.OK
        var retained: GltfDocumentExtras? = null
        var previousLabel = ""
        val status = state.editDocumentExtras {
            retained = this
            previousLabel = (this.previous["keep"] as? Value.Text)?.value.orEmpty()
            setExtra("label", Value.Text("地形🎮"))
            setExtra("replace", Value.Number(2.5))
            setExtra("enabled", Value.Flag(true))
            setExtra("metadata", GltfNodeJson.obj(mapOf(
                "channels" to GltfNodeJson.array(listOf(Value.Text("base"), Value.Nil, Value.Flag(true))),
            )))
            when (mode) {
                1L -> GodotError.ERR_SKIP
                2L -> {
                    setExtra("invalid", Value.Number(Double.NaN))
                    GodotError.OK
                }
                3L -> {
                    repeat(4097) { setExtra("entry$it", Value.Integer(it.toLong())) }
                    GodotError.OK
                }
                else -> GodotError.OK
            }
        }
        retained?.setExtra("late", Value.Flag(true))
        state.setAdditionalData(StringName("fixture_status"), status.value)
        state.setAdditionalData(StringName("fixture_previous"), previousLabel)
        // The driver examines the untouched GLB when the nested edit is refused.
        return GodotError.OK
    }
}

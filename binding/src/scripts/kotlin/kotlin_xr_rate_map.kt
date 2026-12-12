package test.project

import godot.api.XRInterface
import godot.api.XRInterfaceExtension
import godot.scripting.RID
import godot.scripting.StringName

class KotlinXrRateMap : XRInterfaceExtension() {
    private var format = XRInterface.VRSTextureFormat.UNIFIED
    private var texture = RID(0L)
    private var queries = 0L
    private var handoffs = 0L

    fun _get_name(): StringName = StringName("Kotlin XR rate map")
    fun _get_capabilities(): Long = 0
    fun _is_initialized(): Boolean = false

    fun configure_rate_map(formatCode: Long, offered: RID) {
        format = XRInterface.VRSTextureFormat(formatCode)
        texture = offered
        queries = 0
        handoffs = 0
    }

    fun _get_vrs_texture_format(): XRInterface.VRSTextureFormat {
        queries++
        return format
    }

    fun _get_vrs_texture(): RID {
        handoffs++
        return texture
    }

    fun format_calls(): Long = queries
    fun texture_calls(): Long = handoffs
}

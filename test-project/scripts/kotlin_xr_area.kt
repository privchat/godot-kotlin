package test.project

import godot.api.XRInterfaceExtension
import godot.scripting.Color
import godot.scripting.PackedColorArray
import godot.scripting.PackedFloat64Array
import godot.scripting.PackedInt64Array
import godot.scripting.PackedVector3Array
import godot.scripting.PackedVector4Array
import godot.scripting.Vector3

class KotlinXrArea : XRInterfaceExtension() {
    fun kotlin_state(): String = "script=KotlinXrArea"

    fun _get_play_area(): PackedVector3Array =
        PackedVector3Array(listOf(Vector3(-2.0, 0.0, 1.0), Vector3(3.0, 0.0, -1.0)))

    fun _get_projection_for_view(view: Long, aspect: Double, near: Double, far: Double): PackedFloat64Array =
        PackedFloat64Array(listOf(view.toDouble(), 0.0, 0.0, 0.0, 0.0, aspect, 0.0, 0.0,
            0.0, 0.0, near, 0.0, 0.0, 0.0, 0.0, far))

    fun kotlin_echo_vector3(value: PackedVector3Array): PackedVector3Array = value
    fun kotlin_echo_vector4(value: PackedVector4Array): PackedVector4Array = value
    fun kotlin_echo_int64(value: PackedInt64Array): PackedInt64Array = value
    fun kotlin_echo_color(value: PackedColorArray): PackedColorArray =
        PackedColorArray(value.values + Color(0.25, 0.5, 1.0, 0.125))
}

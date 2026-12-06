package test.project

import godot.api.RenderSceneDataExtension
import godot.scripting.Projection
import godot.scripting.RID
import godot.scripting.Transform3D
import godot.scripting.Vector3

class KotlinRenderSceneWidth : RenderSceneDataExtension() {
    private var count = 0L
    private var uniform = RID(0L)

    fun kotlin_reply(value: Long) {
        count = value
    }

    fun kotlin_offer_uniform(rid: RID) {
        uniform = rid
    }

    fun _get_view_count(): Long = count

    fun _get_cam_transform(): Transform3D = Transform3D(
        1.0, 0.25, -0.5,
        0.75, 2.0, 0.0,
        -0.125, 0.5, 3.0,
        7.0, -8.0, 9.0,
    )

    fun _get_cam_projection(): Projection = projection(2.0)

    fun _get_view_eye_offset(view: UInt): Vector3 = when (view) {
        0U -> Vector3(-0.25, 0.5, 1.0)
        UInt.MAX_VALUE -> Vector3(0.25, -0.5, -1.0)
        else -> Vector3(0.0, 0.0, 0.0)
    }

    fun _get_view_projection(view: UInt): Projection = when (view) {
        0U -> projection(3.0)
        UInt.MAX_VALUE -> projection(4.0)
        else -> projection(1.0)
    }

    fun _get_uniform_buffer(): RID = uniform

    private fun projection(scale: Double) = Projection(
        scale, 0.125, 0.0, 0.0,
        -0.25, 2.0, 0.5, 0.0,
        0.0, 0.25, 3.0, -1.0,
        -0.5, 1.0, -2.0, 1.0,
    )
}

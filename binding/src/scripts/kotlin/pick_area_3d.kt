// Matrix 1.15 (P5-139) — the virtuals 3D physics picking calls on a CollisionObject3D: `_mouse_enter` when the
// pointer moves over the shape through a Camera3D, and `_input_event(camera, event, position, normal, shapeIdx)`
// for a press, with the engine's own camera, hit position and normal.
package test.project

import godot.api.Area3D
import godot.api.Camera3D
import godot.api.InputEvent
import godot.api.asInputEventMouseButtonOrNull
import godot.scripting.Vector3

class PickArea3D : Area3D() {
    var enters = 0L
    var picks = 0L
    var lastShape = -1L
    var cameraSeen = false
    var hitZ = 0.0
    var normalZ = 0.0

    var exits = 0L

    fun _mouse_enter() {
        enters++
    }

    /** P5-146 — the pointer moving off the shape. */
    fun _mouse_exit() {
        exits++
    }

    fun _input_event(camera: Camera3D, event: InputEvent, eventPosition: Vector3, normal: Vector3, shapeIdx: Long) {
        val press = event.asInputEventMouseButtonOrNull() ?: return
        if (!press.pressed) return
        picks++
        lastShape = shapeIdx
        cameraSeen = camera.instanceId != 0L && camera.current
        hitZ = eventPosition.z
        normalZ = normal.z
    }

    fun kotlin_state(): String =
        "script=PickArea3D enters=$enters exits=$exits picks=$picks shape=$lastShape camera=$cameraSeen hitZ=${kotlin.math.round(hitZ * 100) / 100} normalZ=${kotlin.math.round(normalZ)}"
}

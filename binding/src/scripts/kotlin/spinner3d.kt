// P3-2a — a Node3D script that turns itself every frame through the wrapper's own `rotateY`.
package test.project

import godot.api.Node3D
import godot.scripting.Export

class Spinner3D : Node3D() {
    @Export var rate: Double = 1.5

    var frames = 0L

    override fun _process(delta: Double) {
        rotateY(rate * delta)
        frames += 1L
    }

    fun kotlin_yaw(): Double = rotation.y

    fun kotlin_state(): String = "script=Spinner3D frames=$frames rate=$rate"
}

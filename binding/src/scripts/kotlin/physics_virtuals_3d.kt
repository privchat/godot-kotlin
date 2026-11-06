// Matrix 1.15 (P5-139) — the 3D physics server's virtual: `_integrate_forces` on a RigidBody3D, receiving the body's
// PhysicsDirectBodyState3D each step. The Kotlin override sets the velocity through the state and the engine then
// moves the body with it, as with the 2D body in physics_virtuals.kt.
package test.project

import godot.api.PhysicsDirectBodyState3D
import godot.api.RigidBody3D

class PhysicsVirtuals3D : RigidBody3D() {
    var integrations = 0L
    var lastSpeed = 0.0

    fun _integrate_forces(state: PhysicsDirectBodyState3D) {
        integrations++
        state.linearVelocity = godot.scripting.Vector3(0.0, 0.0, -4.0)
        lastSpeed = state.linearVelocity.z
    }

    fun kotlin_state(): String = "script=PhysicsVirtuals3D integrations=$integrations speed=$lastSpeed"
}

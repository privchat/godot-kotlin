// Matrix 1.15 (P5-129) — a virtual the physics server calls: `_integrate_forces` on a RigidBody2D, receiving the
// body's PhysicsDirectBodyState2D each step. The Kotlin override sets the velocity through the state, as a GDScript
// override does, and the engine then moves the body with it.
package test.project

import godot.api.PhysicsDirectBodyState2D
import godot.api.RigidBody2D

class PhysicsVirtuals : RigidBody2D() {
    var integrations = 0L
    var lastSpeed = 0.0

    fun _integrate_forces(state: PhysicsDirectBodyState2D) {
        integrations++
        state.linearVelocity = godot.scripting.Vector2(30.0, 0.0)
        lastSpeed = state.linearVelocity.x
    }

    /** P5-129 — parameters named like the generated entry's own locals (`self`, `frame`, `state`) must not collide. */
    fun kotlin_names(self: Long, frame: Long, state: Long): Long = self * 100 + frame * 10 + state

    fun kotlin_state(): String = "script=PhysicsVirtuals integrations=$integrations speed=$lastSpeed"
}

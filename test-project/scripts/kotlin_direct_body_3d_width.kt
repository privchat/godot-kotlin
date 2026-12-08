package test.project

import godot.api.PhysicsDirectBodyState3DExtension

class KotlinDirectBody3DWidth : PhysicsDirectBodyState3DExtension() {
    private var mask = 0L
    private var contact = 0L

    fun kotlin_reply(maskValue: Long, contactValue: Long) {
        mask = maskValue
        contact = contactValue
    }

    fun _get_collision_layer(): Long = mask
    fun _get_collision_mask(): Long = mask
    fun _get_contact_count(): Long = contact
    fun _get_contact_local_shape(index: Long): Long = if (index == 4L) contact else 0L
    fun _get_contact_collider_shape(index: Long): Long = if (index == 7L) contact else 0L
}

package test.project

import godot.api.BoneTwistDisperser3D
import godot.api.SpringBoneSimulator3D
import godot.scripting.Node

class KotlinSkeletonDampingCurves : Node() {
    fun clear_curves(spring: SpringBoneSimulator3D, twist: BoneTwistDisperser3D, index: Long) {
        spring.setRadiusDampingCurve(index, null)
        spring.setStiffnessDampingCurve(index, null)
        spring.setDragDampingCurve(index, null)
        spring.setGravityDampingCurve(index, null)
        twist.setDampingCurve(index, null)
    }

    fun reject_overwide(spring: SpringBoneSimulator3D, twist: BoneTwistDisperser3D): Boolean {
        val index = 1L shl 32
        return listOf(
            runCatching { spring.setRadiusDampingCurve(index, null) },
            runCatching { spring.setStiffnessDampingCurve(index, null) },
            runCatching { spring.setDragDampingCurve(index, null) },
            runCatching { spring.setGravityDampingCurve(index, null) },
            runCatching { twist.setDampingCurve(index, null) },
        ).all { it.exceptionOrNull() is IllegalArgumentException }
    }
}

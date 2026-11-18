package test.project

import godot.api.SkeletonModification2D
import godot.api.SkeletonModificationStack2D
import godot.scripting.Transform2D
import godot.scripting.Vector2

class KotlinSkeletonModification2D : SkeletonModification2D() {
    private var setupCalls = 0L
    private var executeCalls = 0L
    private var stackId = 0L
    private var lastDelta = 0.0

    fun _setup_modification(stack: SkeletonModificationStack2D) {
        setupCalls++
        stackId = stack.instanceId
    }

    fun _execute(delta: Double) {
        executeCalls++
        lastDelta = delta
        val skeleton = SkeletonModificationStack2D.wrap(stackId).getSkeleton() ?: return
        val pose = Transform2D(Vector2(1.0, 0.0), Vector2(0.0, 1.0), Vector2(8.0 * delta, 0.0))
        skeleton.setBoneLocalPoseOverride(0L, pose, 1.0, true)
    }

    fun kotlin_state(): String = "script=KotlinSkeletonModification2D"

    fun kotlin_snapshot(): String = "$setupCalls,$executeCalls,$stackId,$lastDelta"
}

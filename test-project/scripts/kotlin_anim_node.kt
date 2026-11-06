// Matrix 1.15 (P5-159) — an AnimationRootNode written in Kotlin as an AnimationTree's root: the tree calls `_process`
// every advance with the time step, and the node answers the remaining time.
package test.project

import godot.api.AnimationRootNode

class KotlinAnimNode : AnimationRootNode() {
    var processed = 0L
    var lastTime = -1.0

    fun _process(time: Double, seek: Boolean, isExternalSeeking: Boolean, testOnly: Boolean): Double {
        processed++
        lastTime = time
        return 1.0
    }

    fun kotlin_state(): String = "script=KotlinAnimNode processed=${processed > 0}"
}

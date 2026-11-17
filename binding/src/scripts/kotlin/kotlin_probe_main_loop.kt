package test.project

import godot.api.MainLoop

/** Used as the engine's main loop through the headless --script entry point. */
class KotlinProbeMainLoop : MainLoop() {
    private var initialized = false
    private var frames = 0

    fun _initialize() {
        initialized = true
        println("KOTLIN_MAIN_LOOP initialized")
    }

    fun _process(delta: Double): Boolean {
        frames++
        println("KOTLIN_MAIN_LOOP process frame=$frames initialized=$initialized")
        return frames >= 2
    }

    fun _finalize() {
        println("KOTLIN_MAIN_LOOP finalized frames=$frames initialized=$initialized")
    }
}

package test.project

import godot.api.MainLoop
import godot.api.OS

/** Used as the engine's main loop through the headless --script entry point. */
class KotlinProbeMainLoop : MainLoop() {
    fun kotlin_state(): String = "script=KotlinProbeMainLoop"

    private var initialized = false
    private var frames = 0
    private var physicsFrames = 0
    private var validPhysicsDelta = true
    private var physicsExit = false

    fun _initialize() {
        initialized = true
        physicsExit = OS.getEnvironment("GODOT_KOTLIN_MAIN_LOOP_EXIT") == "physics"
        println("KOTLIN_MAIN_LOOP initialized physics_exit=$physicsExit")
    }

    fun _physics_process(delta: Double): Boolean {
        physicsFrames++
        validPhysicsDelta = validPhysicsDelta && initialized && delta.isFinite() && delta > 0.0
        return physicsExit && physicsFrames == 3
    }

    fun _process(delta: Double): Boolean {
        frames++
        println("KOTLIN_MAIN_LOOP process frame=$frames initialized=$initialized")
        return !physicsExit && frames == 2
    }

    fun _finalize() {
        println("KOTLIN_MAIN_LOOP finalized frames=$frames initialized=$initialized " +
            "physics_frames=$physicsFrames valid_physics_delta=$validPhysicsDelta")
    }
}

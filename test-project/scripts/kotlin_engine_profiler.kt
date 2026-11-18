package test.project

import godot.api.EngineProfiler

class KotlinEngineProfiler : EngineProfiler() {
    private var toggles = 0L
    private var dataFrames = 0L
    private var ticks = 0L
    private var validTicks = true
    private var optionsMatch = false
    private var frameMatches = false
    private var emptyDisable = false

    fun _toggle(enable: Boolean, options: Any?) {
        toggles++
        val values = options as? List<*>
        if (enable) {
            optionsMatch = values == listOf("profile Ω", 43L)
        } else {
            emptyDisable = values?.isEmpty() == true
        }
    }

    fun _add_frame(data: Any?) {
        dataFrames++
        frameMatches = (data as? List<*>) == listOf(12L, "frame 初", true)
    }

    fun _tick(frameTime: Double, processTime: Double, physicsTime: Double, physicsFrameTime: Double) {
        ticks++
        validTicks = validTicks && frameTime.isFinite() && frameTime >= 0.0 &&
            processTime.isFinite() && processTime >= 0.0 && physicsTime.isFinite() && physicsTime >= 0.0 &&
            physicsFrameTime.isFinite() && physicsFrameTime > 0.0
    }

    fun kotlin_state(): String = "script=KotlinEngineProfiler"

    fun kotlin_snapshot(): List<Long> = listOf(
        toggles, dataFrames, ticks,
        if (validTicks) 1L else 0L, if (optionsMatch) 1L else 0L,
        if (frameMatches) 1L else 0L, if (emptyDisable) 1L else 0L,
    )
}

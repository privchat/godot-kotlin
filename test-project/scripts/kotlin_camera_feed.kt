package test.project

import godot.api.CameraFeed
import godot.scripting.CameraFeedFormats
import godot.scripting.CameraFeedFormats.Format

class KotlinCameraFeed : CameraFeed() {
    fun kotlin_state(): String = "script=KotlinCameraFeed"

    private var allowActivation = false
    private var isStarted = false
    private var formatMode = 0L
    private var activationCalls = 0L
    private var deactivationCalls = 0L
    private var formatQueries = 0L
    private var selectedPlane = 0L

    fun kotlin_camera_options(allowActivation: Boolean, formatMode: Long) {
        this.allowActivation = allowActivation
        this.formatMode = formatMode
    }

    fun kotlin_camera_state(): String = "$activationCalls:$deactivationCalls:$formatQueries:$selectedPlane"

    fun _activate_feed(): Boolean {
        activationCalls += 1L
        isStarted = allowActivation
        return allowActivation
    }

    fun _deactivate_feed() {
        deactivationCalls += 1L
        isStarted = false
    }

    fun _set_format(index: Long, parameters: Map<String, Long>): Boolean {
        if (isStarted || index != 0L || parameters.keys != setOf("plane")) return false
        val plane = parameters.getValue("plane")
        if (plane !in 1L..2L) return false
        selectedPlane = plane
        return true
    }

    fun _get_formats(): CameraFeedFormats {
        formatQueries += 1L
        val rgb = Format(320, 200, "RGB")
        val yuv = Format(640, 360, "YUV", 1, 30)
        return CameraFeedFormats(when (formatMode) {
            1L -> listOf(rgb, Format(640, 360, "YUV", frameNumerator = 1))
            2L -> List(257) { rgb }
            else -> listOf(rgb, yuv)
        })
    }
}

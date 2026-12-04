package test.project

import godot.api.CameraFeed
import godot.scripting.CameraFeedFormatParameters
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
    private var selectedParameters: CameraFeedFormatParameters? = null
    private var formatCalls = 0L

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

    fun kotlin_format_calls(): Long = formatCalls

    fun kotlin_format_snapshot(): String {
        val parameters = selectedParameters?.entries ?: return ""
        val tuning = parameters["tuning"] as? Map<*, *> ?: return ""
        val samples = tuning["samples"] as? List<*> ?: return ""
        return listOf(parameters["plane"], parameters["output"], tuning["gain"], tuning["enabled"], samples[2])
            .joinToString(":")
    }

    fun _set_format(index: Long, parameters: CameraFeedFormatParameters): Boolean {
        formatCalls += 1
        if (isStarted || index != 0L) return false
        val options = parameters.entries
        val plane = options["plane"] as? Long ?: return false
        if (plane !in 1L..2L) return false
        if (options.keys != setOf("plane")) {
            if (options.keys != setOf("plane", "output", "tuning")) return false
            if (options["output"] !in setOf("separate", "grayscale", "copy")) return false
            val tuning = options["tuning"] as? Map<*, *> ?: return false
            val gain = tuning["gain"] as? Double ?: return false
            if (tuning.keys != setOf("gain", "enabled", "samples") || gain !in 0.0..1.0 ||
                tuning["enabled"] !is Boolean || tuning["samples"] != listOf(1L, null, "ok")
            ) return false
        }
        selectedPlane = plane
        selectedParameters = parameters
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

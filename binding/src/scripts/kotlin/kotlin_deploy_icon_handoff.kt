package test.project

import godot.api.EditorExportPlatformExtension
import godot.api.asGradientTexture2D
import godot.scripting.EditorIconResult
import godot.scripting.prepareDeployIcon
import godot.scripting.Tool

@Tool
class KotlinDeployIconHandoff : EditorExportPlatformExtension() {
    private var phase = 0L
    private var changed = false
    private var unused = 0L
    private var cleaned = false
    private var previous: EditorIconResult? = null
    private var invalidClassRefused = false

    fun configure(next: Long) {
        phase = next
        changed = true
    }

    fun _poll_export(): Boolean {
        val layoutChanged = changed
        changed = false
        return layoutChanged
    }

    fun _get_name(): String = "Parity Icons"
    fun _get_os_name(): String = "ParityIcons"
    fun _get_options_count(): Long = if (phase == 2L) 0L else 2L
    fun _get_option_label(device: Int): String = "Icon Slot " + device
    fun _get_option_tooltip(device: Int): String = "Test device " + device
    fun _get_run_icon(): EditorIconResult? = icon(31 + phase.toInt(), 11)

    fun _get_option_icon(device: Int): EditorIconResult? {
        if (device == 0 && phase == 1L) {
            invalidClassRefused = prepareDeployIcon("Gradient") == null
            return previous
        }
        val selected = icon(41 + device + 10 * phase.toInt(), 12)
        if (device == 0 && phase == 0L) previous = selected
        return selected
    }

    fun unused_id(): Long = unused
    fun _cleanup() { cleaned = true }
    fun cleanup_called(): Boolean = cleaned
    fun outside_refused(): Boolean = prepareDeployIcon("GradientTexture2D") == null
    fun invalid_class_refused(): Boolean = invalidClassRefused

    private fun icon(width: Int, height: Int): EditorIconResult? {
        prepareDeployIcon("GradientTexture2D") {
            unused = it.instanceId
            true
        }
        return prepareDeployIcon("GradientTexture2D") {
            val selected = it.asGradientTexture2D()
            selected.setWidth(width.toLong())
            selected.setHeight(height.toLong())
            true
        }
    }
}

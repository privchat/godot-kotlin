package test.project

import godot.api.EditorExportPlatformExtension
import godot.api.asGradientTexture2D
import godot.scripting.EditorIconResult
import godot.scripting.Tool
import godot.scripting.prepareDeployIcon

@Tool
class KotlinExportLogoHandoff : EditorExportPlatformExtension() {
    private var phase = 0L
    private var previous: EditorIconResult? = null
    private var unusedId = 0L
    private var canceledId = 0L
    private var clean = false
    private var wrongClassRefused = false

    fun configure(next: Long) { phase = next }
    fun unused_id(): Long = unusedId
    fun canceled_id(): Long = canceledId
    fun cleanup_called(): Boolean = clean
    fun outside_refused(): Boolean = prepareDeployIcon("GradientTexture2D") == null
    fun wrong_class_refused(): Boolean = wrongClassRefused

    fun _get_name(): String = "Parity Export Logo"
    fun _get_os_name(): String = "ParityExportLogo"

    fun _get_logo(): EditorIconResult? {
        prepareDeployIcon("GradientTexture2D") {
            unusedId = it.instanceId
            true
        }
        prepareDeployIcon("GradientTexture2D") {
            canceledId = it.instanceId
            true
        }?.cancel()
        if (phase == 2L) {
            wrongClassRefused = prepareDeployIcon("Gradient") == null
            return previous
        }
        val icon = prepareDeployIcon("GradientTexture2D") {
            val texture = it.asGradientTexture2D()
            texture.setWidth(31L + phase)
            texture.setHeight(11L + phase)
            true
        }
        if (phase == 1L) previous = icon
        return icon
    }

    fun _cleanup() {
        previous = null
        clean = true
    }
}

package test.project

import godot.api.EditorNode3DGizmo
import godot.api.EditorNode3DGizmoPlugin
import godot.api.Node3D
import godot.api.ResourceLoader
import godot.api.asScript
import godot.scripting.EditorGizmoFactoryResult
import godot.scripting.Godot
import godot.scripting.Tool
import godot.scripting.prepareScriptedGizmo

@Tool
class KotlinGizmoFactoryPlugin : EditorNode3DGizmoPlugin() {
    private val scriptPath = "res://scripts/kotlin_gizmo_factory_gizmo.kt"
    private var abandoned: EditorGizmoFactoryResult? = null
    private var canceledId = 0L
    private var abandonedId = 0L
    private var calls = 0L
    private var preparedBeforeAttach = true
    private var wrongRefused = false
    private var returnedCanceled = false
    private var replayed = false

    private var pluginName = "Factory witness"
    private var priority = -100L

    fun _get_gizmo_name(): String = pluginName
    fun _get_priority(): Long = priority

    fun set_test_priority(name: String, value: Long) {
        pluginName = name
        priority = value
    }

    fun _create_gizmo(node: Node3D): EditorGizmoFactoryResult? {
        calls++
        return when (node.name) {
            "ValidA", "ValidB", "PriorityTarget" -> prepare(scriptPath) {
                preparedBeforeAttach = preparedBeforeAttach && it.getNode3d() == null
                true
            }
            "Canceled" -> prepare(scriptPath) {
                canceledId = it.instanceId
                true
            }?.also { result ->
                result.cancel()
                returnedCanceled = true
            }
            "Abandoned" -> {
                abandoned = prepare(scriptPath) { abandonedId = it.instanceId; true }
                null
            }
            "Replay" -> abandoned.also { replayed = it != null }
            "Wrong" -> {
                var configured = false
                wrongRefused = prepare("res://scripts/kotlin_gizmo_factory_plugin.kt") {
                    configured = true
                    false
                } == null && !configured
                null
            }
            else -> null
        }
    }

    private fun prepare(path: String, setup: (EditorNode3DGizmo) -> Boolean): EditorGizmoFactoryResult? {
        val owned = ResourceLoader.load(this, path) ?: return null
        return try {
            prepareScriptedGizmo(owned.asScript(), setup)
        } finally {
            owned.release()
        }
    }

    fun setup_before_attach(): Boolean = preparedBeforeAttach
    fun preparation_refused(): Boolean = wrongRefused && returnedCanceled && replayed && canceledId != 0L &&
        abandonedId != 0L && !Godot.isAlive(canceledId) && !Godot.isAlive(abandonedId)
    fun out_of_scope(): Boolean = prepare(scriptPath) { false } == null
    fun factory_calls(): Long = calls
}

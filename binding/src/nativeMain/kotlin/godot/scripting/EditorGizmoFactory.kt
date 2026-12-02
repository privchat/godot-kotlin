package godot.scripting

import godot.api.ClassDB
import godot.api.EditorNode3DGizmo
import godot.api.EditorNode3DGizmoPlugin
import godot.api.Engine
import godot.api.Script
import godot.api.Thread
import godot.api.asEditorNode3DGizmo
import godot.api.setScript
import kotlin.native.concurrent.ThreadLocal

/** A fresh gizmo prepared for one `EditorNode3DGizmoPlugin._create_gizmo` callback. */
class EditorGizmoFactoryResult internal constructor(private var owned: RefCounted?) {
    /** Decline this gizmo early. The callback also releases any prepared gizmo it does not return. */
    fun cancel() {
        if (!Thread.isMainThread()) return
        val current = owned ?: return
        owned = null
        current.release()
    }

    internal fun detachedId(): Long? = owned?.takeIf { it.ownsReference && it.isAlive }
        ?.asEditorNode3DGizmo()?.takeIf { it.getNode3d() == null }?.instanceId
}

internal class EditorGizmoFactoryScope(val owner: GodotScript) {
    private val prepared = mutableSetOf<EditorGizmoFactoryResult>()

    fun track(result: EditorGizmoFactoryResult) { prepared.add(result) }

    fun select(result: EditorGizmoFactoryResult?): Long? = result?.takeIf { it in prepared }?.detachedId()

    fun close() {
        prepared.forEach(EditorGizmoFactoryResult::cancel)
        prepared.clear()
    }
}

@ThreadLocal
private var editorGizmoFactoryScope: EditorGizmoFactoryScope? = null

internal fun withEditorGizmoFactory(owner: GodotScript, invoke: (EditorGizmoFactoryScope) -> Unit) {
    val prior = editorGizmoFactoryScope
    val scope = EditorGizmoFactoryScope(owner)
    editorGizmoFactoryScope = scope
    try {
        invoke(scope)
    } finally {
        editorGizmoFactoryScope = prior
        scope.close()
    }
}

/**
 * Prepare a new gizmo during this plugin's typed `_create_gizmo(node: Node3D)` on the editor main thread.
 * [implementation] must be an instantiable tool script derived from [EditorNode3DGizmo]. In [configure],
 * initialize the detached gizmo and return true to offer it to the callback. Returning false discards it.
 * Return the result from the current callback to hand the gizmo to the editor for attachment and redraw.
 */
fun EditorNode3DGizmoPlugin.prepareScriptedGizmo(
    implementation: Script,
    configure: (EditorNode3DGizmo) -> Boolean = { true },
): EditorGizmoFactoryResult? {
    val scope = editorGizmoFactoryScope ?: return null
    if (scope.owner.instanceId != instanceId || !Thread.isMainThread() || !Engine.isEditorHint() || !isAlive ||
        !implementation.isAlive || !implementation.isTool() || !implementation.canInstantiate() ||
        !ClassDB.isParentClass(implementation.getInstanceBaseType(), StringName("EditorNode3DGizmo"))
    ) return null

    val owned = Godot.instantiateRef("EditorNode3DGizmo", scope.owner)
    var prepared = false
    try {
        val gizmo = owned.asEditorNode3DGizmo()
        gizmo.setScript(implementation)
        if (!configure(gizmo) || gizmo.getNode3d() != null) return null
        val attached = gizmo.getRef("script", scope.owner) ?: return null
        try {
            if (attached.instanceId != implementation.instanceId) return null
        } finally {
            attached.release()
        }
        val result = EditorGizmoFactoryResult(owned)
        scope.track(result)
        prepared = true
        return result
    } finally {
        if (!prepared) owned.release()
    }
}

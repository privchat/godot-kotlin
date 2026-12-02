package godot.scripting

import godot.api.ClassDB
import godot.api.Engine
import godot.api.Thread
import kotlin.native.concurrent.ThreadLocal

internal class PreparedEditorResource(private var owned: RefCounted?) {
    fun cancel() {
        if (!Thread.isMainThread()) return
        val pending = owned ?: return
        owned = null
        pending.release()
    }

    fun liveId(): Long? = owned?.takeIf { it.ownsReference && it.isAlive }?.instanceId
}

internal class EditorResourceScope(
    val owner: GodotScript,
    val requiredClass: String,
) {
    private val prepared = mutableSetOf<PreparedEditorResource>()

    fun track(resource: PreparedEditorResource) { prepared.add(resource) }

    fun select(resource: PreparedEditorResource?): Long? = resource?.takeIf { it in prepared }?.liveId()

    fun close() = prepared.forEach(PreparedEditorResource::cancel)
}

@ThreadLocal
private var editorResourceScope: EditorResourceScope? = null

internal fun withEditorResourceScope(
    owner: GodotScript,
    requiredClass: String,
    invoke: (EditorResourceScope) -> Unit,
) {
    val prior = editorResourceScope
    val scope = EditorResourceScope(owner, requiredClass)
    editorResourceScope = scope
    try {
        invoke(scope)
    } finally {
        editorResourceScope = prior
        scope.close()
    }
}

internal fun GodotObject.prepareEditorResource(
    requiredClass: String,
    className: String,
    configure: (RefCounted) -> Boolean,
): PreparedEditorResource? {
    val scope = editorResourceScope ?: return null
    if (scope.requiredClass != requiredClass || scope.owner.referenceIdentity !== referenceIdentity ||
        !Thread.isMainThread() || !Engine.isEditorHint() || !isAlive
    ) return null

    val type = StringName(className)
    if (!ClassDB.classExists(type) || !ClassDB.isParentClass(type, StringName(requiredClass)) ||
        !ClassDB.canInstantiate(type)
    ) return null

    val owned = Godot.instantiateRef(className, scope.owner)
    var retained = false
    try {
        if (!configure(owned) || !owned.ownsReference || !owned.isAlive) return null
        val resource = PreparedEditorResource(owned)
        scope.track(resource)
        retained = true
        return resource
    } finally {
        if (!retained) owned.release()
    }
}

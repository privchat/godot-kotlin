package godot.scripting

import godot.api.ClassDB
import godot.api.EditorPlugin
import godot.api.Engine
import godot.api.Texture2D
import godot.api.Thread
import godot.api.asTexture2D
import kotlin.native.concurrent.ThreadLocal

/** An icon prepared during one [EditorPlugin] main-screen icon callback. */
class EditorIconResult internal constructor(private var owned: RefCounted?) {
    /** Discard a prepared icon. Unreturned icons also release when the callback ends. */
    fun cancel() {
        if (!Thread.isMainThread()) return
        val pending = owned ?: return
        owned = null
        pending.release()
    }

    internal fun liveId(): Long? = owned?.takeIf { it.ownsReference && it.isAlive }?.instanceId
}

internal class EditorIconScope(val owner: GodotScript) {
    private val prepared = mutableSetOf<EditorIconResult>()

    fun track(icon: EditorIconResult) { prepared.add(icon) }

    fun select(icon: EditorIconResult?): Long? = icon?.takeIf { it in prepared }?.liveId()

    fun close() = prepared.forEach(EditorIconResult::cancel)
}

@ThreadLocal
private var editorIconScope: EditorIconScope? = null

internal fun withEditorIcon(owner: GodotScript, invoke: (EditorIconScope) -> Unit) {
    val prior = editorIconScope
    val scope = EditorIconScope(owner)
    editorIconScope = scope
    try {
        invoke(scope)
    } finally {
        editorIconScope = prior
        scope.close()
    }
}

/**
 * Prepare one fresh instance of a concrete native [Texture2D] class for this plugin's
 * `_get_plugin_icon()` callback. [configure] receives a borrowed view.
 * Returning false discards the icon.
 * Return the result from this callback to give the editor its own reference.
 */
fun EditorPlugin.prepareMainScreenIcon(
    className: String,
    configure: (Texture2D) -> Boolean = { true },
): EditorIconResult? {
    val scope = editorIconScope ?: return null
    if (scope.owner.referenceIdentity !== referenceIdentity || !Thread.isMainThread() || !Engine.isEditorHint() ||
        !isAlive
    ) return null

    val type = StringName(className)
    if (!ClassDB.classExists(type) || !ClassDB.isParentClass(type, StringName("Texture2D")) ||
        !ClassDB.canInstantiate(type)
    ) return null

    val owned = Godot.instantiateRef(className, scope.owner)
    var retained = false
    try {
        if (!configure(owned.asTexture2D()) || !owned.ownsReference || !owned.isAlive) return null
        val icon = EditorIconResult(owned)
        scope.track(icon)
        retained = true
        return icon
    } finally {
        if (!retained) owned.release()
    }
}

package godot.scripting

import godot.api.ClassDB
import godot.api.EditorSyntaxHighlighter
import godot.api.Engine
import godot.api.Script
import godot.api.Thread
import godot.api.asEditorSyntaxHighlighter
import godot.api.setScript

/** One new highlighter to hand to a Script Editor tab from `EditorSyntaxHighlighter._create`. */
class EditorHighlighterFactoryResult internal constructor(
    private val ownerIdentity: Any,
    private var pending: RefCounted?,
) {
    /** Release a prepared result that will not be returned from the virtual. */
    fun cancel() {
        val owned = pending ?: return
        pending = null
        owned.release()
    }

    internal fun takeFor(owner: GodotScript): RefCounted? {
        if (owner.referenceIdentity !== ownerIdentity) return null
        val owned = pending ?: return null
        pending = null
        return owned.takeIf { it.ownsReference && it.isAlive }
    }
}

/**
 * Prepare a fresh highlighter for one tab on the editor's main thread.
 * [implementation] must be an instantiable tool script on EditorSyntaxHighlighter.
 * Configure the new instance before the editor attaches it. Returning false releases it immediately.
 * The `_create` return transfers the reference to Godot, so closing that tab can release the instance.
 */
fun EditorSyntaxHighlighter.createTabHighlighter(
    implementation: Script,
    configure: (EditorSyntaxHighlighter) -> Boolean = { true },
): EditorHighlighterFactoryResult? {
    if (!Thread.isMainThread() || !Engine.isEditorHint() || !isAlive || !implementation.isAlive ||
        !implementation.isTool() || !implementation.canInstantiate() ||
        !ClassDB.isParentClass(implementation.getInstanceBaseType(), StringName("EditorSyntaxHighlighter"))
    ) return null

    val owned = Godot.instantiateRef("EditorSyntaxHighlighter", this)
    var prepared = false
    try {
        val highlighter = owned.asEditorSyntaxHighlighter()
        highlighter.setScript(implementation)
        if (!configure(highlighter) || highlighter.getTextEdit() != null) return null
        val attached = highlighter.getRef("script", this) ?: return null
        try {
            if (attached.instanceId != implementation.instanceId) return null
        } finally {
            attached.release()
        }
        prepared = true
        return EditorHighlighterFactoryResult(referenceIdentity, owned)
    } finally {
        if (!prepared) owned.release()
    }
}

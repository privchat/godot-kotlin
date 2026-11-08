package godot.scripting

import godot.api.EditorResourcePreview
import godot.api.EditorResourcePreviewGenerator
import godot.api.Thread
import godot.api.call
import godot.api.hasMethod

/**
 * Register an editor preview generator with the optional Godot main-thread adapter.
 * Returns false if the adapter is unavailable or the generator is already registered.
 * The engine keeps the generator alive until removal, a script change, or shutdown.
 */
fun EditorResourcePreview.addMainThreadPreviewGenerator(generator: EditorResourcePreviewGenerator): Boolean {
    if (!Thread.isMainThread()) return false
    val method = StringName("add_main_thread_preview_generator")
    return hasMethod(method) && call(method, generator) == true
}

/** Remove this registration and cancel pending calls. A script change also invalidates the registration. */
fun EditorResourcePreview.removeMainThreadPreviewGenerator(generatorId: Long): Boolean {
    if (!Thread.isMainThread()) return false
    val method = StringName("remove_main_thread_preview_generator")
    return hasMethod(method) && call(method, generatorId) == true
}

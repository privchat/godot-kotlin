package godot.scripting

import godot.api.EditorExportPlatformExtension
import godot.api.EditorPlugin
import godot.api.Texture2D
import godot.api.asTexture2D

/** An icon prepared during one native editor icon callback. */
class EditorIconResult internal constructor(internal val resource: PreparedEditorResource) {
    /** Discard a prepared icon. Unreturned icons also release when the callback ends. */
    fun cancel() = resource.cancel()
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
): EditorIconResult? =
    prepareEditorResource("Texture2D", className) { configure(it.asTexture2D()) }?.let(::EditorIconResult)

/**
 * Prepare a concrete [Texture2D] for this platform's `_get_logo()`, `_get_run_icon()`, or `_get_option_icon(device)`.
 * The configuration receives a borrowed view. Return the result to give the native editor its own reference.
 */
fun EditorExportPlatformExtension.prepareDeployIcon(
    className: String,
    configure: (Texture2D) -> Boolean = { true },
): EditorIconResult? =
    prepareEditorResource("Texture2D", className) { configure(it.asTexture2D()) }?.let(::EditorIconResult)

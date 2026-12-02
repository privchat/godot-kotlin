package godot.scripting

import godot.api.EditorResourceConversionPlugin
import godot.api.Resource
import godot.api.asResource

/** A new resource prepared for one [EditorResourceConversionPlugin] conversion callback. */
class EditorResourceConversionResult internal constructor(internal val resource: PreparedEditorResource) {
    /** Discard this result before return. The callback also releases unreturned resources. */
    fun cancel() = resource.cancel()
}

/**
 * Create and configure a concrete native [Resource] during this plugin's typed `_convert` callback.
 * The configuration receives a borrowed view. Returning false discards the resource.
 * Return the current callback's result to give the Inspector picker its own reference.
 */
fun EditorResourceConversionPlugin.prepareConvertedResource(
    className: String,
    configure: (Resource) -> Boolean = { true },
): EditorResourceConversionResult? =
    prepareEditorResource("Resource", className) { configure(it.asResource()) }?.let(::EditorResourceConversionResult)

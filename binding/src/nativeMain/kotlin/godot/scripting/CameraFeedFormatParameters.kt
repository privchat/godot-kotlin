package godot.scripting

/**
 * Detached options received by the custom CameraFeed._set_format callback.
 *
 * Text keys and finite primitive values, null, packed byte and Int32 arrays, and nested
 * lists and text-keyed maps are supported. No value borrows an engine object or callback.
 * Unsupported values or an exceeded snapshot budget cause the entire call to return false.
 */
class CameraFeedFormatParameters internal constructor(val entries: Map<String, Any?>)

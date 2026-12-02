package godot.scripting

/**
 * Detached values received by an editor debugger plugin's typed `_capture` callback.
 *
 * Entries use Kotlin booleans, Longs, finite Doubles, Strings, null, packed byte and Int32 arrays,
 * nested lists, and String-keyed maps. Unsupported kinds and payloads exceeding the decoder's
 * depth, item, text, or packed-byte budget cause the callback to decline the complete message.
 * The snapshot keeps no Godot instances or debugger session references.
 */
class EditorDebuggerPayload internal constructor(val values: List<Any?>)

package godot.scripting

import godot.api.Animation
import godot.api.Thread
import godot.binding.CValue
import godot.binding.EngineCall
import godot.binding.MAX_CONTAINER_NESTING
import godot.binding.NodeAccess
import godot.binding.SArg
import godot.binding.containerValue
import godot.binding.serializedVariantSArg

/**
 * Reads a key while retaining a top-level Resource or Callable for [owner].
 * Packed payloads are independent snapshots. Invalid tracks and key indices return null.
 */
fun Animation.trackGetOwnedKeyValue(owner: GodotScript, track: Long, key: Long): Any? {
    if (!isAlive || track < 0 || track >= getTrackCount() || key < 0 || key >= trackGetKeyCount(track)) return null
    return EngineCall.ownedVariant(owner, instanceId, "Animation", "track_get_key_value", 678354945L, 2,
        SArg.Number(track), SArg.Number(key), preservePacked = true)
}

/**
 * Samples a value track through Godot. Discrete tracks may return a reference-bearing key.
 * A top-level Resource or Callable is retained for [owner]. Invalid tracks and times return null.
 */
fun Animation.valueTrackInterpolateOwned(
    owner: GodotScript, track: Long, time: Double, backward: Boolean = false,
): Any? {
    if (!isAlive || !time.isFinite() || track < 0 || track >= getTrackCount() ||
        trackGetType(track) != Animation.TrackType.VALUE) return null
    return EngineCall.ownedVariant(owner, instanceId, "Animation", "value_track_interpolate", 747269075L, 3,
        SArg.Number(track), SArg.Decimal(time), SArg.Flag(backward), preservePacked = true)
}

/** Inserts a supported Variant snapshot in a VALUE track, preserving packed and typed dictionary values. */
fun Animation.insertValueTrackSnapshot(track: Long, time: Double, value: Any?, transition: Double = 1.0): Long? {
    if (!Thread.isMainThread() || !time.isFinite() || !transition.toFloat().isFinite() || !hasValueTrack(track)) return null
    return EngineCall.long(instanceId, "Animation", "track_insert_key", 808952278L, 4,
        SArg.Number(track), SArg.Decimal(time), serializedVariantSArg(value), SArg.Decimal(transition)).takeIf { it >= 0L }
}

/** Replaces only the key's value in a VALUE track. Invalid coordinates are refused before writing. */
fun Animation.replaceValueTrackSnapshot(track: Long, key: Long, value: Any?): Boolean {
    if (!Thread.isMainThread() || !hasValueTrack(track) || key !in 0 until trackGetKeyCount(track)) return false
    EngineCall.void(instanceId, "Animation", "track_set_key_value", 2060538656L, 3,
        SArg.Number(track), SArg.Number(key), serializedVariantSArg(value))
    return true
}

private fun Animation.hasValueTrack(track: Long): Boolean =
    NodeAccess.isClassOf(instanceId, "Animation") && track in 0 until getTrackCount() &&
        trackGetType(track) == Animation.TrackType.VALUE

/** One method-track key, independent of the Animation that supplied it. */
data class AnimationMethodTrackKey(
    val time: Double,
    val transition: Double,
    val method: StringName,
    val arguments: List<Any?>,
)

/**
 * Copy a method key on the main thread for later replay with [insertMethodTrackKey].
 * RefCounted arguments are retained for [owner], including objects in the argument containers.
 * Invalid indices or a track of another kind return null without dispatching a key getter.
 */
fun Animation.methodTrackGetKeySnapshot(owner: GodotScript, track: Long, key: Long): AnimationMethodTrackKey? {
    if (!Thread.isMainThread() || !hasMethodTrack(track) || key !in 0 until trackGetKeyCount(track)) return null
    val time = trackGetKeyTime(track, key)
    val transition = trackGetKeyTransition(track, key)
    val fields = checkNotNull(trackGetOwnedKeyValue(owner, track, key) as? Map<*, *>) {
        "Animation method track did not return its method key"
    }
    val method = checkNotNull(fields["method"] as? StringName) { "Animation method key did not contain a StringName" }
    val arguments = checkNotNull(fields["args"] as? List<*>) { "Animation method key did not contain an argument array" }
    return AnimationMethodTrackKey(time, transition, method, arguments)
}

private const val MAX_METHOD_KEY_ARGUMENTS = 64
private const val MAX_METHOD_KEY_VALUES = 1024

/**
 * Insert a complete method key with the engine's ordered argument array.
 * Call on the main thread. The staged payload accepts bounded nested text-key dictionaries, arrays,
 * packed values, math, scalars and live Resource arguments. Returns null before any write on refusal.
 */
fun Animation.insertMethodTrackKey(
    track: Long, time: Double, method: StringName, arguments: List<Any?>, transition: Double = 1.0,
): Long? {
    if (!Thread.isMainThread() || !time.isFinite() || !transition.toFloat().isFinite()) return null
    val payload = methodTrackKeyPayload(method, arguments) ?: return null
    if (!hasMethodTrack(track)) return null
    return EngineCall.long(instanceId, "Animation", "track_insert_key", 808952278L, 4,
        SArg.Number(track), SArg.Decimal(time), payload, SArg.Decimal(transition)).takeIf { it >= 0L }
}

/** Replace the method and arguments together, leaving the existing key time and transition intact. */
fun Animation.replaceMethodTrackKey(track: Long, key: Long, method: StringName, arguments: List<Any?>): Boolean {
    if (!Thread.isMainThread()) return false
    val payload = methodTrackKeyPayload(method, arguments) ?: return false
    if (!hasMethodTrack(track) || key !in 0 until trackGetKeyCount(track)) return false
    EngineCall.void(instanceId, "Animation", "track_set_key_value", 2060538656L, 3,
        SArg.Number(track), SArg.Number(key), payload)
    return true
}

private fun Animation.hasMethodTrack(track: Long): Boolean =
    NodeAccess.isClassOf(instanceId, "Animation") && track in 0 until getTrackCount() &&
        trackGetType(track) == Animation.TrackType.METHOD

private fun methodTrackKeyPayload(method: StringName, arguments: List<Any?>): SArg.Entries? {
    if (method.text.isEmpty() || '\u0000' in method.text || arguments.size > MAX_METHOD_KEY_ARGUMENTS) return null
    var budget = MAX_METHOD_KEY_VALUES
    val references = ArrayList<RefCounted>()
    fun encode(value: Any?, depth: Int): CValue? {
        if (depth >= MAX_CONTAINER_NESTING || budget-- <= 0) return null
        when (value) {
            is PackedArray -> budget -= value.size
            is PackedStringArray -> budget -= value.values.size
            is List<*> -> {
                val items = ArrayList<CValue>()
                for (item in value) items.add(encode(item, depth + 1) ?: return null)
                return CValue.Items(items)
            }
            is Map<*, *> -> {
                val entries = LinkedHashMap<String, CValue>()
                for ((key, item) in value) {
                    val name = key as? String ?: return null
                    if ('\u0000' in name || entries.containsKey(name)) return null
                    entries[name] = encode(item, depth + 1) ?: return null
                }
                return CValue.Entries(entries.toList())
            }
            is RefCounted -> references.add(value)
            is GodotScript, is Callable, is GodotSignal, is RID -> return null
        }
        if (budget < 0) return null
        return containerValue(value)
    }
    val encoded = ArrayList<CValue>()
    for (argument in arguments) {
        if (encoded.size == MAX_METHOD_KEY_ARGUMENTS) return null
        encoded.add(encode(argument, 0) ?: return null)
    }
    if (references.any { !NodeAccess.isClassOf(it.instanceId, "Resource") ||
            (it.referenceTicket != 0L && !it.ownsReference) }) return null
    return SArg.Entries(listOf(
        CValue.Text("method") to CValue.Name(method.text),
        CValue.Text("args") to CValue.Items(encoded),
    ))
}

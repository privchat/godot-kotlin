package godot.scripting

import godot.api.Animation
import godot.binding.EngineCall
import godot.binding.SArg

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

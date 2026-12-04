package godot.scripting

import godot.api.AudioStreamPlayback

/**
 * Transfers one owning playback reference when returned from AudioStream._instantiate_playback().
 * The caller receives its own native reference before the script relinquishes its lease. A borrowed
 * or released wrapper, or a wrapper owned by any other script instance, produces no playback.
 */
class AudioPlaybackHandoff(internal val playback: AudioStreamPlayback)

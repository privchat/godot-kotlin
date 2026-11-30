package godot.scripting

import godot.api.VideoStreamPlayback

/** Submits packed Float32 interleaved samples through Godot's existing video audio mixer. */
fun VideoStreamPlayback.mixAudio(numFrames: Int, buffer: PackedFloat32Array, offset: Int = 0): Long =
    mixAudio(numFrames.toLong(), buffer.values.map { it.toDouble() }, offset.toLong())

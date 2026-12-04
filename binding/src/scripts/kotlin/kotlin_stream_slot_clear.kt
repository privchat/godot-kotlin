package test.project

import godot.api.AudioStream
import godot.api.AudioStreamPlaylist
import godot.api.AudioStreamSynchronized
import godot.scripting.Node

class KotlinStreamSlotClear : Node() {
    fun set_slots(playlist: AudioStreamPlaylist, sync: AudioStreamSynchronized, index: Long, stream: AudioStream?) {
        playlist.setListStream(index, stream)
        sync.setSyncStream(index, stream)
    }

    fun reject_overwide(playlist: AudioStreamPlaylist, sync: AudioStreamSynchronized): Boolean {
        val wrapped = 1L shl 32
        val playlistResult = runCatching { playlist.setListStream(wrapped, null) }
        val syncResult = runCatching { sync.setSyncStream(wrapped, null) }
        return playlistResult.exceptionOrNull() is IllegalArgumentException &&
            syncResult.exceptionOrNull() is IllegalArgumentException
    }
}

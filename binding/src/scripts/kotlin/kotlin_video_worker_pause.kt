@file:OptIn(ExperimentalAtomicApi::class)

package test.project

import godot.api.Thread
import godot.api.VideoStreamPlayback
import kotlin.concurrent.atomics.AtomicInt
import kotlin.concurrent.atomics.AtomicLong
import kotlin.concurrent.atomics.ExperimentalAtomicApi

internal class VideoWorkerPauseState {
    val playing = AtomicInt(0)
    val paused = AtomicInt(0)
    val workerPaused = AtomicLong(0L)
    val workerPlaying = AtomicLong(0L)
}

class KotlinVideoWorkerPause : VideoStreamPlayback() {
    private val playback = VideoWorkerPauseState()
    private var updates = 0L

    fun kotlin_worker_paused(): Long = playback.workerPaused.load()

    fun kotlin_worker_playing(): Long = playback.workerPlaying.load()

    fun kotlin_updates(): Long = updates

    fun _play() {
        playback.playing.store(1)
    }

    fun _stop() {
        playback.playing.store(0)
    }

    fun _is_playing(): Boolean = playback.playing.load() == 1

    fun _set_paused(value: Boolean) {
        playback.paused.store(if (value) 1 else 0)
    }

    fun _is_paused(): Boolean {
        val value = playback.paused.load() == 1
        if (!Thread.isMainThread()) {
            if (value) playback.workerPaused.fetchAndAdd(1L) else playback.workerPlaying.fetchAndAdd(1L)
        }
        return value
    }

    fun _get_channels(): Long = 1L

    fun _get_mix_rate(): Long = 24000L

    fun _update(delta: Double) {
        if (delta.isFinite() && delta >= 0.0) updates++
    }
}

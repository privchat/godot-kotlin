@file:OptIn(ExperimentalAtomicApi::class)

package test.project

import godot.api.CompositorEffect
import godot.api.OS
import godot.api.RenderData
import godot.api.RenderingDevice
import godot.api.RenderingServer
import godot.api.asRenderSceneBuffersRDOrNull
import godot.scripting.Color
import kotlin.concurrent.atomics.AtomicLong
import kotlin.concurrent.atomics.ExperimentalAtomicApi

internal class CompositorCallbackState {
    val draws = AtomicLong(0)
    val failed = AtomicLong(0)
    val thread = AtomicLong(0)
}

class KotlinCompositorCallback : CompositorEffect() {
    private val state = CompositorCallbackState()

    fun configure() {
        effectCallbackType = EffectCallbackType.POST_TRANSPARENT
        accessResolvedColor = true
    }

    fun draw_count(): Long = state.draws.load()

    fun failure_count(): Long = state.failed.load()

    fun render_thread(): Long = state.thread.load()

    fun _render_callback(stage: Long, data: RenderData) {
        if (stage != EffectCallbackType.POST_TRANSPARENT.value || !draw_color(data)) {
            state.failed.fetchAndAdd(1)
            return
        }
        state.thread.store(OS.getThreadCallerId())
        state.draws.fetchAndAdd(1)
    }

    private fun draw_color(data: RenderData): Boolean {
        val device = RenderingServer.getRenderingDevice() ?: return false
        val buffers = data.getRenderSceneBuffers(this) ?: return false
        try {
            val rdBuffers = buffers.asRenderSceneBuffersRDOrNull() ?: return false
            val color = rdBuffers.getColorLayer(0L)
            if (!color.isValid) return false
            val framebuffer = device.framebufferCreate(listOf(color))
            if (!framebuffer.isValid) return false
            try {
                val draw = device.drawListBegin(framebuffer, RenderingDevice.DrawFlags.CLEAR_COLOR_0,
                    listOf(Color(1.0, 0.0, 0.0, 1.0)))
                if (draw < 0) return false
                device.drawListEnd()
                return true
            } finally {
                device.freeRid(framebuffer)
            }
        } finally {
            buffers.release()
        }
    }
}

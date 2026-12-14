@file:OptIn(ExperimentalAtomicApi::class)

package test.project

import godot.api.OS
import godot.api.XRInterface
import godot.api.XRInterfaceExtension
import godot.scripting.RID
import godot.scripting.StringName
import kotlin.concurrent.atomics.AtomicLong
import kotlin.concurrent.atomics.AtomicReference
import kotlin.concurrent.atomics.ExperimentalAtomicApi

// Publish each offer as a unit. A late callback must never credit the next offer.
internal class RateMapOffer(val format: XRInterface.VRSTextureFormat, val texture: RID) {
    val queries = AtomicLong(0)
    val handoffs = AtomicLong(0)
    val thread = AtomicLong(0)

    fun record(counter: AtomicLong) {
        val caller = OS.getThreadCallerId()
        if (!thread.compareAndSet(0L, caller) && thread.load() != caller) thread.store(-1L)
        counter.fetchAndAdd(1)
    }
}

internal class RateMapState {
    private val offer = AtomicReference(RateMapOffer(XRInterface.VRSTextureFormat.UNIFIED, RID(0L)))
    fun load(): RateMapOffer = offer.load()
    fun store(next: RateMapOffer) = offer.store(next)
}

class KotlinXrRateMap : XRInterfaceExtension() {
    private val current = RateMapState()

    fun _get_name(): StringName = StringName("Kotlin XR rate map")
    fun _get_capabilities(): Long = 0
    fun _is_initialized(): Boolean = false

    fun configure_rate_map(formatCode: Long, offered: RID) {
        current.store(RateMapOffer(XRInterface.VRSTextureFormat(formatCode), offered))
    }

    fun format_calls(): Long = current.load().queries.load()
    fun texture_calls(): Long = current.load().handoffs.load()
    fun callback_thread(): Long = current.load().thread.load()

    fun _get_vrs_texture_format(): XRInterface.VRSTextureFormat {
        val offer = current.load()
        offer.record(offer.queries)
        return offer.format
    }

    fun _get_vrs_texture(): RID {
        val offer = current.load()
        offer.record(offer.handoffs)
        return offer.texture
    }
}

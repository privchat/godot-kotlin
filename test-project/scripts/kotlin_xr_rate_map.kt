@file:OptIn(ExperimentalAtomicApi::class)

package test.project

import godot.api.OS
import godot.api.XRInterface
import godot.api.XRInterfaceExtension
import godot.scripting.RID
import godot.scripting.StringName
import kotlin.native.concurrent.ObsoleteWorkersApi
import kotlin.native.concurrent.TransferMode
import kotlin.native.concurrent.Worker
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

@OptIn(ObsoleteWorkersApi::class)
internal class RateMapState {
    private val offer = AtomicReference(RateMapOffer(XRInterface.VRSTextureFormat.UNIFIED, RID(0L)))
    // A rejected format may have no handoff. Supersede only this reader's
    // previous query. Never hold a lock across a callback or a Worker join.
    private val samples = AtomicReference<Map<Int, RateMapOffer>>(emptyMap())
    private val cancelled = AtomicLong(0)
    private val checked = AtomicLong(0)
    private val replacement = AtomicReference<RateMapOffer?>(null)
    private val previous = AtomicReference<RateMapOffer?>(null)
    private val published = AtomicLong(0)

    fun arm(next: RateMapOffer) {
        previous.store(null)
        cancelled.store(0)
        checked.store(0)
        published.store(0)
        replacement.store(next)
    }

    fun paired(): Long = if (published.load() == 1L) previous.load()?.handoffs?.load() ?: -1L else -1L

    fun query(): RateMapOffer {
        val snapshot = load()
        val id = Worker.current.id
        while (true) {
            val prior = samples.load()
            if (samples.compareAndSet(prior, prior + (id to snapshot))) break
        }
        val next = replacement.exchange(null)
        if (next != null) {
            previous.store(snapshot)
            publishDuringQuery(next)
        }
        return snapshot
    }

    // Test-only interleaving. The worker touches managed state only, never
    // Godot objects or device resources. Normal draws never start a worker.
    private fun publishDuringQuery(next: RateMapOffer) {
        val reader = Worker.current.id
        val worker = Worker.start()
        try {
            val writer = worker.execute(TransferMode.SAFE, { Pair(this, next) }) { pair ->
                val state = pair.first
                try {
                    state.query()
                    state.store(pair.second)
                    state.query()
                    val matched = state.consume() === pair.second
                    // Simulate one final declined query before reader shutdown.
                    state.query()
                    if (matched) Worker.current.id else -1
                } finally {
                    if (state.cancel() && !state.cancel()) state.cancelled.store(1)
                }
            }.result
            if (writer != -1 && writer != reader && load() === next) {
                published.store(1)
                if (samples.load().keys == setOf(reader)) checked.store(1)
            }
        } finally {
            worker.requestTermination().result
        }
    }

    fun readerChecked(): Long = checked.load()

    fun workerCancelled(): Long = cancelled.load()
    fun outstanding(): Long = samples.load().size.toLong()

    // Called on the querying reader when no texture callback will follow.
    // Forget only its borrowed reference. The GPU owner retires RIDs separately.
    fun cancel(): Boolean = takeSample() != null
    fun consume(): RateMapOffer = takeSample() ?: load()

    private fun takeSample(): RateMapOffer? {
        val id = Worker.current.id
        while (true) {
            val prior = samples.load()
            val saved = prior[id] ?: return null
            if (samples.compareAndSet(prior, prior - id)) return saved
        }
    }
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

    fun publish_on_query(formatCode: Long, offered: RID) {
        current.arm(RateMapOffer(XRInterface.VRSTextureFormat(formatCode), offered))
    }

    fun cancel_rate_map_query(): Boolean = current.cancel()
    fun pending_rate_map_queries(): Long = current.outstanding()
    fun worker_cancelled(): Long = current.workerCancelled()
    fun reader_checked(): Long = current.readerChecked()
    fun paired_handoffs(): Long = current.paired()
    fun format_calls(): Long = current.load().queries.load()
    fun texture_calls(): Long = current.load().handoffs.load()
    fun callback_thread(): Long = current.load().thread.load()

    fun _get_vrs_texture_format(): XRInterface.VRSTextureFormat {
        val offer = current.query()
        offer.record(offer.queries)
        return offer.format
    }

    fun _get_vrs_texture(): RID {
        val offer = current.consume()
        offer.record(offer.handoffs)
        return offer.texture
    }
}

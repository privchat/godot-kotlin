@file:OptIn(ExperimentalForeignApi::class, kotlin.concurrent.atomics.ExperimentalAtomicApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*
import kotlin.concurrent.atomics.AtomicLong
import kotlin.time.TimeMark
import kotlin.time.TimeSource

/** Times engine-to-Kotlin dispatch on each thread and publishes merged samples to Godot. */
internal object ScriptProfiler {
    private const val ENGINE = "6b1d9928daae3867beddb1110a99468b4b09cf34"
    // Keep ENGINE synchronized with tools.lock.json; parity/script_profiler.py checks it before running.
    // The pinned ScriptLanguage::ProfilingInfo is one StringName pointer followed by four uint64_t fields.
    // The dump omits internal_time, so use the engine's actual size as an additional write guard.
    private const val ENTRY_BYTES = 40L
    // Zero means disabled. A nonzero token identifies an entire capture across all dispatch threads.
    private val activeSession = AtomicLong(0L)
    private var generation = 0L
    private val accumulated = linkedMapOf<Declaration, Totals>()
    private var collecting = linkedMapOf<Declaration, Totals>()
    private var frame = linkedMapOf<Declaration, Totals>()

    // Inherited dispatch descriptors are separate objects but publish the same source declaration to Godot.
    data class Declaration(val path: String, val line: Int, val name: String)

    class Sample(val declaration: Declaration, val start: TimeMark, val parent: Sample?, val generation: Long) {
        var childNanos = 0L
    }

    private data class PublishedSample(val declaration: Declaration, val count: Long, val total: Long, val self: Long)

    private class Totals {
        var count = 0L
        var totalNanos = 0L
        var selfNanos = 0L

        fun add(total: Long, self: Long) {
            count++
            totalNanos += total
            selfNanos += self
        }
    }

    fun start() {
        if (!MainThread.isCurrent() || sizeOf<COpaquePointerVar>() != 8L) return
        val version = Gd.getGodotVersion2 ?: return
        val size = Gd.nativeStructSize ?: return
        val compatible = memScoped {
            val record = alloc<GDExtensionGodotVersion2>()
            version(record.ptr)
            record.hash?.toKString() == ENGINE &&
                size(cachedStringName("ScriptLanguageExtensionProfilingInfo").address).toLong() == ENTRY_BYTES
        }
        if (!compatible) return
        withBindingLock {
            reset()
            activeSession.store(++generation)
        }
    }

    fun stop() {
        if (!MainThread.isCurrent()) return
        withBindingLock { reset() }
    }

    private fun reset() {
        activeSession.store(0L)
        accumulated.clear()
        collecting.clear()
        frame.clear()
    }

    fun enter(method: ScriptMethod): Sample? {
        val session = activeSession.load()
        if (session == 0L) return null
        val parent = activeProfileSample
        val declaration = Declaration(method.sourcePath, method.line, method.name)
        return Sample(declaration, TimeSource.Monotonic.markNow(), parent, session).also { activeProfileSample = it }
    }

    fun exit(sample: Sample?) {
        if (sample == null || activeProfileSample !== sample) return
        val total = sample.start.elapsedNow().inWholeNanoseconds
        val self = (total - sample.childNanos).coerceAtLeast(0)
        activeProfileSample = sample.parent
        sample.parent?.takeIf { it.generation == sample.generation }?.let { it.childNanos += total }
        withBindingLock {
            if (sample.generation == activeSession.load()) {
                accumulated.getOrPut(sample.declaration, ::Totals).add(total, self)
                collecting.getOrPut(sample.declaration, ::Totals).add(total, self)
            }
        }
    }

    fun nextFrame() {
        if (activeSession.load() == 0L || !MainThread.isCurrent()) return
        withBindingLock {
            val previous = frame
            frame = collecting
            collecting = previous
            collecting.clear()
        }
    }

    fun write(args: CPointer<GDExtensionConstTypePtrVar>?, all: Boolean): Long {
        if (activeSession.load() == 0L || !MainThread.isCurrent() || args == null) return 0
        // make_virtuals.py gives the extension the address of the encoded native pointer.
        val target = args[0]?.reinterpret<COpaquePointerVar>()?.pointed?.value?.reinterpret<ByteVar>() ?: return 0
        val limit = args[1]?.reinterpret<LongVar>()?.pointed?.value ?: return 0
        val destroy = Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING_NAME) ?: return 0
        val create = Gd.stringNameNewUtf8 ?: return 0
        if (limit <= 0) return 0
        val capacity = limit.coerceAtMost(Int.MAX_VALUE.toLong()).toInt()
        val snapshot = withBindingLock {
            (if (all) accumulated else frame).map { (declaration, totals) ->
                PublishedSample(declaration, totals.count, totals.totalNanos, totals.selfNanos)
            }
        }
        // Godot sorts the returned rows by total time, but it cannot recover a hot row omitted at the ABI limit.
        val samples = if (snapshot.size > capacity) {
            snapshot.sortedWith(compareByDescending<PublishedSample> { it.total }.thenByDescending { it.self })
                .take(capacity)
        } else snapshot
        var count = 0L
        for ((declaration, calls, total, self) in samples) {
            val entry = target + count * ENTRY_BYTES ?: break
            val signature = "${declaration.path}::${declaration.line}::${declaration.name}"
            memScoped {
                // Vector<ProfilingInfo> already owns a live signature, which may be reused across samples.
                destroy(entry)
                create(entry, signature.cstr.getPointer(this))
            }
            val values = entry.reinterpret<LongVar>()
            values[1] = calls
            values[2] = total / 1000
            values[3] = self / 1000
            values[4] = 0
            count++
        }
        return count
    }
}

@kotlin.native.concurrent.ThreadLocal
private var activeProfileSample: ScriptProfiler.Sample? = null

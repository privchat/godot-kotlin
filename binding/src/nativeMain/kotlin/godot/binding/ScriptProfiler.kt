@file:OptIn(ExperimentalForeignApi::class, kotlin.concurrent.atomics.ExperimentalAtomicApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*
import kotlin.concurrent.atomics.AtomicBoolean
import kotlin.time.TimeMark
import kotlin.time.TimeSource

/** Times engine-to-Kotlin dispatch on each thread and publishes merged samples to Godot. */
internal object ScriptProfiler {
    private const val ENGINE = "cafc17a192acf67903910a68aeb3c076c0907a4b"
    // The pinned ScriptLanguage::ProfilingInfo is one StringName pointer followed by four uint64_t fields.
    // The dump omits internal_time, so use the engine's actual size as an additional write guard.
    private const val ENTRY_BYTES = 40L
    private val enabled = AtomicBoolean(false)
    private var generation = 0L
    private val accumulated = linkedMapOf<ScriptMethod, Totals>()
    private var collecting = linkedMapOf<ScriptMethod, Totals>()
    private var frame = linkedMapOf<ScriptMethod, Totals>()

    class Sample(val method: ScriptMethod, val start: TimeMark, val parent: Sample?, val generation: Long) {
        var childNanos = 0L
    }

    private data class PublishedSample(val method: ScriptMethod, val count: Long, val total: Long, val self: Long)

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
            enabled.store(true)
        }
    }

    fun stop() {
        if (!MainThread.isCurrent()) return
        withBindingLock { reset() }
    }

    private fun reset() {
        enabled.store(false)
        generation++
        accumulated.clear()
        collecting.clear()
        frame.clear()
    }

    fun enter(method: ScriptMethod): Sample? {
        if (!enabled.load()) return null
        val session = withBindingLock { generation.takeIf { enabled.load() } } ?: return null
        val parent = activeProfileSample
        return Sample(method, TimeSource.Monotonic.markNow(), parent, session).also { activeProfileSample = it }
    }

    fun exit(sample: Sample?) {
        if (sample == null || activeProfileSample !== sample) return
        val total = sample.start.elapsedNow().inWholeNanoseconds
        val self = (total - sample.childNanos).coerceAtLeast(0)
        activeProfileSample = sample.parent
        sample.parent?.takeIf { it.generation == sample.generation }?.let { it.childNanos += total }
        withBindingLock {
            if (sample.generation == generation && enabled.load()) {
                accumulated.getOrPut(sample.method, ::Totals).add(total, self)
                collecting.getOrPut(sample.method, ::Totals).add(total, self)
            }
        }
    }

    fun nextFrame() {
        if (!enabled.load()) return
        withBindingLock {
            val previous = frame
            frame = collecting
            collecting = previous
            collecting.clear()
        }
    }

    fun write(args: CPointer<GDExtensionConstTypePtrVar>?, all: Boolean): Long {
        if (!enabled.load() || !MainThread.isCurrent() || args == null) return 0
        // make_virtuals.py gives the extension the address of the encoded native pointer.
        val target = args[0]?.reinterpret<COpaquePointerVar>()?.pointed?.value?.reinterpret<ByteVar>() ?: return 0
        val limit = args[1]?.reinterpret<LongVar>()?.pointed?.value ?: return 0
        val destroy = Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING_NAME) ?: return 0
        val create = Gd.stringNameNewUtf8 ?: return 0
        if (limit <= 0) return 0
        val samples = withBindingLock {
            (if (all) accumulated else frame).asSequence().take(limit.coerceAtMost(Int.MAX_VALUE.toLong()).toInt())
                .map { (method, totals) -> PublishedSample(method, totals.count, totals.totalNanos, totals.selfNanos) }.toList()
        }
        var count = 0L
        for ((method, calls, total, self) in samples) {
            val entry = target + count * ENTRY_BYTES ?: break
            val signature = "${method.sourcePath}::${method.line}::${method.name}"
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

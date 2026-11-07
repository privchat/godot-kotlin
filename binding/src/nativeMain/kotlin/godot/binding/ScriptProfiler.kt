@file:OptIn(ExperimentalForeignApi::class, kotlin.concurrent.atomics.ExperimentalAtomicApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*
import kotlin.concurrent.atomics.AtomicBoolean
import kotlin.time.TimeMark
import kotlin.time.TimeSource

/** Main-thread engine-to-Kotlin dispatch, timed only while Godot has enabled its script profiler. */
internal object ScriptProfiler {
    private const val ENGINE = "cafc17a192acf67903910a68aeb3c076c0907a4b"
    // The pinned ScriptLanguage::ProfilingInfo is one StringName pointer followed by four uint64_t fields.
    // The dump omits internal_time, so use the engine's actual size as an additional write guard.
    private const val ENTRY_BYTES = 40L
    private val enabled = AtomicBoolean(false)
    private var current: Sample? = null
    private val accumulated = linkedMapOf<ScriptMethod, Totals>()
    private var collecting = linkedMapOf<ScriptMethod, Totals>()
    private var frame = linkedMapOf<ScriptMethod, Totals>()

    class Sample(val method: ScriptMethod, val start: TimeMark, val parent: Sample?) {
        var childNanos = 0L
    }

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
        stop()
        enabled.store(true)
    }

    fun stop() {
        if (!MainThread.isCurrent()) return
        enabled.store(false)
        current = null
        accumulated.clear()
        collecting.clear()
        frame.clear()
    }

    fun enter(method: ScriptMethod): Sample? {
        if (!enabled.load() || !MainThread.isCurrent()) return null
        return Sample(method, TimeSource.Monotonic.markNow(), current).also { current = it }
    }

    fun exit(sample: Sample?) {
        if (sample == null || current !== sample) return
        val total = sample.start.elapsedNow().inWholeNanoseconds
        val self = (total - sample.childNanos).coerceAtLeast(0)
        current = sample.parent
        sample.parent?.let { it.childNanos += total }
        accumulated.getOrPut(sample.method, ::Totals).add(total, self)
        collecting.getOrPut(sample.method, ::Totals).add(total, self)
    }

    fun nextFrame() {
        if (!enabled.load()) return
        val previous = frame
        frame = collecting
        collecting = previous
        collecting.clear()
    }

    fun write(args: CPointer<GDExtensionConstTypePtrVar>?, all: Boolean): Long {
        if (!enabled.load() || !MainThread.isCurrent() || args == null) return 0
        // make_virtuals.py gives the extension the address of the encoded native pointer.
        val target = args[0]?.reinterpret<COpaquePointerVar>()?.pointed?.value?.reinterpret<ByteVar>() ?: return 0
        val limit = args[1]?.reinterpret<LongVar>()?.pointed?.value ?: return 0
        val destroy = Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING_NAME) ?: return 0
        val create = Gd.stringNameNewUtf8 ?: return 0
        var count = 0L
        for ((method, totals) in if (all) accumulated else frame) {
            if (count >= limit) break
            val entry = target + count * ENTRY_BYTES ?: break
            val signature = "${method.sourcePath}::${method.line}::${method.name}"
            memScoped {
                // Vector<ProfilingInfo> already owns a live signature, which may be reused across samples.
                destroy(entry)
                create(entry, signature.cstr.getPointer(this))
            }
            val values = entry.reinterpret<LongVar>()
            values[1] = totals.count
            values[2] = totals.totalNanos / 1000
            values[3] = totals.selfNanos / 1000
            values[4] = 0
            count++
        }
        return count
    }
}

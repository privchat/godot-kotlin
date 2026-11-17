package godot.binding

import kotlin.experimental.ExperimentalNativeApi
import kotlin.native.identityHashCode
import kotlin.native.ref.WeakReference

/**
 * Matrix 5.5 (P5-115) — `by lazy` fields in the debugger's member list, without running their initializers.
 *
 * The generator rewrites a script field `val x by lazy { … }` in the compiled copy to
 * `val x by godot.binding.DebugLazy.track(this, "x", lazy { … })` (same-line insertions, line numbers unchanged), so
 * the `Lazy` object stays reachable from outside the class. [peek] answers its value once something initialized it
 * and a marker otherwise — reading the field itself from a breakpoint would run the initializer, a side effect a
 * debugger must not cause. The owner and delegate are both weakly held: a lazy initializer or cached value
 * can capture its owner, and the registry must not keep that cycle alive.
 */
@OptIn(ExperimentalNativeApi::class)
object DebugLazy {
    private class Entry(owner: Any, val name: String, delegate: Lazy<*>) {
        val owner = WeakReference(owner)
        val delegate = WeakReference(delegate)
    }

    // Keep identity collisions in the same bucket, and never call a user-defined hashCode or equals.
    private val entries = HashMap<Int, MutableList<Entry>>()
    private var registrationsUntilSweep = 128

    /** The marker [peek] answers for a delegate nothing has initialized yet. */
    const val NOT_INITIALIZED = "<lazy: not initialized>"

    fun <T> track(owner: Any, name: String, delegate: Lazy<T>): Lazy<T> {
        withBindingLock {
            if (--registrationsUntilSweep == 0) sweep()
            val bucket = entries.getOrPut(owner.identityHashCode()) { mutableListOf() }
            bucket.removeAll {
                val registeredOwner = it.owner.value
                registeredOwner == null || it.delegate.value == null || (registeredOwner === owner && it.name == name)
            }
            bucket.add(Entry(owner, name, delegate))
        }
        return delegate
    }

    fun peek(owner: Any, name: String): Any? {
        val delegate = withBindingLock {
            entries[owner.identityHashCode()]?.firstOrNull {
                it.owner.value === owner && it.name == name
            }?.delegate?.value
        } ?: return NOT_INITIALIZED
        return if (delegate.isInitialized()) delegate.value else NOT_INITIALIZED
    }

    internal fun forget(owner: Any) {
        withBindingLock {
            val key = owner.identityHashCode()
            val bucket = entries[key] ?: return@withBindingLock
            bucket.removeAll { it.owner.value === owner || it.owner.value == null || it.delegate.value == null }
            if (bucket.isEmpty()) entries.remove(key)
        }
    }

    // A constructor can throw before it hands its user object back to the binding.
    // Sweep those dead weak entries periodically without scanning live peers on every registration.
    private fun sweep() {
        val buckets = entries.values.iterator()
        while (buckets.hasNext()) {
            val bucket = buckets.next()
            bucket.removeAll { it.owner.value == null || it.delegate.value == null }
            if (bucket.isEmpty()) buckets.remove()
        }
        registrationsUntilSweep = maxOf(128, entries.size)
    }
}

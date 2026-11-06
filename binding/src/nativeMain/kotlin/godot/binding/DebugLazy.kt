package godot.binding

import kotlin.experimental.ExperimentalNativeApi
import kotlin.native.ref.WeakReference

/**
 * Matrix 5.5 (P5-115) — `by lazy` fields in the debugger's member list, without running their initializers.
 *
 * The generator rewrites a script field `val x by lazy { … }` in the compiled copy to
 * `val x by godot.binding.DebugLazy.track(this, "x", lazy { … })` (same-line insertions, line numbers unchanged), so
 * the `Lazy` object stays reachable from outside the class. [peek] answers its value once something initialized it
 * and a marker otherwise — reading the field itself from a breakpoint would run the initializer, a side effect a
 * debugger must not cause. Owners are held weakly, so a freed script object takes its entries with it.
 */
@OptIn(ExperimentalNativeApi::class)
object DebugLazy {
    private class Entry(val owner: WeakReference<Any>, val name: String, val delegate: Lazy<*>)

    private val entries = ArrayList<Entry>()

    /** The marker [peek] answers for a delegate nothing has initialized yet. */
    const val NOT_INITIALIZED = "<lazy: not initialized>"

    fun <T> track(owner: Any, name: String, delegate: Lazy<T>): Lazy<T> {
        withBindingLock {
            entries.removeAll { it.owner.value == null }
            entries.add(Entry(WeakReference(owner), name, delegate))
        }
        return delegate
    }

    fun peek(owner: Any, name: String): Any? {
        val delegate = withBindingLock { entries.firstOrNull { it.owner.value === owner && it.name == name }?.delegate }
            ?: return NOT_INITIALIZED
        return if (delegate.isInitialized()) delegate.value else NOT_INITIALIZED
    }
}

package test.project

import godot.scripting.Callable
import godot.scripting.GodotScript
import kotlin.native.ref.WeakReference
import kotlin.native.runtime.GC

class LazyDebugStore : GodotScript() {
    var initializations = 0L
    val captured by kotlin.lazy(initializer = {
        initializations++
        val result = LazyDebugValue(this)
        LazyDebugWitness.rememberValue(result)
        result
    })
    private val cold by kotlin.lazy(LazyThreadSafetyMode.NONE) { initializations += 100; "unexpected" }

    private val witness: Long = LazyDebugWitness.rememberOwner(this)

    fun debug_capture(hook: Callable): Long {
        hook.callWith()
        return initializations
    }

    fun debug_initialize(): Long {
        return captured.owner.initializations
    }

    fun debug_fail_next() {
        LazyDebugWitness.failNext = true
    }

    fun debug_collect(): Long {
        return LazyDebugWitness.collect()
    }

    fun kotlin_state(): String = "script=LazyDebugStore"
}

class LazyDebugValue(val owner: LazyDebugStore) {
    override fun toString(): String = "captured-lazy-value"
}


@OptIn(kotlin.experimental.ExperimentalNativeApi::class, kotlin.native.runtime.NativeRuntimeApi::class)
class LazyDebugWitness {
    companion object {
        var failNext = false
        private val owners = mutableListOf<WeakReference<Any>>()
        private val values = mutableListOf<WeakReference<Any>>()

        fun rememberOwner(owner: Any): Long {
            owners.add(WeakReference(owner))
            return 0L
        }

        fun rememberValue(value: Any) {
            values.add(WeakReference(value))
        }

        fun failConstruction(owner: Any): Long {
            rememberOwner(owner)
            val fail = failNext
            failNext = false
            if (fail) error("lazy-constructor-deliberate-failure")
            return 0L
        }

        fun collect(): Long {
            GC.collect()
            return owners.count { it.value != null }.toLong() * 100L +
                values.count { it.value != null }.toLong()
        }
    }
}

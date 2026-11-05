@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import kotlinx.cinterop.*
import platform.posix.*

/**
 * The one lock over the extension's shared Kotlin state.
 *
 * Why it has to exist, measured on 4.8-beta2 with `res://scene/threaded_load.tscn`: `ResourceLoader.load_threaded_request`
 * runs `ResourceFormatLoader::_load` on a WorkerThreadPool thread — all ten threaded loads of that driver report
 * `load_off=10 load_main=0`, against the thread the extension itself started on (`thread_recorded=1`, read in
 * [KotlinFormatLoaderType.start]). There is no opt-out: 4.8 declares no per-loader thread-safety gate
 * (`is_thread_safe` appears nowhere in core/io/resource_loader.cpp; the worker only calls
 * `set_current_thread_safe_for_nodes(true)` at :532), so a loader cannot tell the engine to keep it on the main
 * thread. The engine does announce the window: `ScriptServer::thread_enter()`/`thread_finish()` wrap every pool
 * task (core/object/worker_thread_pool.cpp:75) and the language counters record `thread_enter=10 thread_exit=10`
 * for the same ten loads.
 *
 * What that window writes, and therefore what this lock covers:
 *  * [cachedStringName]'s map — `_recognize_path`, `_handles_type` and `_get_resource_type` all read through it;
 *  * [scriptObjectToClass], which `_load` fills and every dispatch resolves through;
 *  * the loader's and the script class's counters and name histograms, which the acceptance drivers assert
 *    absolutely rather than as deltas;
 *  * the counters beside [RefCountBridge]'s lock-free deferred-release stack (the stack itself stays CAS).
 *
 * Two rules keep the lock from becoming a second bug class of its own:
 *  * **No engine call inside a locked region.** An engine call can re-enter the extension — a destructor reached
 *    from a release, a `get_virtual_func` probe on our own class — and a nested acquisition on the same thread is
 *    the hang. Every region below touches Kotlin fields only, so the driver-visible counters never gate on a lock
 *    held across `method_bind_ptrcall`. The exceptions are the two interners, `cachedStringName` and
 *    `internedString`, whose cold branch runs once per distinct name or hint string and is documented there.
 *  * **No locked region acquires the lock again.** The mutex is `pthread_mutex_init(…, NULL)` — the process-wide
 *    default, which is the only shape that compiles unchanged for Darwin, glibc *and* bionic: 4.8's own targets
 *    include androidNativeArm64, where `pthread_mutexattr_t` is not a struct, so `PTHREAD_MUTEX_RECURSIVE` is not
 *    reachable from shared source. Every region is therefore a leaf: it either increments a field or writes one
 *    map, and the functions that compose them (`probeState`, `noteBaseScriptDestroyed`, `methodBind`) take the
 *    lock once around unlocked helpers. Two interners — [cachedStringName] and `internedString` — are the only
 *    regions that also reach the engine, both because 4.8 exports no destructor for a losing `StringName` or
 *    `String`; they are documented at their definitions. A future edit that nests anything else deadlocks the
 *    same thread instead of corrupting a table, which the acceptance harness reports as its 60-second timeout.
 *
 * `PTHREAD_MUTEX_*` apart, the mutex type and the two proc names are the same on all four shipped targets
 * (macosArm64, iosArm64, iosSimulatorArm64, androidNativeArm64).
 */
internal object BindingLock {
    // P4-4 — the mutex itself is per platform family ([PlatformMutex]): a struct on Apple/Linux/Android, a handle
    // (`intptr_t`) under MinGW's winpthreads. The rules above are unchanged.
    private val mutex = PlatformMutex()

    /**
     * Forces initialization on the calling thread. [init] of a Kotlin/Native object is itself thread-safe, but the
     * first touch here would otherwise be whichever worker wins a race during a load, and a lock that is created
     * under a race is a detail no later failure report can distinguish. Called from extension startup.
     */
    fun warmUp() {
        enter()
        exit()
    }

    fun enter() {
        mutex.lock()
    }

    fun exit() {
        mutex.unlock()
    }
}

/** Runs [block] with [BindingLock] held. See the lock's rules before calling it around anything that reaches the engine. */
/** A process-wide, non-recursive mutex; one actual per platform family (P4-4). */
internal expect class PlatformMutex() {
    fun lock()
    fun unlock()
}

internal inline fun <R> withBindingLock(block: () -> R): R {
    BindingLock.enter()
    try {
        return block()
    } finally {
        BindingLock.exit()
    }
}

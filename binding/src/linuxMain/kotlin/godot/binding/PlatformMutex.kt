package godot.binding

import kotlinx.cinterop.*
import platform.posix.*

/** P4-4 — `pthread_mutex_t` is a struct on this platform family. */
internal actual class PlatformMutex actual constructor() {
    private val mutex: CPointer<pthread_mutex_t> = nativeHeap.alloc<pthread_mutex_t>().ptr

    init {
        pthread_mutex_init(mutex, null)
    }

    actual fun lock() {
        pthread_mutex_lock(mutex)
    }

    actual fun unlock() {
        pthread_mutex_unlock(mutex)
    }
}

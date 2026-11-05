package godot.binding

import kotlinx.cinterop.*
import platform.posix.*

/** P4-4 — under MinGW's winpthreads `pthread_mutex_t` is an `intptr_t` handle, so the variable is a `pthread_mutex_tVar`. */
internal actual class PlatformMutex actual constructor() {
    private val mutex: CPointer<pthread_mutex_tVar> = nativeHeap.alloc<pthread_mutex_tVar>().ptr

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

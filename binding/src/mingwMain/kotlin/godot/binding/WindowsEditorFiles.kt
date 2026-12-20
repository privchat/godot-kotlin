@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import kotlinx.cinterop.*
import platform.windows.*

// The existing EditorVCSInterface is registered only on macOS. Windows exports
// must not link its POSIX process, socket and file-descriptor implementation.
internal actual object KotlinGitStatus {
    actual fun register(): Unit = error("KotlinGitStatus requires the macOS editor")
    actual fun unregister() = Unit
}

// Limit compiled-source navigation to local disk paths. Check the final path
// on the same handle that supplies the bytes, including parent junctions.
private inline fun <T> diskFile(path: String, directory: Boolean, use: (HANDLE, String) -> T?): T? {
    val local = path.replace('\\', '/')
    if (!local.matches(Regex("[A-Za-z]:/[^:\\u0000]*")) ||
        local.split('/').any { it == ".." || it == "." }) return null
    val handle = CreateFileW(local.replace('/', '\\'), if (directory) 0u else GENERIC_READ,
        FILE_SHARE_READ.toUInt(), null, OPEN_EXISTING.toUInt(),
        if (directory) FILE_FLAG_BACKUP_SEMANTICS.toUInt() else FILE_FLAG_OPEN_REPARSE_POINT.toUInt(),
        null) ?: return null
    if (handle == INVALID_HANDLE_VALUE) return null
    try {
        if (GetFileType(handle) != FILE_TYPE_DISK.toUInt()) return null
        return memScoped {
            val info = alloc<BY_HANDLE_FILE_INFORMATION>()
            if (GetFileInformationByHandle(handle, info.ptr) == 0 ||
                info.dwFileAttributes and FILE_ATTRIBUTE_REPARSE_POINT.toUInt() != 0u ||
                (info.dwFileAttributes and FILE_ATTRIBUTE_DIRECTORY.toUInt() != 0u) != directory) return null
            val buf = allocArray<UShortVar>(32768)
            val size = GetFinalPathNameByHandleW(handle, buf, 32768u, 0u)
            if (size !in 1u..32767u) return null
            val finalPath = buf.toKString().removePrefix("\\\\?\\").replace('\\', '/').trimEnd('/')
            if (!finalPath.equals(local.trimEnd('/'), ignoreCase = true)) return null
            use(handle, finalPath)
        }
    } finally {
        CloseHandle(handle)
    }
}

internal actual fun canonicalLocalPath(path: String): String? = diskFile(path, true) { _, resolved -> resolved }

internal actual fun readCanonicalLocalText(path: String, maxBytes: Int): String? =
    diskFile(path, false) { handle, _ ->
        memScoped {
            val length = alloc<LARGE_INTEGER>()
            if (GetFileSizeEx(handle, length.ptr) == 0 || length.QuadPart !in 0L..maxBytes.toLong()) return null
            val bytes = ByteArray(length.QuadPart.toInt() + 1)
            val count = alloc<UIntVar>()
            val ok = bytes.usePinned { ReadFile(handle, it.addressOf(0), bytes.size.toUInt(), count.ptr, null) }
            if (ok == 0 || count.value.toLong() != length.QuadPart) return null
            runCatching { bytes.decodeToString(endIndex = count.value.toInt(), throwOnInvalidSequence = true) }.getOrNull()
        }
    }

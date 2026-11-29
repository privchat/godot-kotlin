@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import kotlinx.cinterop.ByteVar
import kotlinx.cinterop.allocArray
import kotlinx.cinterop.memScoped
import kotlinx.cinterop.toKString
import platform.CoreFoundation.CFRelease
import platform.CoreFoundation.CFStringCreateMutableCopy
import platform.CoreFoundation.CFStringCreateWithCString
import platform.CoreFoundation.CFStringFold
import platform.CoreFoundation.CFStringGetCString
import platform.CoreFoundation.CFStringGetLength
import platform.CoreFoundation.CFStringGetMaximumSizeForEncoding
import platform.CoreFoundation.CFStringNormalize
import platform.CoreFoundation.kCFCompareCaseInsensitive
import platform.CoreFoundation.kCFStringEncodingUTF8
import platform.CoreFoundation.kCFStringNormalizationFormD

/** Git trees can store aliases that an Apple checkout cannot represent separately. */
internal actual fun gitCheckoutSpelling(path: String): String? = memScoped {
    val source = CFStringCreateWithCString(null, path, kCFStringEncodingUTF8) ?: return null
    val folded = try {
        CFStringCreateMutableCopy(null, 0, source) ?: return null
    } finally {
        CFRelease(source)
    }
    try {
        CFStringNormalize(folded, kCFStringNormalizationFormD)
        CFStringFold(folded, kCFCompareCaseInsensitive, null)
        CFStringNormalize(folded, kCFStringNormalizationFormD)
        val size = CFStringGetMaximumSizeForEncoding(CFStringGetLength(folded), kCFStringEncodingUTF8)
        if (size !in 0 until Int.MAX_VALUE.toLong()) return null
        val bytes = allocArray<ByteVar>(size + 1)
        if (CFStringGetCString(folded, bytes, size + 1, kCFStringEncodingUTF8)) bytes.toKString() else null
    } finally {
        CFRelease(folded)
    }
}

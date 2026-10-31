package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/** A StringName in engine-addressable storage, kept alive for the extension's lifetime. */
@OptIn(ExperimentalForeignApi::class)
internal class StringNameRef(private val variable: COpaquePointerVar) {
    val address: GDExtensionStringNamePtr get() = variable.ptr
    fun release() = nativeHeap.free(variable)
}

@OptIn(ExperimentalForeignApi::class)
internal fun makeStringName(value: String): StringNameRef {
    val variable = nativeHeap.alloc<COpaquePointerVar>()
    val construct = requireNotNull(Gd.stringNameNewLatin1) { "string_name_new_with_latin1_chars unavailable" }
    memScoped {
        construct.invoke(variable.ptr, value.cstr.getPointer(memScope), 1u)
    }
    return StringNameRef(variable)
}

/**
 * Writes a Godot `String` into an uninitialized Variant slot, then destroys the temporary String.
 * `variant_get_ptr_destructor(VARIANT_TYPE_STRING)` is the only String destructor in 4.8 —
 * there is no `string_del` proc.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun variantWriteString(dest: GDExtensionUninitializedVariantPtr?, value: String): Boolean {
    if (dest == null) return false
    val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING) ?: return false
    val destructor = Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING)
    val bytes = value.encodeToByteArray()
    memScoped {
        val string = alloc<COpaquePointerVar>()
        if (!stringConstructUtf8(string.ptr, bytes)) return false
        toVariant.invoke(dest, string.ptr)
        destructor?.invoke(string.ptr)
    }
    return true
}

/** Constructs a Godot `String` in place — ptrcall return slots are uninitialized `String` storage. */
@OptIn(ExperimentalForeignApi::class)
internal fun stringConstructInPlace(dest: GDExtensionUninitializedStringPtr?, value: String): Boolean =
    stringConstructUtf8(dest, value.encodeToByteArray())

@OptIn(ExperimentalForeignApi::class)
internal fun stringConstructUtf8(dest: GDExtensionUninitializedStringPtr?, bytes: ByteArray): Boolean {
    val construct = Gd.stringNewUtf8AndLen2 ?: return false
    if (dest == null) return false
    memScoped {
        val buffer = allocArray<ByteVar>(bytes.size + 1)
        for (i in bytes.indices) buffer[i] = bytes[i]
        buffer[bytes.size] = 0
        construct.invoke(dest, buffer, bytes.size.toLong())
    }
    return true
}

@OptIn(ExperimentalForeignApi::class)
internal fun report(message: String) {
    println("[godot-kotlin] $message")
}

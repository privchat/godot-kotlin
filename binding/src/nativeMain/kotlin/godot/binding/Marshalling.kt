package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * A StringName in engine-addressable storage. `p_is_static` is false, so the engine owns a copy and
 * the name must be destroyed — 4.8 exports no `string_name_destroy` proc, so the destructor comes
 * from `variant_get_ptr_destructor(VARIANT_TYPE_STRING_NAME)`.
 */
@OptIn(ExperimentalForeignApi::class)
internal class StringNameRef(private val variable: COpaquePointerVar) {
    val address: GDExtensionStringNamePtr get() = variable.ptr
    fun release() {
        Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING_NAME)?.invoke(variable.ptr)
        nativeHeap.free(variable)
    }
}

/**
 * The Latin-1 buffer is a `memScoped` temporary, therefore `p_is_static` must stay false: the header
 * (gdextension_interface.h:1978-1983) requires a static name's buffer to remain valid for the whole
 * application and forbids running its destructor.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun makeStringName(value: String): StringNameRef {
    val variable = nativeHeap.alloc<COpaquePointerVar>()
    val construct = requireNotNull(Gd.stringNameNewLatin1) { "string_name_new_with_latin1_chars unavailable" }
    memScoped {
        construct.invoke(variable.ptr, value.cstr.getPointer(memScope), 0u)
    }
    return StringNameRef(variable)
}

/**
 * `GDExtensionPropertyInfo.hint_string` is a Godot `String`, not a StringName
 * (gdextension_interface.h:214), and ClassDB copies it during registration — so this slot needs
 * engine-owned `String` storage that outlives every registration call. Built once per process.
 */
@OptIn(ExperimentalForeignApi::class)
private var emptyStringVar: COpaquePointerVar? = null

@OptIn(ExperimentalForeignApi::class)
internal fun emptyString(): GDExtensionStringPtr {
    val variable = emptyStringVar ?: nativeHeap.alloc<COpaquePointerVar>().also {
        stringConstructUtf8(it.ptr, ByteArray(0))
        emptyStringVar = it
    }
    return variable.ptr
}

/**
 * StringNames needed on hot paths (every instance creation, every property access) are built once
 * and live for the extension lifetime. Not thread-safe by design: all callers run on the main
 * thread during registration or engine callbacks.
 */
@OptIn(ExperimentalForeignApi::class)
private val stringNameCache = HashMap<String, StringNameRef>()

@OptIn(ExperimentalForeignApi::class)
internal fun cachedStringName(value: String): StringNameRef =
    stringNameCache.getOrPut(value) { makeStringName(value) }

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

// --- Variant storage ------------------------------------------------------------------

/**
 * Godot 4.8 `Variant` is 24 bytes on every 64-bit build config
 * (extension_api.json `builtin_class_sizes`, float_32/float_64/double_32/double_64).
 * Slots are carved from LongVar arrays so the storage is 8-byte aligned; a byte array in
 * `memScoped` would only be 1-byte aligned.
 */
internal const val VARIANT_LONGS = 4

@OptIn(ExperimentalForeignApi::class)
internal class VariantSlot private constructor(private val storage: CPointer<LongVar>) {
    val pointer: COpaquePointer get() = storage.reinterpret()

    fun destroy() {
        Gd.variantDestroy?.invoke(pointer)
    }

    companion object {
        fun uninitialized(mem: MemScope): VariantSlot = VariantSlot(mem.allocArray(VARIANT_LONGS))
    }
}

/** Copies an engine Variant (any type) into our own storage; caller owns the copy. */
@OptIn(ExperimentalForeignApi::class)
internal fun variantCopyInto(dest: VariantSlot, src: GDExtensionConstVariantPtr?): Boolean {
    val copy = Gd.variantNewCopy ?: return false
    if (src == null) return false
    copy.invoke(dest.pointer, src)
    return true
}

@OptIn(ExperimentalForeignApi::class)
internal fun variantTypeOf(value: GDExtensionConstVariantPtr?): GDExtensionVariantType? =
    Gd.variantGetType?.invoke(value)

/**
 * Compares two engine StringNames.
 *
 * There is no `string_name_operator_equal` and no `string_name_to_string` proc in 4.8, so the
 * comparison goes through `Variant(StringName)` construction plus `variant_evaluate(OP_EQUAL)`.
 * `variant_get_ptr_destructor` is *not* usable here: in engine source it is
 * `MAKE_PTRDESTRUCT` (`core/variant/variant_destruct.h:39-48`), i.e. it destroys the raw payload,
 * while these slots hold real Variants and must be released with `variant_destroy`.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun stringNameEquals(a: GDExtensionConstStringNamePtr?, b: GDExtensionConstStringNamePtr?): Boolean {
    if (a == null || b == null) return false
    val fromStringName = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING_NAME)
        ?: return false
    val evaluate = Gd.variantEvaluate ?: return false
    val booleanize = Gd.variantBooleanize ?: return false
    memScoped {
        val left = VariantSlot.uninitialized(this)
        val right = VariantSlot.uninitialized(this)
        val result = VariantSlot.uninitialized(this)
        fromStringName.invoke(left.pointer, a)
        fromStringName.invoke(right.pointer, b)
        val valid = alloc<UByteVar>()
        evaluate.invoke(
            GDEXTENSION_VARIANT_OP_EQUAL,
            left.pointer,
            right.pointer,
            result.pointer,
            valid.ptr,
        )
        val equal = valid.value != 0.toUByte() && booleanize.invoke(result.pointer) != 0.toUByte()
        result.destroy()
        right.destroy()
        left.destroy()
        return equal
    }
}

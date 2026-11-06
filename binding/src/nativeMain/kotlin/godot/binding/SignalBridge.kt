@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.GodotSignal
import kotlinx.cinterop.*

/**
 * Matrix 1.13 — Godot's `Signal` *value* (an object and a signal name) across the boundary.
 *
 * A `Signal` Variant holds no lifetime of its own — it names an `ObjectID` and a `StringName` — so it crosses as two
 * plain values and needs none of the borrow/retain rules a `Callable` does. Reading asks the Variant itself through
 * its builtin methods (`get_object_id`, `get_name`), so no struct layout is assumed; writing builds the struct with
 * the engine's own pointer constructor `Signal(Object, StringName)` (core/variant/variant_construct.cpp:197, whose
 * `ptr_construct` reads the object argument as `Object **`) and hands it to the Variant from-type constructor.
 */
internal object SignalBridge {
    private const val SIGNAL_BYTES = 16
    private const val OBJECT_AND_NAME_CONSTRUCTOR = 2

    /** The signal a SIGNAL Variant names, or null for any other Variant type. A null Signal answers id 0. */
    fun read(value: GDExtensionConstVariantPtr?): GodotSignal? {
        if (value == null || variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_SIGNAL) return null
        val id = builtinAnswer(value, "get_object_id")?.toLongOrNull() ?: return null
        val name = builtinAnswer(value, "get_name") ?: return null
        return GodotSignal(id, name)
    }

    /** Writes [signal] into an uninitialised return slot as a SIGNAL Variant. False if the engine refused a step. */
    fun write(dest: GDExtensionUninitializedVariantPtr?, signal: GodotSignal): Boolean = memScoped {
        val construct = Gd.variantGetPtrConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_SIGNAL, OBJECT_AND_NAME_CONSTRUCTOR)
            ?: return false
        val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_SIGNAL) ?: return false
        val destroy = Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_SIGNAL) ?: return false
        val objectPointer = alloc<COpaquePointerVar>()
        objectPointer.value = if (signal.objectId == 0L) null else NodeAccess.pointerOrNull(signal.objectId)
        if (signal.objectId != 0L && objectPointer.value == null) return false
        val name = cachedStringName(signal.name)
        val args = allocArray<COpaquePointerVar>(2)
        args[0] = objectPointer.ptr
        args[1] = name.address
        val storage = allocArray<ByteVar>(SIGNAL_BYTES)
        construct.invoke(storage, args.reinterpret())
        toVariant.invoke(dest, storage)
        destroy.invoke(storage)
        true
    }

    /** A zero-argument builtin method of the Variant, its answer stringified (an INT id, a StringName). */
    private fun builtinAnswer(value: GDExtensionConstVariantPtr, method: String): String? = memScoped {
        val call = Gd.variantCall ?: return null
        val result = VariantSlot.uninitialized(this)
        val error = alloc<GDExtensionCallError>()
        error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
        call.invoke(value.reinterpret(), cachedStringName(method).address, null, 0L, result.pointer, error.ptr)
        val text = if (error.error == GDEXTENSION_CALL_OK) variantText(result.pointer) else null
        result.destroy()
        text
    }
}

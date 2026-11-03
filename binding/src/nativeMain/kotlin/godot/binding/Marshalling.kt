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
 * StringNames needed on hot paths (every instance creation, every property access) are built once and live for
 * the extension lifetime. The map is locked, not because the names are wanted off-thread — they are not — but
 * because the *loader* virtuals read through here and 4.8 runs `_load`/`_recognize_path` on a WorkerThreadPool
 * thread (measured: `load_off=10 load_main=0` in scene/threaded_load.gd). An unlocked `getOrPut` racing a
 * `put` is a HashMap resize race, which is a corrupt map rather than a wrong count.
 *
 * This is also the one locked region that reaches the engine: `makeStringName` interns through
 * `string_name_new_with_latin1_chars`. It stays inside because a double-checked version would construct the name
 * twice on a first-use race and 4.8 has no `string_name_destroy` proc to give the loser back, and the cold branch
 * runs once per distinct name ever. The engine's side is its own StringName mutex, and no engine path calls an
 * extension while holding it, so there is no order to invert here.
 */
@OptIn(ExperimentalForeignApi::class)
private val stringNameCache = HashMap<String, StringNameRef>()

@OptIn(ExperimentalForeignApi::class)
internal fun cachedStringName(value: String): StringNameRef =
    withBindingLock { stringNameCache.getOrPut(value) { makeStringName(value) } }

/**
 * Writes a Godot `String` into a Variant return slot, then destroys the temporary String.
 * `variant_get_ptr_destructor(VARIANT_TYPE_STRING)` is the only String destructor in 4.8 —
 * there is no `string_del` proc.
 *
 * Slot flavours are distinguished by typedef name (gdextension_interface.h:121-138) and this helper is used on
 * both: our own scratch `VariantSlot` really is unconstructed, while an engine-callback slot is a *live* Variant
 * that arrives NIL. Constructing over NIL is fine; constructing over a slot that already holds a value would
 * leak it, and 4.8-beta2 has no `variant_assign` to do it properly.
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

/**
 * A real `StringName` Variant built from arbitrary text, written into [dest].
 *
 * The text goes through a `String` Variant and `variant_construct(STRING_NAME, …, 1 arg)`, which is the
 * `VariantConstructor<StringName, String>` registered at
 * [core/variant/variant_construct.cpp:178](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_construct.cpp#L178)
 * — *not* `cachedStringName`, which interns through `string_name_new_with_latin1_chars` and would mangle a
 * Chinese animation-track name. The engine interns the name itself from the String, and the constructed Variant
 * owns the reference on it, so [dest] needs no release from us.
 *
 * `gdextension_variant_construct` placement-constructs a default (NIL) Variant over [dest] before matching
 * ([core/extension/gdextension_interface.cpp:837-841](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L837)),
 * which is why the destination must be a slot known to be empty — an engine return slot arrives live **and NIL**,
 * and a NIL Variant holds no resources, exactly the condition [variantWriteString] documents. A failed match still
 * leaves the slot a well-formed NIL, so a caller that writes NIL afterwards is redundant rather than unsafe.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun variantWriteStringName(dest: GDExtensionUninitializedVariantPtr?, value: String): Boolean {
    if (dest == null) return false
    val construct = Gd.variantConstruct ?: return false
    memScoped {
        val source = VariantSlot.uninitialized(this)
        if (!variantWriteString(source.pointer, value)) return false
        val arguments = allocArray<GDExtensionConstVariantPtrVar>(1).also { it[0] = source.pointer }
        val error = alloc<GDExtensionCallError>()
        // Written first: the proc only fills the struct on the paths it knows about, and a stack leftover read
        // back as OK would report a refused name as a successful one.
        error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
        construct.invoke(GDEXTENSION_VARIANT_TYPE_STRING_NAME, dest, arguments, 1, error.ptr)
        source.destroy()
        return error.error == GDEXTENSION_CALL_OK
    }
}

/**
 * A `Callable` or `Signal` Variant naming one member of [owner], written into the empty slot [dest].
 *
 * Both are the engine's two-argument `(object, name)` constructors —
 * [core/variant/variant_construct.h:282](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_construct.h#L282)
 * and
 * [core/variant/variant_construct.h:339](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_construct.h#L339),
 * registered side by side at
 * [core/variant/variant_construct.cpp:193,197](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_construct.cpp#L193).
 * They read argument 0 as OBJECT (or NIL) and argument 1 as STRING_NAME **or STRING**, so the member name
 * travels as text through [variantWriteString] and never touches the Latin-1 interning path that
 * [variantWriteStringName] exists to avoid.
 *
 * The handle holds an `ObjectID`, not a reference: the OBJECT argument Variant takes its own `init_ref()` for the
 * duration of this call and drops it with [destroy], so nothing here keeps the owner alive past the slot.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun variantWriteObjectMember(
    dest: GDExtensionVariantPtr?,
    owner: GDExtensionObjectPtr?,
    name: String,
    memberType: GDExtensionVariantType,
): Boolean {
    if (dest == null || owner == null) return false
    val construct = Gd.variantConstruct ?: return false
    val toObject = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_OBJECT) ?: return false
    memScoped {
        val objectSlot = VariantSlot.uninitialized(this)
        val ownerHolder = alloc<COpaquePointerVar>().also { it.value = owner }
        toObject.invoke(objectSlot.pointer, ownerHolder.ptr)
        val nameSlot = VariantSlot.uninitialized(this)
        if (!variantWriteString(nameSlot.pointer, name)) {
            objectSlot.destroy()
            return false
        }
        val arguments = allocArray<GDExtensionConstVariantPtrVar>(2).also {
            it[0] = objectSlot.pointer
            it[1] = nameSlot.pointer
        }
        val error = alloc<GDExtensionCallError>()
        // Written first, same reason as in [variantWriteStringName]: a refused construction must not read back OK.
        error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
        construct.invoke(memberType, dest, arguments, 2, error.ptr)
        nameSlot.destroy()
        objectSlot.destroy()
        return error.error == GDEXTENSION_CALL_OK
    }
}

/**
 * Constructs a Godot `String` in place in a method-bind ptrcall return slot. The engine's own
 * `MethodBindExtension::call` runs `VariantInternal::initialize(r_ret, return_value_info.type)` first and only
 * then hands over the opaque pointer (core/extension/gdextension.cpp:130-138), so the destination is expected to
 * be an *empty* String rather than raw bytes — constructing over empty leaks nothing. Whether every entry point
 * that reaches this helper really pre-initialises its slot is recorded as an open audit item in
 * `docs/M2_SCRIPT_LANGUAGE_ABI.md` §6; the M1/1B measurements (20k + 50k calls, correct value, no leak warning)
 * cover the path GDScript uses.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun stringConstructInPlace(dest: GDExtensionUninitializedStringPtr?, value: String): Boolean =
    stringConstructUtf8(dest, value.encodeToByteArray())

/**
 * Re-constructs a Variant return slot as NIL.
 *
 * Only for slots the engine hands us *before* we know whether the call succeeds — i.e. `call_func`'s `r_return`
 * on an error branch, which is a **live** Variant the engine default-constructed as NIL (its typedef is the
 * initialised flavour, `GDExtensionVariantPtr`). Writing NIL there is explicitness, not a UB fix. The real
 * constraint is the one in the other direction: `variant_new_nil` placement-constructs, so it must only run over
 * a slot known to be empty — over a Variant that already holds a value it leaks that value, and 4.8-beta2
 * exports no `variant_assign` to do the overwrite properly.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun variantWriteNil(slot: GDExtensionVariantPtr?): Boolean {
    if (slot == null) return false
    val construct = Gd.variantNewNil ?: return false
    construct.invoke(slot)
    return true
}

/**
 * Reads an engine `String` out of an argument slot — the first direction spike 4 needs, because
 * `ResourceFormatLoader._recognize_path/_get_resource_type/_load` all take a path.
 *
 * `PtrToArg<String>::EncodeT` is the `String` itself, so `p_args[i]` points at a live engine string and
 * `string_to_utf8_chars` is the only reader 4.8 exports. A NULL buffer is the documented way to ask for
 * the length first (:1809-1825); the value is a byte count without terminator, so the buffer is sized
 * from it and decoded as UTF-8.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun stringFromSlot(slot: GDExtensionConstTypePtr?): String? {
    val convert = Gd.stringToUtf8Chars ?: return null
    if (slot == null) return null
    val needed = convert.invoke(slot, null, 0)
    if (needed < 0L) return null
    if (needed == 0L) return ""
    memScoped {
        val buffer = allocArray<ByteVar>(needed.toInt())
        val written = convert.invoke(slot, buffer, needed)
        if (written < 0L || written > needed) return null
        val bytes = ByteArray(written.toInt()) { index -> buffer[index] }
        return bytes.decodeToString()
    }
}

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
 * Four `Long`s — 32 bytes — is the storage every scratch Variant slot gets.
 *
 * The engine's own comment is the size rule: "`Variant takes 24 bytes when real_t is float, and 40 bytes if
 * double" ([core/variant/variant.h:163-167](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L163)).
 * An earlier revision of this comment claimed 24 bytes on *every* 64-bit config on the strength of
 * `extension_api.json`'s `builtin_class_sizes`, which is wrong: that array lists per-config sizes and reports 40
 * for the double ones. 4 longs is therefore only safe on a single-precision engine, and that is now measured, not
 * assumed — `reportAbiWitness()` in `Entry.kt` asks the engine for the size of `CaretInfo` (two `Rect2`s, so 40 or
 * 72) at scene init and refuses to register the language on a double build. Measured here: `CaretInfo=40`.
 *
 * Slots are carved from LongVar arrays so the storage is 8-byte aligned; a byte array in `memScoped` would only be
 * 1-byte aligned.
 */
internal const val VARIANT_LONGS = 4

/**
 * The engine's own `sizeof(Variant) / 8`, recorded by the ABI witness at scene init
 * ([godot.binding.reportAbiWitness]), and `0` until it has been.
 *
 * Scratch slots this binding carves are `VARIANT_LONGS` wide, which is *its* choice; a block the **engine** walks
 * with its own pointer arithmetic has to use the engine's stride. That is the whole reason this is a measured
 * number instead of a constant: `MethodInfo(const GDExtensionMethodInfo &)` (core/object/method_info.h:77-89)
 * re-reads `default_arguments` as `(const Variant *)p_info.default_arguments` and indexes it — an inline array of
 * Variants, spaced 24 bytes apart on a single-precision build and 40 on a double one. Note that the two
 * GDExtension consumers disagree about the very same field: the ClassDB one (`gdextension.cpp:228-231`) treats
 * each element as a `Variant *`, while this one treats the field as the array itself. Only the script-instance
 * method list is relevant here, and it is the inline one.
 */
internal var engineVariantLongs = 0L

@OptIn(ExperimentalForeignApi::class)
internal class VariantSlot private constructor(
    private val storage: CPointer<LongVar>,
    private val ownsStorage: Boolean,
) {
    val pointer: COpaquePointer get() = storage.reinterpret()
    private var storageFreed = false

    /** Releases the Variant and, for a [permanent] slot, the heap block that holds it. */
    fun destroy() {
        Gd.variantDestroy?.invoke(pointer)
        // Guarded separately from the Variant release because the scratch callers already destroy a slot twice
        // on one branch (`returnContainer`), and a double `nativeHeap.free` is worse than a double destroy.
        if (ownsStorage && !storageFreed) {
            storageFreed = true
            nativeHeap.free(storage)
        }
    }

    companion object {
        fun uninitialized(mem: MemScope): VariantSlot = VariantSlot(mem.allocArray(VARIANT_LONGS), false)

        /**
         * A slot that outlives the `memScoped` block it was built in, for a Variant the binding keeps between
         * engine calls — a script's retained `Callable`. Its [destroy] releases the Variant *and* the block, so a
         * retained value cannot leak its storage.
         */
        fun permanent(): VariantSlot = VariantSlot(nativeHeap.allocArray(VARIANT_LONGS), true)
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
 * There is no `string_name_operator_equal` proc in 4.8 (`variant_stringify` only gives text, not
 * comparison), so the comparison goes through `Variant(StringName)` construction plus
 * `variant_evaluate(OP_EQUAL)`. `variant_get_ptr_destructor` is *not* usable here: in engine source it is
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

/**
 * The text of an engine `StringName`.
 *
 * 4.8 exports no `string_name_to_string`; the only text exit is `variant_stringify`
 * (`gdextension_interface.h:1309`, "converts a Variant to a string"), which **places** a `String` into
 * the slot it is handed. So the destination is our own zeroed 8-byte storage (`String` is one pointer,
 * and `MemScope.alloc` zeroes), read back with `string_to_utf8_chars`, and released with
 * `variant_get_ptr_destructor(STRING)` — the same temporary-String discipline `variantWriteString` uses.
 * The destination here is our own scratch, so it is unconstructed; constructing over a *live* String would
 * leak its buffer — which is exactly why the ptrcall sites above must know which flavour they were handed.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun stringNameText(name: GDExtensionConstStringNamePtr?): String? {
    if (name == null) return null
    val fromStringName = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING_NAME) ?: return null
    memScoped {
        val variant = VariantSlot.uninitialized(this)
        fromStringName.invoke(variant.pointer, name)
        val text = variantText(variant.pointer)
        variant.destroy()
        return text
    }
}

/**
 * Renders any Variant into text. Same slot discipline as [stringNameText]'s second half: `variant_stringify`
 * **places** a `String` into the slot it is handed, so the destination is our own zeroed storage and the only
 * release path is `variant_get_ptr_destructor(STRING)`.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun variantText(value: GDExtensionConstVariantPtr?): String? {
    if (value == null) return null
    val stringify = Gd.variantStringify ?: return null
    val destructor = Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING)
    memScoped {
        val holder = alloc<COpaquePointerVar>()
        stringify.invoke(value, holder.ptr)
        val text = stringFromSlot(holder.ptr)
        destructor?.invoke(holder.ptr)
        return text
    }
}

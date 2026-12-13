package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*
import kotlin.concurrent.AtomicLong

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

/** Interns a Kotlin UTF-8 identifier without reinterpreting its bytes as Latin-1. */
@OptIn(ExperimentalForeignApi::class)
internal fun makeStringName(value: String): StringNameRef {
    val construct = requireNotNull(Gd.stringNameNewUtf8) { "string_name_new_with_utf8_chars unavailable" }
    val variable = nativeHeap.alloc<COpaquePointerVar>()
    memScoped { construct.invoke(variable.ptr, value.cstr.getPointer(memScope)) }
    return StringNameRef(variable)
}

/**
 * `GDExtensionPropertyInfo.hint_string` is a Godot `String`, not a StringName
 * (gdextension_interface.h:214), and ClassDB copies it during registration — so this slot needs
 * engine-owned `String` storage that outlives every registration call. Released at SCENE teardown.
 */
@OptIn(ExperimentalForeignApi::class)
private var emptyStringVar: COpaquePointerVar? = null

@OptIn(ExperimentalForeignApi::class)
internal fun emptyString(): GDExtensionStringPtr = withBindingLock {
    val variable = emptyStringVar ?: nativeHeap.alloc<COpaquePointerVar>().also {
        stringConstructUtf8(it.ptr, ByteArray(0))
        emptyStringVar = it
    }
    variable.ptr
}

/**
 * StringNames needed on hot paths (every instance creation, every property access) are built once and live for
 * the extension lifetime. The map is locked, not because the names are wanted off-thread — they are not — but
 * because the *loader* virtuals read through here and 4.8 runs `_load`/`_recognize_path` on a WorkerThreadPool
 * thread (measured: `load_off=10 load_main=0` in scene/threaded_load.gd). An unlocked `getOrPut` racing a
 * `put` is a HashMap resize race, which is a corrupt map rather than a wrong count.
 *
 * Intern inside the lock so a first-use race never allocates a second native handle.
 * The engine does not invoke extension callbacks under its StringName mutex.
 */
@OptIn(ExperimentalForeignApi::class)
private val stringNameCache = HashMap<String, StringNameRef>()

@OptIn(ExperimentalForeignApi::class)
internal fun cachedStringName(value: String): StringNameRef =
    withBindingLock { stringNameCache.getOrPut(value) { makeStringName(value) } }

// Generated script classes can outlive a SCENE registration in a resident library.
// Only initialized slots join the cleanup list. Lazy initialization is synchronized;
// teardown runs exclusively after unregistering callbacks, including the worker loader.
private val sceneReleases = mutableListOf<() -> Unit>()

internal class SceneSlot<T>(private val release: (T) -> Unit = {}, private val create: () -> T) {
    private fun fresh(): Lazy<T> = lazy {
        val value = create()
        withBindingLock {
            sceneReleases.add {
                slot = fresh()
                release(value)
            }
        }
        value
    }

    private var slot: Lazy<T> = fresh()
    operator fun getValue(owner: Any?, property: kotlin.reflect.KProperty<*>): T = slot.value
}

@OptIn(ExperimentalForeignApi::class)
internal fun releaseSceneMetadata() {
    val tables = withBindingLock { sceneReleases.toList().also { sceneReleases.clear() } }
    // Destroy dependent tables and their default Variants before the shared strings.
    // No binding mutex is held across an engine destructor.
    tables.asReversed().forEach { it() }
    val names = withBindingLock { stringNameCache.values.toList().also { stringNameCache.clear() } }
    names.forEach { it.release() }
    val hints = releaseInternedStrings()
    emptyStringVar?.let {
        Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING)?.invoke(it.ptr)
        nativeHeap.free(it)
        emptyStringVar = null
    }
    report("scene metadata released: slots=${tables.size} names=${names.size} hints=$hints")
}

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
 * The engine interns the name from the length-aware String, and the constructed Variant owns its reference,
 * so [dest] needs no separate StringName release. This path also avoids caching arbitrary Variant text.
 *
 * `gdextension_variant_construct` placement-constructs a default (NIL) Variant over [dest] before matching
 * ([core/extension/gdextension_interface.cpp:837-841](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L837)),
 * which is why the destination must be a slot known to be empty — an engine return slot arrives live **and NIL**,
 * and a NIL Variant holds no resources, exactly the condition [variantWriteString] documents. A failed match still
 * leaves the slot a well-formed NIL, so a caller that writes NIL afterwards is redundant rather than unsafe.
 *
 * [onConstructed] runs immediately after the placement-construct above, and only then: the two early `return false`
 * branches leave [dest] as they found it, so a caller that owns [dest] as a [VariantSlot] cannot release it. The
 * slot overload passes `markConstructed`, which is the difference between a refused name costing one skipped
 * release and one release of storage nothing ever wrote.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun variantWriteStringName(
    dest: GDExtensionUninitializedVariantPtr?,
    value: String,
    onConstructed: () -> Unit = {},
): Boolean {
    if (dest == null) return false
    val construct = Gd.variantConstruct ?: return false
    memScoped {
        val source = VariantSlot.raw(this)
        if (!variantWriteString(source.pointer, value)) return false
        source.markConstructed()
        val arguments = allocArray<GDExtensionConstVariantPtrVar>(1).also { it[0] = source.pointer }
        val error = alloc<GDExtensionCallError>()
        // Written first: the proc only fills the struct on the paths it knows about, and a stack leftover read
        // back as OK would report a refused name as a successful one.
        error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
        construct.invoke(GDEXTENSION_VARIANT_TYPE_STRING_NAME, dest, arguments, 1, error.ptr)
        onConstructed()
        source.destroy()
        return error.error == GDEXTENSION_CALL_OK
    }
}

/** [variantWriteStringName] into a slot this binding carved, so the slot learns whether the proc reached it. */
@OptIn(ExperimentalForeignApi::class)
internal fun variantWriteStringName(dest: VariantSlot, value: String): Boolean =
    variantWriteStringName(dest.pointer, value) { dest.markConstructed() }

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
        val nameSlot = VariantSlot.raw(this)
        if (!variantWriteString(nameSlot.pointer, name)) {
            objectSlot.destroy()
            return false
        }
        nameSlot.markConstructed()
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
internal fun stringFromSlot(slot: GDExtensionConstTypePtr?, maxUtf8Bytes: Long = Int.MAX_VALUE.toLong()): String? {
    val convert = Gd.stringToUtf8Chars ?: return null
    if (slot == null) return null
    val needed = convert.invoke(slot, null, 0)
    if (needed !in 0L..maxUtf8Bytes) return null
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

/**
 * What every [VariantSlot] did, counted — the judge for "a Variant is released exactly when it was constructed".
 *
 * The numbers exist because "it did not crash" is not an answer: `variant_destroy` on a slot no engine proc
 * ever constructed reads whatever the `memScoped` block left at those 32 bytes, and on a single-precision build a
 * NIL Variant is four zero bytes — so garbage that happens to read as type 0 destroys as NIL and prints nothing.
 * A driver can only tell a correct release from a lucky one by counting.
 *
 *  * `slot_alloc` — slots carved. Neither number bounds the other, and a driver that compares them has to say which
 *    of the two reasons it is excluding:
 *    * `slot_alloc` larger — a writer that answers `false` before it reaches the slot (`variantWriteString`
 *      returning early on a missing constructor, Marshalling.kt:84-90) leaves it unconstructed, and unconstructed
 *      storage in a `memScoped` block needs no release.
 *    * `slot_destroyed` larger — a slot a walk **reuses**, which [VariantSlot.markConstructed] re-arms: one
 *      allocation, one release per construction. `walkIndexed` reads N array elements through one slot and owes N
 *      releases, so a run that walks containers ends with `slot_destroyed` above `slot_alloc` and is correct.
 *  * `slot_destroyed` — Variants handed to `variant_destroy`.
 *  * `slot_destroy_skipped` — `destroy()` called on a slot nothing had constructed. **Must stay 0.** This is the
 *    counter that fires if a call site ever allocates a return slot before resolving the method bind and the
 *    receiver it is about to pass, the shape `NodeAccess.callGenerated` had.
 *  * `slot_destroy_repeat` — `destroy()` called twice on one slot with no re-arm in between. **Must stay 0.** A
 *    second `variant_destroy` on an already-released Variant is the same class of read as the skip above.
 *  * `slot_return_carved` / `slot_return_unconstructed` — the same two facts, counted only over the return slot of a
 *    generated call ([VariantSlot.returnSlot]). Two separate reasons, both measured
 *    (logs/qoder-parity/p0-1-slot-before.log, -negative.log, -after.log):
 *    * They cannot be read off the process-wide totals, because a refusal can drag the engine's own diagnostic path
 *      in with it. Asking `classdb_get_method_bind` for a hash the pinned engine does not have makes the engine
 *      `ERR_PRINT`, and `_err_print_error` asks every registered language for its backtrace
 *      (`ScriptServer::capture_script_backtraces`, core/error/error_macros.cpp:126) — so the stale-hash case carves
 *      nine slots in this binding's `debug_*` virtuals before `method()` has answered. All nine are constructed and
 *      released and none of them is a return slot.
 *    * The release-side cells alone do not catch the regression. Restoring the old order *and* the old "the next
 *      statement constructs it" promise leaves `slot_alloc == slot_destroyed` with `slot_destroy_skipped` and
 *      `slot_destroy_repeat` both at 0 and prints nothing at all: `variant_destroy` over 32 bytes nothing
 *      constructed reads the zeros a `memScoped` frame usually leaves, destroys a NIL, and moves on. Only
 *      `slot_return_carved` — a refusal that carved a return slot it had no business carving — names it. With the
 *      order wrong but the tracking right, `slot_return_unconstructed` fires instead, which is the second half of
 *      the same claim.
 *
 * `AtomicLong`, not [BindingLock]: `destroy()` calls `variant_destroy`, and the lock's first rule is that no
 * locked region reaches the engine (BindingLock.kt:29-33). Slot traffic is also worker-thread traffic —
 * `ResourceFormatLoader::_load` builds container slots on a pool thread — so the counters cannot be plain fields.
 */
internal object SlotLedger {
    private val allocations = AtomicLong(0)
    private val destroys = AtomicLong(0)
    private val skips = AtomicLong(0)
    private val repeats = AtomicLong(0)
    private val returns = AtomicLong(0)
    private val returnsUnconstructed = AtomicLong(0)

    fun allocated() { allocations.incrementAndGet() }
    fun destroyed() { destroys.incrementAndGet() }
    fun skipped() { skips.incrementAndGet() }
    fun repeated() { repeats.incrementAndGet() }
    fun returnCarved() { returns.incrementAndGet() }
    fun returnUnconstructed() { returnsUnconstructed.incrementAndGet() }

    /**
     * The six counters as numbers, in the order [state] prints them.
     *
     * For a caller that has to bracket *one* operation and report the difference, which the drivers cannot do from
     * outside: a GDScript `store.call("slot_read", id)` costs on the order of a hundred slots in the dispatch path
     * before `callGenerated` carves its one return slot, so a delta taken around the whole call measures the
     * boundary rather than the thing under test.
     */
    fun reading(): LongArray = longArrayOf(allocations.value, destroys.value, skips.value, repeats.value,
        returns.value, returnsUnconstructed.value)

    fun state(): String = "slot_alloc=${allocations.value} slot_destroyed=${destroys.value} " +
        "slot_destroy_skipped=${skips.value} slot_destroy_repeat=${repeats.value} " +
        "slot_return_carved=${returns.value} slot_return_unconstructed=${returnsUnconstructed.value}"
}

/**
 * 32 bytes of Variant storage plus the answer to one question: has an engine proc constructed into it yet?
 *
 * [uninitialized] and [permanent] promise "yes, the next statement is an engine proc that constructs
 * unconditionally" — true of `variant_from_type_constructor`, of `variant_construct`
 * (`memnew_placement(r_base, Variant)` before any matching, gdextension_interface.cpp:838) and of
 * `object_method_bind_call` (`memnew_placement(r_return, Variant(mb->call(…)))`, gdextension_interface.cpp:1335-1348,
 * so even a call error leaves a live Variant). [raw] makes no promise and requires [markConstructed]; it is the
 * form for a slot whose construction is separated from its allocation by anything that can throw, and for a slot a
 * loop reuses — [markConstructed] re-arms it, so `destroy` after each iteration releases that iteration's Variant
 * and nothing else. [returnSlot] is [raw] counted separately, for the one slot whose accounting a driver has to be
 * able to read on its own.
 */
@OptIn(ExperimentalForeignApi::class)
internal class VariantSlot private constructor(
    private val storage: CPointer<LongVar>,
    private val ownsStorage: Boolean,
    constructed: Boolean,
    private val isReturn: Boolean = false,
) {
    val pointer: COpaquePointer get() = storage.reinterpret()
    private var constructed = constructed
    private var released = false
    private var storageFreed = false

    init {
        SlotLedger.allocated()
        if (isReturn) SlotLedger.returnCarved()
    }

    /**
     * Records that an engine proc has constructed a Variant into this slot, and re-arms it after a [destroy].
     *
     * The re-arm is what makes a reused slot honest: `variant_get_indexed` and `variant_get_keyed` both take a
     * `GDExtensionUninitializedVariantPtr` and placement-construct unconditionally
     * ([core/extension/gdextension_interface.cpp:436](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L436),
     * [:445](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L445)), so a walk that
     * reads N elements through one slot owes N releases — one per construction, not one per allocation. Without it,
     * the flag below read "already released" from the first iteration onwards and every element after the first
     * leaked its Variant, which a `List<RefCounted>` answers as a reference count one higher than the list is long.
     */
    fun markConstructed() {
        constructed = true
        released = false
    }

    /**
     * Releases the Variant if there is one and, for a [permanent] slot, the heap block that holds it.
     *
     * The `released` and `constructed` tests are the whole point: neither a second release of the *same* Variant nor
     * a release of unconstructed storage reaches the engine, and each refusal is counted so a driver can fail on it
     * rather than inherit whatever the leftover bytes happened to be. A reuse is not a second release of the same
     * Variant — [markConstructed] clears the flag first.
     */
    fun destroy() {
        when {
            released -> SlotLedger.repeated()
            !constructed -> {
                SlotLedger.skipped()
                if (isReturn) SlotLedger.returnUnconstructed()
            }
            else -> {
                Gd.variantDestroy?.invoke(pointer)
                constructed = false
                released = true
                SlotLedger.destroyed()
            }
        }
        if (ownsStorage && !storageFreed) {
            storageFreed = true
            nativeHeap.free(storage)
        }
    }

    companion object {
        /** Storage an engine proc is about to construct into, with no throwing expression in between. */
        fun uninitialized(mem: MemScope): VariantSlot = VariantSlot(mem.allocArray(VARIANT_LONGS), false, true)

        /** Storage nothing has constructed yet; the caller owes a [markConstructed] once a proc has. */
        fun raw(mem: MemScope): VariantSlot = VariantSlot(mem.allocArray(VARIANT_LONGS), false, false)

        /**
         * [raw], accounted as the return slot of one generated call. `NodeAccess.callGenerated` is the only caller,
         * and the separate accounting is what lets a driver say "this refusal carved no return slot" without also
         * having to say how many slots the engine's own error print spent getting there.
         */
        fun returnSlot(mem: MemScope): VariantSlot = VariantSlot(mem.allocArray(VARIANT_LONGS), false, false, true)

        /**
         * A slot that outlives the `memScoped` block it was built in, for a Variant the binding keeps between
         * engine calls — a script's retained `Callable`. Its [destroy] releases the Variant *and* the block, so a
         * retained value cannot leak its storage.
         */
        fun permanent(): VariantSlot = VariantSlot(nativeHeap.allocArray(VARIANT_LONGS), true, true)
    }
}

/** Copies an engine Variant (any type) into our own storage; caller owns the copy. */
@OptIn(ExperimentalForeignApi::class)
internal fun variantCopyInto(dest: VariantSlot, src: GDExtensionConstVariantPtr?): Boolean {
    val copy = Gd.variantNewCopy ?: return false
    if (src == null) return false
    copy.invoke(dest.pointer, src)
    dest.markConstructed()
    return true
}

@OptIn(ExperimentalForeignApi::class)
internal fun variantTypeOf(value: GDExtensionConstVariantPtr?): GDExtensionVariantType? =
    Gd.variantGetType?.invoke(value)

/**
 * Compares two borrowed engine StringNames without converting their names to text.
 * The typed evaluator takes the raw StringName slots and writes one byte:
 * OperatorEvaluatorEqual uses PtrToArg<bool>::encode, whose ABI type is uint8_t.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun stringNameEquals(a: GDExtensionConstStringNamePtr?, b: GDExtensionConstStringNamePtr?): Boolean {
    if (a == null || b == null) return false
    val compare = Gd.stringNameEqualEvaluator
    if (compare != null) {
        return memScoped {
            val result = alloc<UByteVar>()
            compare.invoke(a, b, result.ptr)
            result.value != 0.toUByte()
        }
    }
    // Keep the Variant equality path if the engine does not expose the typed evaluator.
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
/** P5-151 — a Godot `String` the engine owns, read as Kotlin text (the [stringNameText] route, for a String). */
internal fun godotStringText(value: GDExtensionConstStringPtr?): String? {
    if (value == null) return null
    val fromString = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING) ?: return null
    memScoped {
        val variant = VariantSlot.uninitialized(this)
        fromString.invoke(variant.pointer, value)
        val text = variantText(variant.pointer)
        variant.destroy()
        return text
    }
}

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

@OptIn(ExperimentalForeignApi::class)
internal fun variantReadBoolean(value: GDExtensionConstVariantPtr?): Boolean? {
    if (value == null || variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_BOOL) return null
    val fromVariant = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_BOOL) ?: return null
    return memScoped {
        val out = alloc<UByteVar>()
        fromVariant.invoke(out.ptr, value)
        out.value.toInt() != 0
    }
}

/**
 * Renders any Variant into text. Same slot discipline as [stringNameText]'s second half: `variant_stringify`
 * **places** a `String` into the slot it is handed, so the destination is our own zeroed storage and the only
 * release path is `variant_get_ptr_destructor(STRING)`.
 */
@OptIn(ExperimentalForeignApi::class)
internal fun variantText(value: GDExtensionConstVariantPtr?, maxUtf8Bytes: Long = Int.MAX_VALUE.toLong()): String? {
    if (value == null) return null
    val stringify = Gd.variantStringify ?: return null
    val destructor = Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING)
    memScoped {
        val holder = alloc<COpaquePointerVar>()
        stringify.invoke(value, holder.ptr)
        val text = stringFromSlot(holder.ptr, maxUtf8Bytes)
        destructor?.invoke(holder.ptr)
        return text
    }
}

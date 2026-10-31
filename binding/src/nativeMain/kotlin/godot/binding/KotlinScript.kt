@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * M2 spike 2 — a Kotlin-owned `Script` that produces a real script instance.
 *
 * Two ABI facts drive the shape of this file, both read out of engine source rather than guessed:
 *
 *  * `_instance_create` returns `GDExtensionPtr<void>` (core/object/script_language_extension.h:63-68),
 *    i.e. a **raw pointer**, so the `ScriptInstanceExtension` the engine builds for us via
 *    `script_instance_create3` is handed straight back — no `Ref` refcount migration, no
 *    `ref_set_object` — that trap belongs to `Ref<T>` returns, and `_get_base_script` is the one such
 *    return this spike can reach from GDScript, so it is exercised here too (S2-i).
 *  * Every callback in `GDExtensionScriptInstanceInfo3` is null-guarded by the engine
 *    (script_language_extension.h:785-1010), so a spike may leave most of the 26 unset. Two of them are
 *    *not* optional in practice: `get_script_func` (else `ScriptInstance::get_script()` is null) and
 *    `refcount_decremented_func` — the extension override returns **false** when unset, and
 *    `RefCounted::unreference()` computes `die = die && script_ret` (core/object/ref_counted.cpp:96-101),
 *    so a null func means the instance wrapper can never be freed.
 *
 * `refcount_decremented` therefore returns 1 ("it can die", core/object/script_instance.h:84).
 *
 * This is also the §6.4 bypass experiment: the script object is built by `KotlinScript.new()` in
 * Kotlin/KF, assigned with `Node.set_script()`, and never goes through `ResourceLoader` — which is what
 * decides whether the missing `ResourceFormatLoaderExtension` blocks M2-A/M2-B or only "load from .kt".
 */
internal object KotlinScriptType {
    const val CLASS_NAME = "KotlinScript"
    const val PARENT_NAME = "ScriptExtension"

    var handle: NativeClassHandle? = null
        private set

    /** Aggregate counters the acceptance script reads back through `probe_state`. */
    var classCreated = 0L
        private set
    var classFreed = 0L
        private set
    var instanceCreateCalls = 0L
        private set
    var instanceCreateFails = 0L
        private set
    var instanceFreeCalls = 0L
        private set
    var notificationCalls = 0L
        private set
    var readyNotifications = 0L
        private set
    var hasMethodCalls = 0L
        private set
    var callCalls = 0L
        private set
    var pingCalls = 0L
        private set
    var refIncremented = 0L
        private set
    var refDecremented = 0L
        private set
    var toStringCalls = 0L
        private set
    var ownerCalls = 0L
        private set
    var scriptCalls = 0L
        private set
    var languageCalls = 0L
        private set
    var nullInstanceCalls = 0L
        private set
    var baseScriptCalls = 0L
        private set
    var baseScriptSets = 0L
        private set
    var languageVirtualCalls = 0L
        private set
    var lastInstanceCreateError = -1L
        private set

    /** Last `Node` notification seen, so the driver can assert it was NOTIFICATION_READY (13). */
    var lastNotification = -1
        private set

    /**
     * A second, Kotlin-owned `KotlinScript` handed back from `_get_base_script`. It exists to exercise
     * the one return-slot shape this spike has no other way to reach: `Ref<Script>` is a live C++ `Ref`,
     * so filling it means `ref_set_object` (gdextension_interface.h:2673-2681), not a pointer write.
     * Refcount 1 from `classdb_construct_object3` (class_db.cpp:636-640 `init_ref()`) is ours; every
     * `Ref` the engine copies out balances itself, so destroying it at deinitialize leaves no residue.
     */
    var baseScript: GDExtensionObjectPtr? = null
        private set

    fun register(): Boolean {
        val classHandle = registerNativeClass(
            className = CLASS_NAME,
            parentClass = PARENT_NAME,
            create = staticCFunction(::gdScriptCreateInstance),
            free = staticCFunction(::gdScriptFreeInstance),
            virtuals = scriptVirtuals(),
        ) ?: run {
            report("KotlinScript class registration failed")
            return false
        }
        handle = classHandle
        if (scriptInstanceInfo == null) buildScriptInstanceInfo()
        registerNativeMethod(
            classHandle,
            "probe_state",
            returnType = GDEXTENSION_VARIANT_TYPE_STRING,
            call = staticCFunction(::gdScriptProbeCall),
            ptrcall = staticCFunction(::gdScriptProbePtrCall),
        )
        baseScript = Gd.constructObject3?.invoke(classHandle.nameRef.address)
        report("KotlinScript registered (parent $PARENT_NAME), base script probe ${if (baseScript == null) "unavailable" else "alive"}")
        return true
    }

    fun unregister() {
        // Destroy before unregistering the class: ClassDB refuses to drop a class that still has instances.
        baseScript?.let { Gd.objectDestroy?.invoke(it) }
        baseScript = null
        handle?.let { unregisterNativeClass(it.className) }
        handle = null
        // The engine keeps no copy of the Info3 struct (gdextension_interface.cpp:1543-1548 assigns the
        // pointer, `free_native_info` stays false), but no instance can outlive SCENE deinitialize.
    }

    fun count(field: String) {
        when (field) {
            "instance_create" -> instanceCreateCalls++
            "instance_create_fail" -> instanceCreateFails++
            "instance_free" -> instanceFreeCalls++
            "notification" -> notificationCalls++
            "ready" -> readyNotifications++
            "has_method" -> hasMethodCalls++
            "call" -> callCalls++
            "ping" -> pingCalls++
            "ref_inc" -> refIncremented++
            "ref_dec" -> refDecremented++
            "to_string" -> toStringCalls++
            "owner" -> ownerCalls++
            "script" -> scriptCalls++
            "language" -> languageCalls++
            "null_instance" -> nullInstanceCalls++
            "base_calls" -> baseScriptCalls++
            "base_sets" -> baseScriptSets++
            "lang_virtual" -> languageVirtualCalls++
            "created" -> classCreated++
            "freed" -> classFreed++
        }
    }

    fun noteNotification(what: Int) {
        lastNotification = what
    }

    fun noteCreateError(code: Long) {
        lastInstanceCreateError = code
    }

    fun probeState(): String =
        "created=$classCreated freed=$classFreed " +
            "instance_create=$instanceCreateCalls instance_create_fail=$instanceCreateFails " +
            "instance_free=$instanceFreeCalls " +
            "notification=$notificationCalls ready=$readyNotifications last_notification=$lastNotification " +
            "has_method=$hasMethodCalls call=$callCalls ping=$pingCalls " +
            "ref_inc=$refIncremented ref_dec=$refDecremented to_string=$toStringCalls " +
            "owner=$ownerCalls script=$scriptCalls language=$languageCalls " +
            "base_calls=$baseScriptCalls base_sets=$baseScriptSets lang_virtual=$languageVirtualCalls " +
            "base_live=${if (baseScript == null) 0 else 1} " +
            "null_instance=$nullInstanceCalls last_create_error=$lastInstanceCreateError"
}

/** One attached script instance: the owner node and the script object it came from. */
internal class ScriptInstanceData(
    val owner: GDExtensionObjectPtr?,
    val script: GDExtensionObjectPtr?,
)

/** Kotlin state of a `KotlinScript` object. `objectPtr` is what `get_script_func` must hand back. */
internal class ScriptState {
    var objectPtr: GDExtensionObjectPtr? = null
}

private fun scriptState(instance: GDExtensionClassInstancePtr?): ScriptState? =
    instance?.asStableRef<ScriptState>()?.get()

private fun instanceData(data: GDExtensionScriptInstanceDataPtr?): ScriptInstanceData? =
    data?.asStableRef<ScriptInstanceData>()?.get()

// --- class registration ---------------------------------------------------------------

/**
 * The required virtuals of `ScriptExtension` (37 in the 4.8-beta2 snapshot; 33 carry `is_required`).
 * Unimplemented required ones are registered as callbacks that write nothing rather than left out: a
 * missing callback logs "Required virtual method ... must be overridden" (core/object/gdvirtual.gen.h:23),
 * and every object-typed return slot is a live default-constructed object, so "writes nothing" is a
 * well-formed empty answer (docs/M2_SCRIPT_LANGUAGE_ABI.md §3bis). Scalar slots are always written
 * explicitly, because `ZeroInitializer` does not touch them in the `GDVIRTUAL` path.
 */
private fun scriptVirtuals(): List<NativeVirtual> {
    val noOp = staticCFunction(::gdVirtualNoOp)
    val falseReturn = staticCFunction(::gdVirtualReturnFalse)
    return listOf(
        NativeVirtual("_can_instantiate", staticCFunction(::gdVirtualReturnTrue)),
        NativeVirtual("_get_instance_base_type", staticCFunction(::gdVirtualGetInstanceBaseType)),
        NativeVirtual("_get_language", staticCFunction(::gdVirtualGetLanguage)),
        NativeVirtual("_instance_create", staticCFunction(::gdVirtualInstanceCreate)),
        NativeVirtual("_placeholder_instance_create", staticCFunction(::gdVirtualNullPointer)),
        NativeVirtual("_is_valid", staticCFunction(::gdVirtualReturnTrue)),
        NativeVirtual("_has_method", staticCFunction(::gdVirtualScriptHasMethod)),
        NativeVirtual("_has_source_code", staticCFunction(::gdVirtualReturnFalse)),
        NativeVirtual("_get_source_code", staticCFunction(::gdVirtualEmptyString)),
        NativeVirtual("_set_source_code", noOp),
        NativeVirtual("_is_tool", falseReturn),
        NativeVirtual("_get_script_method_list", noOp),
        NativeVirtual("_get_script_property_list", noOp),
        NativeVirtual("_get_script_signal_list", noOp),
        NativeVirtual("_has_script_signal", falseReturn),
        NativeVirtual("_get_property_default_value", noOp),
        NativeVirtual("_has_property_default_value", falseReturn),
        NativeVirtual("_update_exports", noOp),
        NativeVirtual("_get_constants", noOp),
        NativeVirtual("_get_members", noOp),
        NativeVirtual("_get_rpc_config", noOp),
        NativeVirtual("_get_method_info", noOp),
        NativeVirtual("_get_doc_class_name", noOp),
        NativeVirtual("_get_documentation", noOp),
        NativeVirtual("_get_member_line", staticCFunction(::gdVirtualMemberLine)),
        NativeVirtual("_is_placeholder_fallback_enabled", falseReturn),
        NativeVirtual("_get_base_script", staticCFunction(::gdVirtualGetBaseScript)),
        NativeVirtual("_get_global_name", noOp),
        NativeVirtual("_inherits_script", falseReturn),
        NativeVirtual("_reload", staticCFunction(::gdVirtualReturnOk)),
        NativeVirtual("_editor_can_reload_from_file", falseReturn),
        NativeVirtual("_placeholder_erased", noOp),
        NativeVirtual("_has_static_method", falseReturn),
        NativeVirtual("_instance_has", staticCFunction(::gdVirtualReturnFalse)),
        NativeVirtual("_is_abstract", falseReturn),
        NativeVirtual("_get_class_icon_path", staticCFunction(::gdVirtualEmptyString)),
        NativeVirtual("_get_script_method_argument_count", noOp),
    )
}

// --- class instance callbacks -----------------------------------------------------------

private fun gdScriptCreateInstance(
    userdata: COpaquePointer?,
    notifyPostinitialize: GDExtensionBool,
): GDExtensionObjectPtr? {
    KotlinScriptType.count("created")
    val state = ScriptState()
    val objectPtr = createWithParent(
        parent = KotlinScriptType.PARENT_NAME,
        className = KotlinScriptType.CLASS_NAME,
        state = state,
        notifyPostinitialize = notifyPostinitialize,
    ) ?: return null
    state.objectPtr = objectPtr
    return objectPtr
}

private fun gdScriptFreeInstance(userdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?) {
    if (instance == null) return
    instance.asStableRef<ScriptState>().dispose()
    KotlinScriptType.count("freed")
}

// --- class virtuals ---------------------------------------------------------------------

private fun gdVirtualReturnTrue(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    rRet?.reinterpret<UByteVar>()?.pointed?.value = 1.toUByte()
}

private fun gdVirtualNullPointer(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = null
}

private fun gdVirtualEmptyString(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    // Leaving the slot untouched is the correct "empty String" answer here; writing nothing is also
    // what `gdVirtualNoOp` does, kept separate so the intent is readable at the call site.
    stringConstructInPlace(rRet, "")
}

private fun gdVirtualMemberLine(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    rRet?.reinterpret<LongVar>()?.pointed?.value = -1L
}

private fun gdVirtualReturnOk(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    // `Error` is an enum; its EncodeT is int64_t and OK is 0.
    rRet?.reinterpret<LongVar>()?.pointed?.value = 0L
}

/**
 * `StringName` return slot: `PtrToArg<StringName>::EncodeT` is the StringName itself
 * (core/variant/method_ptrcall.h), default-constructed, so constructing in place is the whole job.
 */
private fun gdVirtualGetInstanceBaseType(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    val construct = Gd.stringNameNewLatin1 ?: return
    val slot = rRet?.reinterpret<COpaquePointerVar>() ?: return
    memScoped { construct.invoke(slot, "Node2D".cstr.getPointer(memScope), 0.toUByte()) }
}

private fun gdVirtualGetLanguage(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinScriptType.count("lang_virtual")
    rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = KotlinLanguage.objectPtr
}

/**
 * `Ref<Script>` return slot (§3bis had this as landed-but-unverified). `PtrToArg<Ref<Script>>::EncodeT`
 * is the `Ref` object itself, so the only correct write is `ref_set_object`; the slot arrives as a live,
 * default-constructed empty `Ref`, which is also the answer we give to break the inheritance chain on the
 * probe object and whenever the slot or the probe object is missing.
 */
private fun gdVirtualGetBaseScript(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinScriptType.count("base_calls")
    val self = scriptState(instance)?.objectPtr
    val base = KotlinScriptType.baseScript
    val setRef = Gd.refSetObject
    if (self == null || base == null || setRef == null || self == base || rRet == null) return
    setRef.invoke(rRet, base)
    KotlinScriptType.count("base_sets")
}

private fun gdVirtualScriptHasMethod(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinScriptType.count("has_method")
    val name = args?.get(0)
    val known = name != null &&
        (stringNameEquals(name, cachedStringName("_ready").address) ||
            stringNameEquals(name, cachedStringName("kotlin_ping").address))
    rRet?.reinterpret<UByteVar>()?.pointed?.value = if (known) 1.toUByte() else 0.toUByte()
}

/**
 * The engine's `ScriptExtension::instance_create` declares `GDExtensionPtr<void> ret = nullptr;` and
 * reinterprets whatever we write as a `ScriptInstance *` (script_language_extension.h:63-68).
 */
private fun gdVirtualInstanceCreate(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    val owner = args?.get(0)?.reinterpret<COpaquePointerVar>()?.pointed?.value
    val script = scriptState(instance)?.objectPtr
    val create = Gd.scriptInstanceCreate3
    val info = scriptInstanceInfo
    if (owner == null || script == null || create == null || info == null) {
        KotlinScriptType.count("null_instance")
        KotlinScriptType.count("instance_create_fail")
        rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = null
        return
    }
    val dataRef = StableRef.create(ScriptInstanceData(owner, script))
    val built = create.invoke(info, dataRef.asCPointer())
    if (built == null) {
        dataRef.dispose()
        KotlinScriptType.count("instance_create_fail")
        KotlinScriptType.noteCreateError(-1)
        rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = null
        return
    }
    KotlinScriptType.count("instance_create")
    KotlinScriptType.noteCreateError(0)
    rRet?.reinterpret<COpaquePointerVar>()?.pointed?.value = built
}

// --- script instance callback table -----------------------------------------------------

/** Process-lifetime copy of `GDExtensionScriptInstanceInfo3`; the engine stores the pointer, not a copy. */
private var scriptInstanceInfo: CPointer<GDExtensionScriptInstanceInfo3>? = null

private fun buildScriptInstanceInfo() {
    val info = nativeHeap.alloc<GDExtensionScriptInstanceInfo3>()
    // M2-B will fill in set/get/property lists; every one of them is null-guarded engine-side.
    info.set_func = null
    info.get_func = null
    info.get_property_list_func = null
    info.free_property_list_func = null
    info.get_class_category_func = null
    info.property_can_revert_func = null
    info.property_get_revert_func = null
    info.get_owner_func = staticCFunction(::siGetOwner)
    info.get_property_state_func = null
    info.get_method_list_func = null
    info.free_method_list_func = null
    info.get_property_type_func = null
    info.validate_property_func = null
    info.has_method_func = staticCFunction(::siHasMethod)
    info.get_method_argument_count_func = null
    info.call_func = staticCFunction(::siCall)
    info.notification_func = staticCFunction(::siNotification)
    info.to_string_func = staticCFunction(::siToString)
    info.refcount_incremented_func = staticCFunction(::siRefcountIncremented)
    info.refcount_decremented_func = staticCFunction(::siRefcountDecremented)
    info.get_script_func = staticCFunction(::siGetScript)
    info.is_placeholder_func = null
    info.set_fallback_func = null
    info.get_fallback_func = null
    info.get_language_func = staticCFunction(::siGetLanguage)
    info.free_func = staticCFunction(::siFree)
    scriptInstanceInfo = info.ptr
}

private fun siGetOwner(data: GDExtensionScriptInstanceDataPtr?): GDExtensionObjectPtr? {
    val instance = instanceData(data)
    if (instance == null) KotlinScriptType.count("null_instance") else KotlinScriptType.count("owner")
    return instance?.owner
}

private fun siHasMethod(data: GDExtensionScriptInstanceDataPtr?, name: GDExtensionConstStringNamePtr?): GDExtensionBool {
    KotlinScriptType.count("has_method")
    if (instanceData(data) == null) KotlinScriptType.count("null_instance")
    val known = name != null &&
        (stringNameEquals(name, cachedStringName("_ready").address) ||
            stringNameEquals(name, cachedStringName("kotlin_ping").address))
    return if (known) 1.toUByte() else 0.toUByte()
}

private fun siCall(
    data: GDExtensionScriptInstanceDataPtr?,
    method: GDExtensionConstStringNamePtr?,
    arguments: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    KotlinScriptType.count("call")
    val instance = instanceData(data)
    if (instance == null) KotlinScriptType.count("null_instance")
    if (method != null && stringNameEquals(method, cachedStringName("kotlin_ping").address)) {
        KotlinScriptType.count("ping")
        ok(rError)
        variantWriteString(rReturn, "pong")
        return
    }
    if (method != null && stringNameEquals(method, cachedStringName("_ready").address)) {
        ok(rError)
        return
    }
    rError?.pointed?.apply {
        this.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
        argument = -1
        expected = -1
    }
}

private fun siNotification(data: GDExtensionScriptInstanceDataPtr?, what: Int, reversed: GDExtensionBool) {
    if (instanceData(data) == null) {
        KotlinScriptType.count("null_instance")
        return
    }
    KotlinScriptType.count("notification")
    KotlinScriptType.noteNotification(what)
    if (what == NOTIFICATION_READY) KotlinScriptType.count("ready")
}

private fun siToString(data: GDExtensionScriptInstanceDataPtr?, rIsValid: CPointer<UByteVar>?, rOut: GDExtensionStringPtr?) {
    KotlinScriptType.count("to_string")
    rIsValid?.pointed?.value = 1.toUByte()
    val instance = instanceData(data)
    stringConstructInPlace(rOut, if (instance == null) "KotlinScriptInstance(freed)" else "KotlinScriptInstance")
}

private fun siRefcountIncremented(data: GDExtensionScriptInstanceDataPtr?) {
    KotlinScriptType.count("ref_inc")
}

/** `true` = the Ref may die (core/object/script_instance.h:84). `die = die && this` at ref_counted.cpp:99. */
private fun siRefcountDecremented(data: GDExtensionScriptInstanceDataPtr?): GDExtensionBool {
    KotlinScriptType.count("ref_dec")
    return 1.toUByte()
}

private fun siGetScript(data: GDExtensionScriptInstanceDataPtr?): GDExtensionObjectPtr? {
    val instance = instanceData(data)
    if (instance == null) KotlinScriptType.count("null_instance") else KotlinScriptType.count("script")
    return instance?.script
}

private fun siGetLanguage(data: GDExtensionScriptInstanceDataPtr?): GDExtensionScriptLanguagePtr? {
    if (instanceData(data) == null) KotlinScriptType.count("null_instance") else KotlinScriptType.count("language")
    return KotlinLanguage.objectPtr
}

private fun siFree(data: GDExtensionScriptInstanceDataPtr?) {
    if (data == null) {
        KotlinScriptType.count("null_instance")
        return
    }
    data.asStableRef<ScriptInstanceData>().dispose()
    KotlinScriptType.count("instance_free")
}

// --- probe method -----------------------------------------------------------------------

private fun gdScriptProbeCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    variantWriteString(rReturn, KotlinScriptType.probeState())
}

private fun gdScriptProbePtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    stringConstructInPlace(rReturn, KotlinScriptType.probeState())
}

private const val NOTIFICATION_READY = 13

internal fun registerKotlinScript(): Boolean = KotlinScriptType.register()

internal fun unregisterKotlinScript() {
    // Teardown first so the reported counters include the base-script probe's `freed`, which is the only
    // evidence that a Kotlin-owned `Script` object can be released cleanly from inside the extension.
    KotlinScriptType.unregister()
    report("script counters: ${KotlinScriptType.probeState()}")
}

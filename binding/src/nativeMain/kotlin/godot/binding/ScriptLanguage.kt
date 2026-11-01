@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * M2 spike 1 — Kotlin as a registered script language.
 *
 * `ScriptLanguage` derives from `Object` and is **not** RefCounted (`extension_api.json`:
 * `Object → ScriptLanguage(is_refcounted=false) → ScriptLanguageExtension(is_instantiable=true)`),
 * and `ScriptServer::_languages[]` stores a raw pointer without taking ownership
 * (core/object/script_language.cpp:239-258). So this extension owns the language instance: it is
 * destroyed here, and only *after* `Engine.unregister_script_language` removed it from the list.
 *
 * Language registration has no C ABI proc; the official path is the scripting API method
 * `Engine.register_script_language(language: ScriptLanguage /*required*/)` (compat hash 1850254898),
 * which forwards to `ScriptServer::register_language` (core/core_bind.cpp:2043).
 */
internal object KotlinLanguage {
    const val CLASS_NAME = "KotlinScriptLanguage"
    const val PARENT_NAME = "ScriptLanguageExtension"

    /** Register and unregister share one hash because they share a signature; lookup keys on class + method + hash (gdextension_interface.cpp:1633). */
    private const val LANGUAGE_METHOD_HASH: GDExtensionInt = 1850254898L

    var handle: NativeClassHandle? = null
    var objectPtr: GDExtensionObjectPtr? = null
    var lastRegisterError: Long = -1
        private set
    var lastUnregisterError: Long = -1
        private set
    var lastSecondUnregister: Long = -1
        private set

    var initCalls = 0L
        private set
    var finishCalls = 0L
        private set
    var frameCalls = 0L
        private set
    var threadEnterCalls = 0L
        private set
    var threadExitCalls = 0L
        private set
    var nameCalls = 0L
        private set
    var typeCalls = 0L
        private set
    var extensionCalls = 0L
        private set

    /** Virtuals or method calls that arrived with a null instance pointer — must stay 0. */
    var nullInstanceCalls = 0L
        private set

    fun probeState(instance: LanguageInstance?): String = withBindingLock {
        val alt = instance?.alternate == true
        "name=${LanguageInstance.nameOf(alt)} type=${LanguageInstance.typeOf(alt)} " +
            "ext=${LanguageInstance.extensionOf(alt)} alt=$alt " +
            "init=$initCalls finish=$finishCalls frame=$frameCalls " +
            "thread_enter=$threadEnterCalls thread_exit=$threadExitCalls " +
            "name_calls=$nameCalls type_calls=$typeCalls ext_calls=$extensionCalls " +
            "null_instance=$nullInstanceCalls " +
            "register_error=$lastRegisterError unregister_error=$lastUnregisterError " +
            "second_unregister=$lastSecondUnregister"
    }

    fun register(): Boolean {
        if (handle != null) return objectPtr != null
        val classHandle = registerNativeClass(
            className = CLASS_NAME,
            parentClass = PARENT_NAME,
            create = staticCFunction(::gdLanguageCreateInstance),
            free = staticCFunction(::gdLanguageFreeInstance),
            recreate = staticCFunction(::gdLanguageRecreateInstance),
            virtuals = listOf(
                NativeVirtual("_get_name", staticCFunction(::gdVirtualGetName)),
                NativeVirtual("_get_type", staticCFunction(::gdVirtualGetType)),
                NativeVirtual("_get_extension", staticCFunction(::gdVirtualGetExtension)),
                NativeVirtual("_init", staticCFunction(::gdVirtualInit)),
                NativeVirtual("_finish", staticCFunction(::gdVirtualFinish)),
                NativeVirtual("_frame", staticCFunction(::gdVirtualFrame)),
                NativeVirtual("_thread_enter", staticCFunction(::gdVirtualThreadEnter)),
                NativeVirtual("_thread_exit", staticCFunction(::gdVirtualThreadExit)),
                NativeVirtual("_has_named_classes", staticCFunction(::gdVirtualReturnFalse)),
                NativeVirtual("_supports_builtin_mode", staticCFunction(::gdVirtualReturnFalse)),
                NativeVirtual("_can_inherit_from_file", staticCFunction(::gdVirtualReturnFalse)),
                NativeVirtual("_overrides_external_editor", staticCFunction(::gdVirtualReturnFalse)),
                NativeVirtual("_debug_get_current_stack_info", staticCFunction(::gdVirtualNoOp)),
                // Both halves of the global-class pair are required virtuals, and the editor's filesystem
                // scan asks `_handles_global_class_type` for every registered language as soon as a new
                // script file appears in res:// — measured (logs/spike4-editor-import.log, the first run
                // with scripts/player.kt present). A registered no-op answers "no global class here"
                // without the `Required virtual method … must be overridden` error line.
                NativeVirtual("_handles_global_class_type", staticCFunction(::gdVirtualReturnFalse)),
                NativeVirtual("_get_global_class_name", staticCFunction(::gdVirtualNoOp)),
            ),
        ) ?: run {
            report("language class registration failed")
            return false
        }
        handle = classHandle
        registerProbeMethods(classHandle)

        // Constructing our own class routes through `classdb_construct_object3`, which runs the create
        // callback above and returns the engine `Object*`.
        val instance = Gd.constructObject3?.invoke(classHandle.nameRef.address)
        if (instance == null) {
            report("$CLASS_NAME instantiation failed")
            unregister()
            return false
        }
        objectPtr = instance

        // Registration itself invokes `get_extension()`, `get_name()` and `get_type()` on every
        // registered language (script_language.cpp:244-246), so a success here already proves the
        // engine called into Kotlin.
        lastRegisterError = callEngineLanguageMethod("register_script_language", instance)
        if (lastRegisterError != 0L) {
            report("register_script_language failed with $lastRegisterError; rolling back")
            Gd.objectDestroy?.invoke(instance)
            objectPtr = null
            unregister()
            return false
        }
        report("language registered as '${LanguageInstance.nameOf(false)}' (extension '${LanguageInstance.extensionOf(false)}')")
        return true
    }

    fun unregister() {
        objectPtr?.let { instance ->
            lastUnregisterError = callEngineLanguageMethod("unregister_script_language", instance)
            report("unregister_script_language returned $lastUnregisterError")
            Gd.objectDestroy?.invoke(instance)
            objectPtr = null
        }
        handle?.let { unregisterNativeClass(it.className) }
        handle = null
    }

    /**
     * S1-d, and the value-correctness half of S1-b.
     *
     * Registers a *second* language object of our own class. `ScriptServer::register_language`
     * rejects it with ERR_ALREADY_EXISTS only if the strings our virtuals return for it collide with
     * the strings returned for the already-registered one, so the code proves the engine consumed the
     * values rather than merely called us. A rejected candidate never enters the list; an accepted one
     * is unregistered and destroyed here so the run leaves no residue.
     *
     * Returns `register_script_language`'s Error, or a negative binding failure code.
     */
    fun probeDuplicateRegister(): Long {
        val classHandle = handle ?: return -8
        objectPtr ?: return -9
        val second = Gd.constructObject3?.invoke(classHandle.nameRef.address) ?: return -7
        val code = callEngineLanguageMethod("register_script_language", second)
        lastRegisterError = code
        if (code == 0L) {
            lastSecondUnregister = callEngineLanguageMethod("unregister_script_language", second)
            report("second language registered and removed again")
        } else {
            report("second language rejected with $code")
        }
        Gd.objectDestroy?.invoke(second)
        return code
    }

    /**
     * `Engine.(un)register_script_language(RequiredParam<ScriptLanguage>)`.
     * `RequiredParam<T>::persistent_type` is `T*` when T is not RefCounted (core/object/object.h:1073-1075)
     * and `PtrToArg<RequiredParam<T>>::EncodeT` is that persistent type (core/variant/method_ptrcall.h:298-310),
     * so the argument slot holds one plain `Object*`. The return is `enum::Error`, EncodeT int64.
     */
    internal fun callEngineLanguageMethod(method: String, language: GDExtensionObjectPtr?): Long {
        val singleton = Gd.globalGetSingleton?.invoke(cachedStringName("Engine").address) ?: return -1
        val bind = Gd.getMethodBind?.invoke(
            cachedStringName("Engine").address,
            cachedStringName(method).address,
            LANGUAGE_METHOD_HASH,
        ) ?: return -2
        val ptrcall = Gd.methodBindPtrcall ?: return -3
        memScoped {
            val slot = alloc<COpaquePointerVar>().also { it.value = language }
            val args = allocArray<GDExtensionConstTypePtrVar>(1).also { it[0] = slot.ptr }
            val result = alloc<LongVar>()
            ptrcall.invoke(bind, singleton, args, result.ptr)
            return result.value
        }
    }

    /**
     * The counters as one locked funnel. `_thread_enter`/`_thread_exit` are the engine's own announcement that a
     * WorkerThreadPool task is starting or ending on this thread (core/object/worker_thread_pool.cpp:75), so they
     * — and the load they bracket — reach these fields from a worker while the main thread reads them through
     * [probeState]. scene/threaded_load.gd counts ten of each for ten threaded loads.
     */
    fun countInit() { withBindingLock { initCalls++ } }
    fun countFinish() { withBindingLock { finishCalls++ } }
    fun countFrame() { withBindingLock { frameCalls++ } }
    fun countThreadEnter() { withBindingLock { threadEnterCalls++ } }
    fun countThreadExit() { withBindingLock { threadExitCalls++ } }
    fun countName() { withBindingLock { nameCalls++ } }
    fun countType() { withBindingLock { typeCalls++ } }
    fun countExtension() { withBindingLock { extensionCalls++ } }
    fun countNullInstance() { withBindingLock { nullInstanceCalls++ } }
}

/**
 * Per-instance Kotlin state. Names live here, not on the object, so `probe_switch_names` can make one
 * language report different strings from another language of the same class — which is what turns the
 * duplicate-registration check into a test of the values the engine read from us.
 */
internal class LanguageInstance {
    var alternate = false

    val name: String get() = nameOf(alternate)
    val type: String get() = typeOf(alternate)
    val extension: String get() = extensionOf(alternate)

    companion object {
        fun nameOf(alt: Boolean) = if (alt) "KotlinAlt" else "Kotlin"
        fun typeOf(alt: Boolean) = if (alt) "KotlinScriptAlt" else "KotlinScript"
        fun extensionOf(alt: Boolean) = if (alt) "ktx" else "kt"
    }
}

/**
 * The `p_instance` a class virtual or method callback receives is the pointer this extension handed to
 * `object_set_instance`, so it is our own `StableRef` address (make_virtuals.py passes
 * `_get_extension_instance()`).
 */
private fun languageInstance(instance: GDExtensionClassInstancePtr?): LanguageInstance? =
    instance?.asStableRef<LanguageInstance>()?.get()

// --- instance callbacks ---------------------------------------------------------------

private fun gdLanguageCreateInstance(
    userdata: COpaquePointer?,
    notifyPostinitialize: GDExtensionBool,
): GDExtensionObjectPtr? {
    val classHandle = KotlinLanguage.handle ?: return null
    val objectPtr = Gd.constructObject3?.invoke(classHandle.parentRef.address) ?: return null
    val instanceRef = StableRef.create(LanguageInstance())
    val setInstance = Gd.objectSetInstance
    if (setInstance == null) {
        instanceRef.dispose()
        Gd.objectDestroy?.invoke(objectPtr)
        return null
    }
    setInstance.invoke(objectPtr, classHandle.nameRef.address, instanceRef.asCPointer())
    if (notifyPostinitialize != 0.toUByte()) postInitialize(objectPtr)
    return objectPtr
}

private fun gdLanguageFreeInstance(userdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?) {
    if (instance == null) return
    instance.asStableRef<LanguageInstance>().dispose()
}

private fun gdLanguageRecreateInstance(
    userdata: COpaquePointer?,
    objectPtr: GDExtensionObjectPtr?,
): GDExtensionClassInstancePtr? = StableRef.create(LanguageInstance()).asCPointer()

// --- virtual callbacks ----------------------------------------------------------------

/**
 * A `String`-returning extension virtual is written into `PtrToArg<String>::EncodeT` storage, and
 * `PtrToArg<String>` is `PtrToArgDirect<String>` (core/variant/method_ptrcall.h:172), i.e. the
 * **`String` object itself**, not a pointer to one. The caller declares it as
 * `m_ret ret; ZeroInitializer<m_ret>::initialize(ret);` (core/extension/make_wrappers.py:69-71),
 * and `ZeroInitializer` only touches scalars (core/variant/type_info.h:284-290), so the slot is a
 * live, default-constructed empty `String` (`_cowdata == nullptr`). Constructing in place therefore
 * needs no destructor first, and the engine copies it out with `r_ret = (m_ret)ret;`.
 */
internal fun writeStringSlot(slot: GDExtensionTypePtr?, value: String): Boolean =
    stringConstructInPlace(slot, value)

internal fun writeBoolSlot(slot: GDExtensionTypePtr?, value: Boolean) {
    // `PtrToArg<bool>::EncodeT` is uint8_t — one byte, not an int.
    slot?.reinterpret<UByteVar>()?.pointed?.value = if (value) 1.toUByte() else 0.toUByte()
}

internal fun writeIntSlot(slot: GDExtensionTypePtr?, value: Long) {
    // `int` slots are widened to int64 in the ptrcall ABI.
    slot?.reinterpret<LongVar>()?.pointed?.value = value
}

private fun gdVirtualGetName(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinLanguage.countName()
    writeStringSlot(rRet, languageInstance(instance)?.name ?: LanguageInstance().name)
}

private fun gdVirtualGetType(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinLanguage.countType()
    writeStringSlot(rRet, languageInstance(instance)?.type ?: LanguageInstance().type)
}

private fun gdVirtualGetExtension(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinLanguage.countExtension()
    writeStringSlot(rRet, languageInstance(instance)?.extension ?: LanguageInstance().extension)
}

/** Void virtuals get `r_ret == nullptr` (make_virtuals.py `$CALLPTRRETPASS` → "nullptr"). */
private fun gdVirtualInit(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinLanguage.countInit()
}

private fun gdVirtualFinish(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinLanguage.countFinish()
    KotlinFormatLoaderType.stop()
    RefCountBridge.drainDeferred()
}

/**
 * `_frame` is the language's main-thread tick, and it is the drain point for references the engine adopted
 * but we could not give back inside the call that handed them over — see `RefCountBridge.deferRelease`.
 */
private fun gdVirtualFrame(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinLanguage.countFrame()
    RefCountBridge.drainDeferred()
}

private fun gdVirtualThreadEnter(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinLanguage.countThreadEnter()
}

private fun gdVirtualThreadExit(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinLanguage.countThreadExit()
}

internal fun gdVirtualReturnFalse(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    writeBoolSlot(rRet, false)
}

/**
 * Writes nothing. The engine's caller declares the return as
 * `PtrToArg<m_ret>::EncodeT ret;` inside `GDVIRTUAL0R_REQUIRED`-generated code, and every EncodeT is
 * either a scalar zero-initialized by `ZeroInitializer` or a default-constructed engine object
 * (core/variant/type_info.h:284-290), so leaving the slot untouched yields NIL/0/false/empty — the
 * "no information" answer an unimplemented debug virtual should give. Without a callback at all the
 * same call instead logs "Required virtual method ... must be overridden" (core/object/gdvirtual.gen.h:23).
 */
internal fun gdVirtualNoOp(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
}

private fun callError(
    error: CPointer<GDExtensionCallError>?,
    code: GDExtensionCallErrorType,
    argument: Int = -1,
    expected: Int = -1,
) {
    error?.pointed?.apply {
        this.error = code
        this.argument = argument
        this.expected = expected
    }
}

// --- probe methods, read by the acceptance script -------------------------------------

private fun registerProbeMethods(handle: NativeClassHandle) {
    registerNativeMethod(
        handle,
        "probe_state",
        returnType = GDEXTENSION_VARIANT_TYPE_STRING,
        call = staticCFunction(::gdProbeStateCall),
        ptrcall = staticCFunction(::gdProbeStatePtrCall),
    )
    registerNativeMethod(
        handle,
        "probe_switch_names",
        returnType = GDEXTENSION_VARIANT_TYPE_BOOL,
        call = staticCFunction(::gdProbeSwitchCall),
        ptrcall = staticCFunction(::gdProbeSwitchPtrCall),
    )
    registerNativeMethod(
        handle,
        "probe_duplicate_register",
        returnType = GDEXTENSION_VARIANT_TYPE_INT,
        call = staticCFunction(::gdProbeDuplicateCall),
        ptrcall = staticCFunction(::gdProbeDuplicatePtrCall),
    )
}

private fun gdProbeStateCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    if (argumentCount != 0L) {
        callError(rError, GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS, 0, 0)
        return
    }
    variantWriteString(rReturn, stateOf(instance))
}

private fun gdProbeStatePtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    // A method ptrcall return slot is the same shape as a virtual one: an empty `String` waiting to
    // be constructed into, which is the path already exercised by 50k `hello()` calls in phase 1B.
    writeStringSlot(rReturn, stateOf(instance))
}

private fun stateOf(instance: GDExtensionClassInstancePtr?): String {
    val language = languageInstance(instance)
    if (language == null) KotlinLanguage.countNullInstance()
    return KotlinLanguage.probeState(language)
}

private fun gdProbeSwitchCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    variantWriteBool(rReturn, switchNames(instance))
}

private fun gdProbeSwitchPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    writeBoolSlot(rReturn, switchNames(instance))
}

private fun switchNames(instance: GDExtensionClassInstancePtr?): Boolean {
    val language = languageInstance(instance)
    if (language == null) {
        KotlinLanguage.countNullInstance()
        return false
    }
    language.alternate = !language.alternate
    return language.alternate
}

private fun gdProbeDuplicateCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    variantWriteInt(rReturn, KotlinLanguage.probeDuplicateRegister())
}

private fun gdProbeDuplicatePtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    writeIntSlot(rReturn, KotlinLanguage.probeDuplicateRegister())
}

internal fun registerKotlinLanguage(): Boolean = KotlinLanguage.register()

internal fun unregisterKotlinLanguage() {
    report("language counters: ${KotlinLanguage.probeState(null)}")
    KotlinLanguage.unregister()
}

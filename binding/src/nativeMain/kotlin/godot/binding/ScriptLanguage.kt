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

    /**
     * The text `_debug_get_error` answers with: the last Kotlin body that threw across
     * [godot.binding.userBoundary], set there so the debugger and the log line name one failure.
     *
     * GDScript clears its own `_debug_error` when a `debug()` stop ends
     * ([modules/gdscript/gdscript_editor.cpp:320-334](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_editor.cpp#L320));
     * this language never stops (see [ScriptDebugStack]'s header for why), so the field is a *record* of the
     * most recent failure rather than the reason for a current break, and it is not cleared.
     */
    var lastScriptError: String = ""
        private set

    fun noteScriptError(message: String) {
        withBindingLock { lastScriptError = message }
    }

    /** The locked read of [lastScriptError]: a worker thread may be writing it while the debugger reads it. */
    fun scriptError(): String = withBindingLock { ScriptBreaks.reason ?: lastScriptError }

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
                // Keep the build input as the default editor target. The project can opt into a Godot script tab.
                NativeVirtual("_overrides_external_editor", staticCFunction(::gdVirtualOverridesExternalEditor)),
                // P3-1 — required bool virtuals the editor asks for as soon as a scene with a Kotlin script is opened
                // or a script is inspected (measured: "Required virtual method KotlinScriptLanguage::_supports_documentation
                // must be overridden" in logs/development/editor-workflow-a.log before this). Kotlin sources carry no
                // engine-readable doc pages, function templates or control-flow keyword tables yet, so "no" is honest.
                NativeVirtual("_supports_documentation", staticCFunction(::gdVirtualReturnFalse)),
                NativeVirtual("_can_make_function", staticCFunction(::gdVirtualReturnFalse)),
                NativeVirtual("_is_using_templates", staticCFunction(::gdVirtualReturnFalse)),
                NativeVirtual("_is_control_flow_keyword", staticCFunction(::gdVirtualIsControlFlowKeyword)),
                // P3-3 — the script editor's half of the language: what it asks for while a `.kt` is open. Each is a
                // required virtual (an unregistered one prints "Required virtual method … must be overridden"), and
                // each answer is the honest one for a language whose compiler is the Gradle build: words and
                // delimiters for highlighting and comment toggling, a function finder for "go to method", lexical completion,
                // unavailable semantic lookup, and the code itself back
                // from auto-indent (an empty answer would replace the author's text).
                NativeVirtual("_get_reserved_words", staticCFunction(::gdVirtualReservedWords)),
                // P5-165 — the language's file extension, which the engine collects from every language (with the
                // loaders') when it decides which files are scripts.
                NativeVirtual("_get_recognized_extensions", staticCFunction(::gdVirtualRecognizedExtensions)),
                NativeVirtual("_get_comment_delimiters", staticCFunction(::gdVirtualCommentDelimiters)),
                NativeVirtual("_get_doc_comment_delimiters", staticCFunction(::gdVirtualDocCommentDelimiters)),
                NativeVirtual("_get_string_delimiters", staticCFunction(::gdVirtualStringDelimiters)),
                NativeVirtual("_validate", staticCFunction(::gdVirtualValidate)),
                NativeVirtual("_validate_path", staticCFunction(::gdVirtualEmptyStringReturn)),
                NativeVirtual("_find_function", staticCFunction(::gdVirtualFindFunction)),
                NativeVirtual("_make_function", staticCFunction(::gdVirtualEmptyStringReturn)),
                NativeVirtual("_complete_code", staticCFunction(::gdVirtualCompleteCode)),
                NativeVirtual("_lookup_code", staticCFunction(::gdVirtualLookupCode)),
                NativeVirtual("_auto_indent_code", staticCFunction(::gdVirtualAutoIndent)),
                NativeVirtual("_make_template", staticCFunction(::gdVirtualMakeTemplate)),
                NativeVirtual("_preferred_file_name_casing", staticCFunction(::gdVirtualSnakeCase)),
                NativeVirtual("_get_built_in_templates", staticCFunction(::gdVirtualLeaveContainer)),
                NativeVirtual("_get_public_functions", staticCFunction(::gdVirtualLeaveContainer)),
                NativeVirtual("_get_public_constants", staticCFunction(::gdVirtualLeaveContainer)),
                NativeVirtual("_get_public_annotations", staticCFunction(::gdVirtualLeaveContainer)),
                NativeVirtual("_open_in_external_editor", staticCFunction(::gdVirtualOpenInExternalEditor)),
                NativeVirtual("_add_global_constant", staticCFunction(::gdVirtualLeaveContainer)),
                NativeVirtual("_add_named_global_constant", staticCFunction(::gdVirtualLeaveContainer)),
                NativeVirtual("_remove_named_global_constant", staticCFunction(::gdVirtualLeaveContainer)),
                NativeVirtual("_reload_all_scripts", staticCFunction(::gdVirtualReloadAllScripts)),
                NativeVirtual("_reload_scripts", staticCFunction(::gdVirtualLeaveContainer)),
                NativeVirtual("_reload_tool_script", staticCFunction(::gdVirtualLeaveContainer)),
                // Both halves of the global-class pair are required virtuals, and the editor's filesystem
                // scan asks `_handles_global_class_type` for every registered language as soon as a new
                // script file appears in res:// — measured (logs/spike4-editor-import.log, the first run
                // with scripts/player.kt present). A registered no-op answers "no global class here"
                // without the `Required virtual method … must be overridden` error line.
                // P1-8: the pair now answers for real — a `KotlinScript` file is ours to describe, and a path
                // whose compiled table carries `@GlobalClass` answers its name, base, icon and flags.
                NativeVirtual("_handles_global_class_type", staticCFunction(::gdVirtualHandlesGlobalClassType)),
                NativeVirtual("_get_global_class_name", staticCFunction(::gdVirtualGetGlobalClassName)),
                // B7b — every debug and profiling virtual `ScriptLanguageExtension` declares is REQUIRED
                // (each `EXBIND*` in core/object/script_language_extension.h expands to a `GDVIRTUAL*_REQUIRED`,
                // tools/godot-simulator-source/core/extension/ext_wrappers.gen.h:30-38), so an unregistered one
                // prints "Required virtual method KotlinScriptLanguage::_… must be overridden before calling."
                // (tools/godot-simulator-source/core/object/gdvirtual.gen.h:19-25) the first time the engine asks.
                // Measured before this batch: one such line per `Engine.capture_script_backtraces(true)`.
                NativeVirtual("_debug_get_error", staticCFunction(::gdVirtualDebugGetError)),
                NativeVirtual("_debug_get_stack_level_count", staticCFunction(::gdVirtualDebugStackCount)),
                NativeVirtual("_debug_get_stack_level_line", staticCFunction(::gdVirtualDebugStackLine)),
                NativeVirtual("_debug_get_stack_level_function", staticCFunction(::gdVirtualDebugStackFunction)),
                NativeVirtual("_debug_get_stack_level_source", staticCFunction(::gdVirtualDebugStackSource)),
                NativeVirtual("_debug_get_stack_level_locals", staticCFunction(::gdVirtualDebugStackLocals)),
                NativeVirtual("_debug_get_stack_level_members", staticCFunction(::gdVirtualDebugStackMembers)),
                NativeVirtual("_debug_get_stack_level_instance", staticCFunction(::gdVirtualDebugStackInstance)),
                NativeVirtual("_debug_get_globals", staticCFunction(::gdVirtualDebugGlobals)),
                NativeVirtual("_debug_parse_stack_level_expression", staticCFunction(::gdVirtualDebugParseExpression)),
                NativeVirtual("_debug_get_current_stack_info", staticCFunction(::gdVirtualDebugCurrentStackInfo)),
                NativeVirtual("_profiling_start", staticCFunction(::gdVirtualProfilingStart)),
                NativeVirtual("_profiling_stop", staticCFunction(::gdVirtualProfilingStop)),
                NativeVirtual("_profiling_set_save_native_calls", staticCFunction(::gdVirtualNoOp)),
                NativeVirtual("_profiling_get_accumulated_data", staticCFunction(::gdVirtualProfilingAccumulated)),
                NativeVirtual("_profiling_get_frame_data", staticCFunction(::gdVirtualProfilingFrame)),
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
        CompilerCompletion.stop()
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

/**
 * P1-8 — `bool handles_global_class_type(const String &type)`: true for the resource type our loader reports for a
 * `.kt` file. The editor asks every language with the file's *resource type* before it asks for the class name
 * (editor/file_system/editor_file_system.cpp:2097-2099), so answering for `KotlinScript` only is what keeps another
 * language's files out of this answer.
 */
private fun gdVirtualHandlesGlobalClassType(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    writeBoolSlot(rRet, stringFromSlot(args?.get(0)) == KotlinScriptType.CLASS_NAME)
}

/**
 * P1-8 — `Dictionary _get_global_class_name(const String &path)`. The engine's wrapper reads `name`, `base_type`,
 * `icon_path`, `is_abstract` and `is_tool` out of the answer and treats a dictionary with no `name` as "no global
 * class here" (core/object/script_language_extension.h:756-775).
 *
 * The answer comes from the compiled path registry ([generatedScriptPaths]) and nothing else — the same exact map a
 * load resolves through, so a `.kt` on disk with no table behind it is not a global class either, and the name the
 * editor registers is the name the binary can actually instantiate. The slot is a live default-constructed
 * `Dictionary` (see [fillVariableDictionary]), so leaving it empty is the "no" answer.
 */
private fun gdVirtualGetGlobalClassName(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    val path = stringFromSlot(args?.get(0)) ?: return
    val table = generatedScriptPaths[path] ?: return
    val name = table.globalName ?: return
    fillDictionary(
        rRet,
        listOf(
            "name" to CValue.Text(name),
            "base_type" to CValue.Text(table.baseType),
            "icon_path" to CValue.Text(table.iconPath),
            "is_abstract" to CValue.Flag(false),
            "is_tool" to CValue.Flag(table.isTool),
        ),
    )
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
    CompilerCompletion.stop()
    ScriptProfiler.stop()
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
    CompilerCompletion.tick()
    ScriptProfiler.nextFrame()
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
    // The engine's own announcement that this thread is done with scripts, so it is also the point to release
    // the debug frame stack it was carrying — see ScriptDebugStack.dropThread.
    ScriptDebugStack.dropThread()
}

internal fun gdVirtualReturnFalse(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    writeBoolSlot(rRet, false)
}

/**
 * Writes nothing — and that is only a correct answer for the virtuals whose return slot the engine
 * **constructs** before the call.
 *
 * The codegen declares the slot as `PtrToArg<m_ret>::EncodeT ret;` with no initializer
 * ([core/object/gdvirtual.gen.h:424](file:///Users/brian/projects/MMORPG/godot-kotlin/tools/godot-simulator-source/core/object/gdvirtual.gen.h#L424))
 * and copies it out with `r_ret = (m_ret)ret;`. For an object EncodeT — `Dictionary` for
 * `_get_global_class_name`, `Array` for a `TypedArray<Dictionary>` return
 * ([core/variant/method_ptrcall.h:217-219](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L217),
 * [:402-406](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L402)) — that is a
 * default-constructed empty container, so leaving it alone yields the "no information" answer. For a **scalar**
 * EncodeT it is uninitialised stack memory: the `ZeroInitializer` the wrapper applies
 * ([core/extension/ext_wrappers.gen.h:33](file:///Users/brian/projects/MMORPG/godot-kotlin/tools/godot-simulator-source/core/extension/ext_wrappers.gen.h#L33))
 * initialises the wrapper's own `m_ret`, not this slot. Every scalar-returning virtual below therefore writes
 * its slot explicitly ([writeIntSlot], [writeBoolSlot]) and this callback is registered
 * only for `void` and object returns.
 */
internal fun gdVirtualNoOp(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
}

private fun gdVirtualProfilingStart(
    instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?,
) = ScriptProfiler.start()

private fun gdVirtualProfilingStop(
    instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?,
) = ScriptProfiler.stop()

private fun gdVirtualProfilingAccumulated(
    instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?,
) = writeIntSlot(rRet, ScriptProfiler.write(args, all = true))

private fun gdVirtualProfilingFrame(
    instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?,
) = writeIntSlot(rRet, ScriptProfiler.write(args, all = false))

/**
 * One `int` argument of a virtual, as the ptrcall ABI holds it: `PtrToArg<int32_t>` is
 * `PtrToArgConvert<int32_t, int64_t>`, so the slot is eight bytes
 * ([core/variant/method_ptrcall.h:160](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L160),
 * encoded per argument at
 * [core/object/gdvirtual.gen.h:2296-2299](file:///Users/brian/projects/MMORPG/godot-kotlin/tools/godot-simulator-source/core/object/gdvirtual.gen.h#L2296)).
 */
private fun intArg(args: CPointer<GDExtensionConstTypePtrVar>?, index: Int): Long? =
    args?.get(index.toLong())?.reinterpret<LongVar>()?.pointed?.value

// --- B7b: the debug virtuals ------------------------------------------------------------

/**
 * The eleven `_debug_*` answers, one callback each.
 *
 * They are thin on purpose: every one of them is a *question about the thread that is asking*, and the answers
 * live in [ScriptDebugStack] so that the same stack serves `Engine.capture_script_backtraces`, the error-print
 * path and a debugger stop without a second implementation that could drift. Level 0 is the innermost frame.
 *
 * Each callback counts itself, because "the engine called into Kotlin" is the claim under test and an absence of
 * error lines is not evidence of it — a registered no-op is also silent.
 */
private fun gdVirtualDebugGetError(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    ScriptDebugStack.count("get_error")
    writeStringSlot(rRet, KotlinLanguage.scriptError())
}

private fun gdVirtualDebugStackCount(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    ScriptDebugStack.count("level_count")
    writeIntSlot(rRet, ScriptDebugStack.depth().toLong())
}

private fun gdVirtualDebugStackLine(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    ScriptDebugStack.count("level_line")
    val level = intArg(args, 0) ?: return writeIntSlot(rRet, -1L)
    writeIntSlot(rRet, (ScriptDebugStack.frameAt(level.toInt())?.line ?: -1).toLong())
}

private fun gdVirtualDebugStackFunction(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    ScriptDebugStack.count("level_function")
    val level = intArg(args, 0)
    writeStringSlot(rRet, if (level == null) "" else ScriptDebugStack.frameAt(level.toInt())?.function ?: "")
}

private fun gdVirtualDebugStackSource(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    ScriptDebugStack.count("level_source")
    val level = intArg(args, 0)
    writeStringSlot(rRet, if (level == null) "" else ScriptDebugStack.frameAt(level.toInt())?.source ?: "")
}

private fun gdVirtualDebugStackLocals(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    ScriptDebugStack.count("level_locals")
    val level = intArg(args, 0) ?: 0L
    val frame = ScriptDebugStack.frameAt(level.toInt())
    fillVariableDictionary(rRet, "locals", frame?.locals() ?: emptyList())
}

private fun gdVirtualDebugStackMembers(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    ScriptDebugStack.count("level_members")
    val level = intArg(args, 0) ?: 0L
    val frame = ScriptDebugStack.frameAt(level.toInt())
    fillVariableDictionary(rRet, "members", frame?.members() ?: emptyList())
}

/**
 * `_debug_get_stack_level_instance` answers a null `ScriptInstance *`.
 *
 * `PtrToArg<GDExtensionPtr<T>>::EncodeT` is `T *`
 * ([core/variant/native_ptr.h:104-108](file:///Users/brian/projects/MMORPG/godot/core/variant/native_ptr.h#L104)),
 * so the return slot is eight uninitialised bytes and is written explicitly rather than left to
 * [gdVirtualNoOp]. Both consumers null-check before using it
 * ([core/debugger/remote_debugger.cpp:507](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L507),
 * [:608-611](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L608)), so null costs
 * the "self" row of the variables view and the expression evaluator's base object — nothing dereferences it.
 * Answering a *real* pointer is not available to this side of the boundary: `_instance_create` hands the engine
 * a `GDExtensionScriptInstanceDataPtr` of our own and never sees the `ScriptInstanceExtension` object that wraps
 * it, and a guessed pointer would be read as an `Object *` by `get_owner()`. C# answers null as well
 * ([modules/mono/csharp_script.h:595-607](file:///Users/brian/projects/MMORPG/godot/modules/mono/csharp_script.h#L595)).
 */
private fun gdVirtualDebugStackInstance(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    ScriptDebugStack.count("level_instance")
    rRet?.reinterpret<LongVar>()?.pointed?.value = 0L
}

/**
 * `_debug_get_globals` answers two empty arrays: a Kotlin script has no language-level globals, and the shape is
 * still written so the engine reads an answer rather than the `ret.is_empty()` "no information" branch
 * ([core/object/script_language_extension.h:643-661](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L643)).
 */
private fun gdVirtualDebugGlobals(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    ScriptDebugStack.count("globals")
    fillVariableDictionary(rRet, "globals", emptyList())
}

private fun gdVirtualDebugParseExpression(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    ScriptDebugStack.count("parse_expression")
    val level = intArg(args, 0) ?: 0L
    val expression = stringFromSlot(args?.get(1)) ?: ""
    writeStringSlot(rRet, ScriptDebugStack.frameAt(level.toInt())?.expressionValue(expression) ?: "")
}

/**
 * `_debug_get_current_stack_info` — the one answer `ScriptBacktrace` cannot do without, and the only one that
 * runs on every engine error print.
 *
 * Each element must be a Dictionary holding `file`, `func` and `line`; a missing key drops that frame with an
 * `ERR_CONTINUE` ([core/object/script_language_extension.h:666-684](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L666)).
 * `file` is the `res://` path, because that is what the editor loads to show the frame
 * ([editor/debugger/editor_debugger_node.cpp:187-207](file:///Users/brian/projects/MMORPG/godot/editor/debugger/editor_debugger_node.cpp#L187)).
 */
private fun gdVirtualDebugCurrentStackInfo(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    ScriptDebugStack.count("current_stack_info")
    val depth = ScriptDebugStack.depth()
    val frames = (0 until depth).mapNotNull { level ->
        val frame = ScriptDebugStack.frameAt(level) ?: return@mapNotNull null
        CValue.Entries(
            listOf(
                "file" to CValue.Text(frame.source),
                "func" to CValue.Text(frame.function),
                "line" to CValue.Number(frame.line.toLong()),
            ),
        ) as CValue
    }
    val appended = fillDictionaryArray(rRet, frames)
    if (appended != frames.size) ScriptDebugStack.count("stack_info_short")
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
    registerNativeMethod(
        handle,
        "probe_debug_state",
        returnType = GDEXTENSION_VARIANT_TYPE_STRING,
        call = staticCFunction(::gdProbeDebugCall),
        ptrcall = staticCFunction(::gdProbeDebugPtrCall),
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

/**
 * `KotlinScriptLanguage.probe_debug_state()` — the debug channel's own counters.
 *
 * The driver reads this from GDScript, where the frame stack of the calling thread is necessarily empty, so
 * `depth` is the *negative* half of the evidence: it proves a capture never answers with another thread's or
 * another call's frames. The positive half is the counters — how many times the engine asked each virtual —
 * which survive the error that triggered the capture, plus the backtrace the engine itself printed.
 *
 * `script_error=` carries the text `_debug_get_error` would answer with, appended last because it is the one
 * field that contains spaces. Its engine-side consumer is unreachable from here — only the two debuggers read it,
 * and both read it at a *break* ([core/debugger/local_debugger.cpp:136](file:///Users/brian/projects/MMORPG/godot/core/debugger/local_debugger.cpp#L136),
 * [core/debugger/remote_debugger.cpp:423](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L423)),
 * which needs the language itself to call `ScriptDebugger::debug()`. What is assertable is that a body which threw
 * recorded the throw, and that is what this field is for.
 */
private fun debugProbeState(): String = ScriptDebugStack.probeState() + " script_error=" + KotlinLanguage.scriptError()

private fun gdProbeDebugCall(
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
    variantWriteString(rReturn, debugProbeState())
}

private fun gdProbeDebugPtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    writeStringSlot(rReturn, debugProbeState())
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


// --- P3-3: script-editor virtuals -------------------------------------------------------------------------------

/** Kotlin's hard and soft keywords, plus the modifiers the editor should colour. */
private val kotlinReservedWords = listOf(
    "as", "break", "class", "continue", "do", "else", "false", "for", "fun", "if", "in", "interface", "is", "null",
    "object", "package", "return", "super", "this", "throw", "true", "try", "typealias", "typeof", "val", "var",
    "when", "while", "by", "catch", "constructor", "delegate", "dynamic", "field", "file", "finally", "get", "import",
    "init", "param", "property", "receiver", "set", "setparam", "value", "where", "abstract", "actual", "annotation",
    "companion", "const", "crossinline", "data", "enum", "expect", "external", "final", "infix", "inline", "inner",
    "internal", "lateinit", "noinline", "open", "operator", "out", "override", "private", "protected", "public",
    "reified", "sealed", "suspend", "tailrec", "vararg",
)

private val kotlinControlFlow = setOf(
    "if", "else", "when", "for", "while", "do", "return", "break", "continue", "throw", "try", "catch", "finally",
)

/**
 * Writes [items] into a `PackedStringArray` return slot. The slot is the engine's default-constructed (empty)
 * array — `ZeroInitializer` leaves non-scalars alone — so constructing in place over it releases nothing.
 */
internal fun writePackedStrings(slot: GDExtensionTypePtr?, items: List<String>) {
    if (slot == null) return
    val toType = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY) ?: return
    memScoped {
        val packed = buildPacked(this, GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY, items.map { CValue.Text(it) })
            ?: return
        toType.invoke(slot, packed.pointer)
        packed.destroy()
    }
}

private fun gdVirtualRecognizedExtensions(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) =
    writePackedStrings(rRet, listOf(KotlinFormatLoaderType.SCRIPT_EXTENSION))

private fun gdVirtualReservedWords(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) =
    writePackedStrings(rRet, kotlinReservedWords)

private fun gdVirtualCommentDelimiters(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) =
    writePackedStrings(rRet, listOf("//", "/* */"))

private fun gdVirtualDocCommentDelimiters(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) =
    writePackedStrings(rRet, listOf("/** */"))

private fun gdVirtualStringDelimiters(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) =
    writePackedStrings(rRet, listOf("\"\"\" \"\"\"", "\" \"", "' '"))

private fun gdVirtualIsControlFlowKeyword(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) =
    writeBoolSlot(rRet, stringFromSlot(args?.get(0)) in kotlinControlFlow)

/**
 * `validate` — `{valid: true}`. The compiler for this language is the Gradle build, so the live editor does not
 * re-check a buffer; build errors are shown by the editor plugin's build panel with their `.kt:line`.
 */
private fun gdVirtualValidate(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    fillDictionary(rRet, listOf("valid" to CValue.Flag(true)))
}

private fun gdVirtualEmptyStringReturn(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    stringConstructInPlace(rRet, "")
}

/**
 * `find_function(name, code)` — the 1-based line of `fun name(`, or -1. GDScript answers its token's 1-based
 * `start_line` (modules/gdscript/gdscript_editor.cpp:271-294), and the script editor puts the caret on that index,
 * i.e. the line under the declaration (editor/script/script_text_editor.cpp:429-443).
 */
private fun gdVirtualFindFunction(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    val name = stringFromSlot(args?.get(0))
    val code = stringFromSlot(args?.get(1))
    var found = -1L
    if (name != null && code != null) {
        val pattern = Regex("""\bfun\s+(?:<[^>]*>\s*)?""" + Regex.escape(name) + """\s*\(""")
        code.lineSequence().forEachIndexed { index, line -> if (found < 0 && pattern.containsMatchIn(line)) found = index + 1L }
    }
    writeIntSlot(rRet, found)
}

private const val ERR_UNAVAILABLE_CODE = 2L

internal fun usesBuiltinKotlinEditor(): Boolean =
    godot.api.ProjectSettings.getSetting(
        "godot_kotlin/editor/use_builtin_editor",
        godot.api.OS.getEnvironment("GODOT_KOTLIN_EDITOR_LAUNCHER") == "1",
    ) == true

private fun gdVirtualOverridesExternalEditor(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    writeBoolSlot(rRet, !usesBuiltinKotlinEditor())
}

private fun gdVirtualCompleteCode(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    val code = stringFromSlot(args?.get(0)).orEmpty()
    val path = stringFromSlot(args?.get(1))
    val target = completionTarget(code)
    val inferred = target?.let { CompilerCompletion.typeOf(path, it) }
    val table = target?.takeUnless { it.compilerOnlyCompletion }?.let {
        if (inferred == null || inferred.className == "-") it.memberTable(path?.let { generatedScriptPaths[it] })
        else inferred.memberTable(it)
    }
    val options = if (target == null) emptyList() else {
        val symbols = buildList {
            if (target.receiver == null && !target.compilerOnlyCompletion) kotlinReservedWords.forEach { add(10L to it) }
            table?.completionMethods?.forEach { add(1L to it) }
            table?.signals?.forEach { add(2L to it.name) }
            table?.properties?.forEach { add(4L to it.name) }
            table?.constants?.keys?.forEach { add(5L to it) }
            if (inferred?.usable(target) == true) inferred.members.forEach { add(it.kind to it.name) }
        }
        symbols.asSequence().filter { (_, name) -> name.startsWith(target.prefix) && name != target.prefix }
            .distinctBy { it.second }.sortedBy { it.second }.take(64)
            .map { (kind, name) -> CValue.Entries(buildList {
                add("kind" to CValue.Number(kind))
                add("display" to CValue.Text(name))
                add("insert_text" to CValue.Text(name))
                add("default_value" to CValue.Nil)
                add("location" to CValue.Number(if (kind == 10L) 1024L else 0L))
                target.editRange?.let { edit ->
                    add("text_edit" to CValue.Entries(listOf(
                        "line" to CValue.Number(edit.line.toLong()),
                        "start_column" to CValue.Number(edit.start.toLong()),
                        "end_column" to CValue.Number(edit.end.toLong()),
                    )))
                }
            }) }.toList()
    }
    fillDictionary(rRet, listOf(
        "result" to CValue.Number(0L),
        "options" to CValue.Items(options),
        "force" to CValue.Flag(false),
        "call_hint" to CValue.Text(
            if (inferred?.incompleteIndex == true) "Kotlin completion may be incomplete (source index limit)." else "",
        ),
    ))
}

private fun gdVirtualLookupCode(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    val code = stringFromSlot(args?.get(0)).orEmpty()
    val symbol = stringFromSlot(args?.get(1)).orEmpty()
    val path = stringFromSlot(args?.get(2))
    val location = completionTarget(code, symbol)?.let { target ->
        if (target.compilerLookup == null) {
            // The explicit click may have already resolved a property reference. Consume that
            // cached declaration when the coordinator replays the signal for a project script.
            val exact = completionTarget(code, symbol, qualifiedLookup = true)
            if (exact?.compilerLookup != null) {
                val resolved = CompilerCompletion.typeOf(path, exact, cachedOnly = true)?.location(exact, symbol)
                if (resolved != null) return@let resolved
            }
        }
        val inferred = CompilerCompletion.typeOf(path, target)
        val compiledLocation = if (inferred != null) {
            inferred.location(target, target.compilerLookup?.symbol ?: symbol)
        } else if (target.compilerLookup == null || !CompilerCompletion.canResolveLookup()) {
            target.lookup(path?.let { generatedScriptPaths[it] })
        } else null
        if (compiledLocation != null && (inferred == null || target.compilerLookup == null) &&
            CompilerCompletion.needsExactCompiledLocation(path, compiledLocation)) {
            // Leave the caret in place until the exact CodeEdit lookup can resolve the current declaration.
            completionTarget(code, symbol, qualifiedLookup = true)?.let { CompilerCompletion.typeOf(path, it) }
            null
        } else compiledLocation
    }
    fillDictionary(rRet, buildList {
        add("result" to CValue.Number(if (location == null) ERR_UNAVAILABLE_CODE else 0L))
        // LOOKUP_RESULT_SCRIPT_LOCATION, editor_language.h.
        add("type" to CValue.Number(0L))
        if (location != null) {
            add("script_path" to CValue.Text(location.path))
            add("location" to CValue.Number(location.line.toLong()))
        }
    })
}

/** `auto_indent_code` returns the code it was given: the engine assigns the answer back over the buffer. */
private fun gdVirtualAutoIndent(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    stringConstructInPlace(rRet, stringFromSlot(args?.get(0)) ?: "")
}

/** An object return the engine reads as a pointer: written as null explicitly rather than left to whatever is there. */
private fun gdVirtualNullObject(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    writeIntSlot(rRet, 0L)
}

/** A container return (left as the engine's empty default) or a void virtual (no slot). */
private fun gdVirtualLeaveContainer(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
}

/** P5-16 — `GDExtensionManager` calls this (deferred) after a reload: re-attach what the old library parked. */
private fun gdVirtualReloadAllScripts(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    HotReload.restore()
}

private fun gdVirtualUnavailable(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    writeIntSlot(rRet, ERR_UNAVAILABLE_CODE)
}


/** P3-3 — opens per editor-open call, for the probe's ledger. */
internal var externalOpens = 0L

/**
 * `Error open_in_external_editor(Ref<Script>, int line, int col)` — the line and column arrive 0-based
 * (EditorInterface::edit_script passes `p_line - 1`, editor/editor_interface.cpp:716-718), and the command gets them
 * 1-based, as C#'s does. The file is the build input: `godot_kotlin/build/source_dir` (default
 * `res://../binding/src/scripts/kotlin`) plus the script's file name, falling back to the project copy when that
 * directory does not hold it. The command is the project setting `godot_kotlin/editor/external_command`, an argv
 * with `{file}`/`{line}`/`{col}` placeholders (e.g. `["code", "-g", "{file}:{line}:{col}"]`).
 *
 * P5-138 — three cases, none of which may interrupt the desktop:
 *  * `GODOT_KOTLIN_TEST_OPENER=<file>` (every automated editor run sets it): nothing is launched — not the configured
 *    command, not the system — and `file:line:col` is appended to that file (the argv the command would have got is
 *    in the log line). Before this, a debugger stop, a frame click or an Errors double-click in an automated run with
 *    no command configured called `OS.shellOpen`, and macOS raised a modal "no application to open break_store.kt"
 *    dialog for each one (measured in the 2026-11-06 editor-debug-panel runs);
 *  * a configured command: run with the exact file/line/column; if it cannot be started, a non-modal warning names
 *    the setting (`print_warning` with the editor toast);
 *  * no command: no system default app is asked (a `.kt` usually has none, and the answer is a modal dialog); a
 *    non-modal warning says how to set the command, once per file per session.
 */
private fun gdVirtualOpenInExternalEditor(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    val scriptPtr = args?.get(0)?.reinterpret<COpaquePointerVar>()?.pointed?.value
    val table = scriptClassOf(scriptPtr)
    val projectPath = table?.let { sourcePathOf(it) }
    if (projectPath == null) {
        writeIntSlot(rRet, 2L) // ERR_UNAVAILABLE: an unbound script has no file to open
        return
    }
    val line = (args?.get(1)?.reinterpret<LongVar>()?.pointed?.value ?: 0L) + 1L
    val col = (args?.get(2)?.reinterpret<LongVar>()?.pointed?.value ?: 0L) + 1L
    val file = buildInputPathOf(projectPath)
    val command = (godot.api.ProjectSettings.getSetting("godot_kotlin/editor/external_command", null) as? List<*>)
        ?.map { it.toString() }.orEmpty()
    externalOpens++
    val argv = command.map { it.replace("{file}", file).replace("{line}", line.toString()).replace("{col}", col.toString()) }
    val testOpener = platform.posix.getenv("GODOT_KOTLIN_TEST_OPENER")?.toKString().orEmpty()
    val (result, via) = when {
        testOpener.isNotEmpty() -> {
            appendLine(testOpener, "$file:$line:$col")
            0L to "test-opener command=" + (if (argv.isEmpty()) "none" else argv.joinToString(" "))
        }
        argv.isEmpty() -> {
            noticeOnce(file, "No external editor is configured for Kotlin scripts, so $file:$line was not opened. " +
                "Set the project setting godot_kotlin/editor/external_command to an argv with {file}/{line}/{col}, " +
                "e.g. [\"code\", \"-g\", \"{file}:{line}:{col}\"].")
            0L to "notice"
        }
        // `create_process` forks before it execs, so a missing binary still answers a pid: resolve it first.
        executableOnPath(argv[0]) && godot.api.OS.createProcess(argv[0], argv.drop(1)) > 0L -> 0L to "command"
        else -> {
            noticeOnce(argv[0], "The Kotlin external editor command could not be started: ${argv[0]} " +
                "(project setting godot_kotlin/editor/external_command). $file:$line was not opened.")
            0L to "command-failed"
        }
    }
    report("open_in_external_editor file=$file line=$line col=$col result=$result via=$via")
    writeIntSlot(rRet, result)
}

/** P5-138 — the files/commands a non-modal notice was already shown for in this session. */
private val noticed = HashSet<String>()

/** A non-modal editor warning (Output line and toast), shown once per [key]. */
internal fun noticeOnce(key: String, message: String) {
    if (!withBindingLock { noticed.add(key) }) return
    val print = Gd.printWarning ?: return report(message)
    kotlinx.cinterop.memScoped { print.invoke(message.cstr.ptr, "open_in_external_editor".cstr.ptr, "ScriptLanguage.kt".cstr.ptr, 0, 1u.toUByte()) }
}

/** P5-138 — whether [command] names an executable file, as given (with a `/`) or found on `PATH`. */
internal fun executableOnPath(command: String): Boolean {
    if (command.contains('/')) return platform.posix.access(command, platform.posix.X_OK) == 0
    val path = platform.posix.getenv("PATH")?.toKString().orEmpty()
    return path.split(':').filter { it.isNotEmpty() }.any { platform.posix.access("$it/$command", platform.posix.X_OK) == 0 }
}

/** Appends one line to [path] (the test opener's log). */
private fun appendLine(path: String, line: String) {
    val handle = platform.posix.fopen(path, "a") ?: return
    platform.posix.fputs(line + "\n", handle)
    platform.posix.fclose(handle)
}

/** The file the build compiles for a project path `res://scripts/x.kt`. */
internal fun buildInputPathOf(projectPath: String): String {
    val configured = godot.api.ProjectSettings.getSetting("godot_kotlin/build/source_dir", "")?.toString().orEmpty()
    val dir = if (configured.isNotEmpty()) godot.api.ProjectSettings.globalizePath(configured)
        else godot.api.ProjectSettings.globalizePath("res://") + "../binding/src/scripts/kotlin"
    val candidate = dir.trimEnd('/') + "/" + projectPath.substringAfterLast('/')
    val chosen = if (platform.posix.access(candidate, platform.posix.F_OK) == 0) candidate
        else godot.api.ProjectSettings.globalizePath(projectPath)
    return normalizePath(chosen)
}


// --- matrix 3.1: a new `.kt` from the editor's "New Script" dialog ----------------------------------------------

/** ScriptLanguage::SCRIPT_NAME_CASING_SNAKE_CASE — this project's `.kt` files are snake_case, the class PascalCase. */
private fun gdVirtualSnakeCase(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) =
    writeIntSlot(rRet, 2L)

/** `player_controller` → `PlayerController`. */
internal fun pascalCase(name: String): String =
    name.split('_', '-', ' ').filter { it.isNotEmpty() }.joinToString("") { part -> part.replaceFirstChar { it.uppercase() } }

/**
 * The source a new script starts from. The base is the dialog's "Inherits" field: `Object` is spelled `GodotScript`,
 * the hand-written `Node`/`Node2D`/`RefCounted` come from `godot.scripting`, everything else from the generated
 * `godot.api`, and a quoted script path names that script's class. A Node base gets `_ready` and `_process`.
 */
internal fun kotlinTemplate(className: String, base: String): String {
    val pkg = godot.api.ProjectSettings.getSetting("godot_kotlin/scripts/package", "game")?.toString()?.ifEmpty { "game" } ?: "game"
    val (superName, import) = when {
        base.startsWith("\"") -> {
            val path = base.trim('"')
            (generatedScriptPaths[path]?.name ?: pascalCase(path.substringAfterLast('/').substringBeforeLast('.'))) to null
        }
        base.isEmpty() || base == "Object" -> "GodotScript" to "godot.scripting.GodotScript"
        base in setOf("Node", "Node2D", "RefCounted") -> base to "godot.scripting.$base"
        else -> base to "godot.api.$base"
    }
    val isNode = base == "Node" || base == "Node2D" || classIsParent(base, "Node")
    val body = if (isNode) {
        "    override fun _ready() {\n    }\n\n    override fun _process(delta: Double) {\n    }\n"
    } else ""
    return buildString {
        append("package $pkg\n\n")
        if (import != null) append("import $import\n\n")
        append("class $className : $superName() {\n")
        append(body)
        append("}\n")
    }
}

/** P3 3.1 — `Ref<Script> make_template(template, class_name, base_class_name)`. */
private fun gdVirtualMakeTemplate(instance: GDExtensionClassInstancePtr?, args: CPointer<GDExtensionConstTypePtrVar>?, rRet: GDExtensionTypePtr?) {
    val className = pascalCase(stringFromSlot(args?.get(1)) ?: "NewScript")
    val base = stringFromSlot(args?.get(2)) ?: "Object"
    val scriptClassName = KotlinScriptType.handle?.nameRef?.address ?: return
    val script = Gd.constructObject3?.invoke(scriptClassName) ?: return
    setScriptSource(script, kotlinTemplate(className, base))
    Gd.refSetObject?.invoke(rRet, script)
    RefCountBridge.deferRelease(script)
    report("make_template class=$className base=$base")
}

/** `ClassDB.is_parent_class(class, inherits)` by name — false for a name ClassDB does not know. */
internal fun classIsParent(className: String, ancestor: String): Boolean {
    val singleton = Gd.globalGetSingleton?.invoke(cachedStringName("ClassDB").address) ?: return false
    val bind = Gd.getMethodBind?.invoke(
        cachedStringName("ClassDB").address, cachedStringName("is_parent_class").address, 471820014L,
    ) ?: return false
    val call = Gd.methodBindPtrcall ?: return false
    memScoped {
        val args = allocArray<GDExtensionConstTypePtrVar>(2)
        args[0] = cachedStringName(className).address
        args[1] = cachedStringName(ancestor).address
        val result = alloc<UByteVar>().also { it.value = 0u }
        call.invoke(bind, singleton, args, result.ptr)
        return result.value.toInt() != 0
    }
}

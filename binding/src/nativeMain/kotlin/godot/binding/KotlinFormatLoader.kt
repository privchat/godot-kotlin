@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * M2 spike 4 — disk → `Script` resource in Kotlin, through the scriptable `ResourceFormatLoader`.
 *
 * spike 2/3 attach scripts built in memory. The gate for M2-B was whether a `.kt` file on disk can
 * become a real `Script` resource at all, since 4.8-beta2 no longer exposes
 * `ResourceFormatLoaderExtension` (measured: the class is absent from `extension_api.json`). It does
 * expose `ResourceFormatLoader` itself as an instantiable RefCounted ClassDB class whose C++ virtuals
 * forward to script-callable ones (`core/io/resource_loader.cpp:62-182`), and the object.cpp half of
 * that contract resolves through **this class's own** `get_virtual_func` table:
 * `Object::_gdvirtual_init_method_ptr` calls `_extension->get_virtual2(class_userdata, …)`
 * (`core/object/object.cpp:960-973`) with no fallback to the native parent — so every virtual the
 * engine is expected to ask has to be answered here.
 *
 * GDScript measured the same route first (test-project/scripts/kt_format_loader.gd) and the engine's
 * call order there is what this table implements: `_handles_type`, `_get_recognized_extensions`,
 * `_recognize_path`, `_exists`, `_get_resource_type`, `_recognize_path`, `_load`.
 *
 * `_get_recognized_extensions` was left unanswered here at first, on the reasoning that 4.8 exports no
 * `packed_string_array` new/append proc. P2-7 later built Packed arrays through the engine's own constructor
 * (`writePackedStrings`), and P5-165 measured what the absence cost: `get_recognized_extensions_for_type("")` had no
 * `kt`, so the editor's filesystem listed no `.kt` file at all. It is answered now.
 *
 * `_exists` **is** answered, and the answer is the registry — see [gdVirtualLoaderExists]. The engine default is
 * `FileAccess::exists(p_path)` (resource_loader.cpp:147-153), which is the same question as "is the source in the
 * package"; a release package that carries no `.kt` has to be told that its scripts still exist.
 */
internal class LoaderState {
    /** P2-12 — the engine object this state belongs to, so shutdown can find the instances still alive. */
    var objectPtr: GDExtensionObjectPtr? = null
}

internal object KotlinFormatLoaderType {
    const val CLASS_NAME = "KotlinFormatLoader"
    const val PARENT_NAME = "ResourceFormatLoader"
    const val SCRIPT_EXTENSION = "kt"
    /**
     * The resource type a `.kt` file reports — the concrete class the load produces, as GDScript's loader reports
     * `GDScript` (modules/gdscript/gdscript.cpp, `ResourceFormatLoaderGDScript::get_resource_type`). It used to be the
     * generic `Script`, which was harmless until P1-8: the editor's filesystem scan hands *this* string to every
     * language's `handles_global_class_type` and stops at the first yes
     * (editor/file_system/editor_file_system.cpp:2095-2103), so a language can only claim its own files by its own
     * type name. [gdVirtualLoaderHandlesType] still accepts the generic `Script` hint, so `load(path, "Script")`
     * and `get_recognized_extensions_for_type("Script")` are unchanged.
     */
    const val RESOURCE_TYPE = "KotlinScript"

    var handle: NativeClassHandle? = null
        private set

    private var ownedLoader: GDExtensionObjectPtr? = null

    /** The extension keeps the construction reference; ResourceLoader owns a second reference. */
    fun start(): Boolean {
        if (ownedLoader != null) return true
        // Recorded before the first load: this runs on the thread Godot opened the extension on.
        mainThreadId = threadId()
        val name = handle?.nameRef?.address ?: return false
        val loader = Gd.constructObject3?.invoke(name) ?: return false
        if (!changeResourceLoader("add_resource_format_loader", 2896595483L, loader)) {
            RefCountBridge.release(loader)
            return false
        }
        ownedLoader = loader
        report("automatic Kotlin resource loader started")
        return true
    }

    fun stop() {
        val loader = ownedLoader ?: return
        // Do not destroy an object still in ResourceLoader's array if the method could not be resolved.
        if (!changeResourceLoader("remove_resource_format_loader", 405397102L, loader)) {
            report("ERROR: could not remove the automatic Kotlin resource loader")
            return
        }
        ownedLoader = null
        RefCountBridge.release(loader)
        report("automatic Kotlin resource loader stopped: created=$objectsCreated freed=$objectsFreed")
    }

    private fun changeResourceLoader(method: String, hash: Long, loader: GDExtensionObjectPtr): Boolean {
        val singleton = Gd.globalGetSingleton?.invoke(cachedStringName("ResourceLoader").address) ?: return false
        val bind = Gd.getMethodBind?.invoke(
            cachedStringName("ResourceLoader").address, cachedStringName(method).address, hash,
        ) ?: return false
        val call = Gd.methodBindPtrcall ?: return false
        memScoped {
            // RequiredParam<ResourceFormatLoader> is decoded through its Ref's first Object* member
            // (method_ptrcall.h PtrToArg<RequiredParam<T>>::convert); no Ref is destroyed by this slot.
            val objectSlot = alloc<COpaquePointerVar>().also { it.value = loader }
            val front = alloc<UByteVar>().also { it.value = 1u }
            val args = allocArray<GDExtensionConstTypePtrVar>(2)
            args[0] = objectSlot.ptr
            args[1] = front.ptr
            call.invoke(bind, singleton, args, null)
        }
        return true
    }

    var objectsCreated = 0L
        private set
    var objectsFreed = 0L
        private set
    var recognizePathCalls = 0L
        private set
    var handlesTypeCalls = 0L
        private set
    var getResourceTypeCalls = 0L
        private set
    var loadCalls = 0L
        private set
    var loadScripts = 0L
        private set
    var loadFailures = 0L
        private set

    /** `_exists` calls, split by whether the registry recognized the path. */
    var existsCalls = 0L
        private set
    var existsRegistered = 0L
        private set
    var existsMissing = 0L
        private set

    /** Loads refused because [generatedScriptPaths] has no entry for the path — the stale-deploy case. */
    var loadUnbound = 0L
        private set

    /** The refused paths, so a missing registry entry names itself instead of reading as a generic failure. */
    private val unboundPaths = HashMap<String, Long>()

    fun noteUnbound(path: String) {
        withBindingLock { unboundPaths[path] = (unboundPaths[path] ?: 0L) + 1L }
    }

    /** Read only from [probeState], which holds [BindingLock]; the mutex is not recursive. */
    val unboundReport: String
        get() = unboundPaths.entries.sortedBy { it.key }.joinToString(",") { "${it.key}:${it.value}" }

    /** Loads whose construction reference went onto the deferred-release stack. */
    var deferredLoads = 0L
        private set
    var stringReads = 0L
        private set
    /** `_recognize_path`'s second parameter: how often the engine passes an empty type vs a named one. */
    var typeArgsEmpty = 0L
        private set
    var typeArgsNamed = 0L
        private set
    var lastPath = ""
        private set
    var lastOriginalPath = ""
        private set
    var lastUseSubThreads = -1
        private set
    var lastCacheMode = -1L
        private set

    /**
     * Every counter the loader keeps, in one funnel. `_load` and the other loader virtuals run on a
     * WorkerThreadPool thread (see [noteLoadArguments]), while the main thread reads the same fields through
     * [probeState], so the increments cannot stay plain `Long++`. The region holds no engine call.
     */
    fun count(field: String) {
        withBindingLock {
            when (field) {
                "created" -> objectsCreated++
                "freed" -> objectsFreed++
                "reclaimed" -> objectsReclaimed++
                "recognize_path" -> recognizePathCalls++
                "handles_type" -> handlesTypeCalls++
                "get_resource_type" -> getResourceTypeCalls++
                "load" -> loadCalls++
                "load_script" -> loadScripts++
                "load_fail" -> loadFailures++
                "load_unbound" -> loadUnbound++
                "load_defer" -> deferredLoads++
                "exists" -> existsCalls++
                "exists_registered" -> existsRegistered++
                "exists_missing" -> existsMissing++
                "string_read" -> stringReads++
                "type_empty" -> typeArgsEmpty++
                "type_named" -> typeArgsNamed++
            }
        }
    }

    fun noteLoadArguments(path: String, originalPath: String, useSubThreads: Int, cacheMode: Long) {
        withBindingLock {
            stringReads += 2
            lastPath = path
            lastOriginalPath = originalPath
            lastUseSubThreads = useSubThreads
            lastCacheMode = cacheMode
            // M2-C/#8: which thread the engine asked on. `ResourceLoader` has no per-loader thread-safety gate in
            // 4.8 (`grep is_thread_safe core/io/resource_loader.cpp` answers nothing; the worker only calls
            // `set_current_thread_safe_for_nodes(true)`, :532), so a threaded request can reach `_load` here from a
            // worker. Whether it *does* is what these two counters answer, and the answer decided whether the
            // tables below need a lock: scene/threaded_load.gd measures `load_off=10 load_main=0`, so they do.
            val onMain = threadId() == mainThreadId
            if (onMain) loadOnMain++ else loadOffMain++
            lastThreadIsMain = if (onMain) 1 else 0
        }
    }

    /**
     * `pthread_self()` rendered for comparison. Stringly because `pthread_t` is a `unsigned long` on Linux and
     * Android and a pointer on Darwin, and this has to compile for all three; the value is only ever compared
     * to itself within one process.
     */
    private fun threadId(): String = platform.posix.pthread_self().toString()

    var mainThreadId = ""
        private set
    var loadOnMain = 0L
        private set
    var loadOffMain = 0L
        private set
    var lastThreadIsMain = -1
        private set

    /**
     * The whole snapshot under one acquisition, so a driver reading these numbers off a threaded load sees a set
     * of values that were true at the same instant rather than a torn mix of two threads' increments.
     */
    fun probeState(): String = withBindingLock {
        "created=$objectsCreated freed=$objectsFreed recognize_path=$recognizePathCalls " +
            "handles_type=$handlesTypeCalls get_resource_type=$getResourceTypeCalls load=$loadCalls " +
            "load_scripts=$loadScripts load_fails=$loadFailures load_unbound=$loadUnbound " +
            "unbound_paths=$unboundReport load_defer=$deferredLoads " +
            "exists=$existsCalls exists_registered=$existsRegistered exists_missing=$existsMissing " +
            "string_reads=$stringReads " +
            "type_empty=$typeArgsEmpty type_named=$typeArgsNamed " +
            "load_main=$loadOnMain load_off=$loadOffMain last_main=$lastThreadIsMain " +
            "thread_recorded=${if (mainThreadId.isEmpty()) 0 else 1} " +
            "sub_threads=$lastUseSubThreads cache_mode=$lastCacheMode path=$lastPath " +
            "refcount[${RefCountBridge.stateUnderLock()}]"
    }

    fun register(): Boolean {
        val classHandle = registerNativeClass(
            className = CLASS_NAME,
            parentClass = PARENT_NAME,
            create = staticCFunction(::loaderCreate),
            free = staticCFunction(::loaderFree),
            recreate = staticCFunction(::loaderRecreate),
            virtuals = loaderVirtuals(),
        ) ?: run {
            report("KotlinFormatLoader class registration failed")
            return false
        }
        handle = classHandle
        registerNativeMethod(
            classHandle,
            "probe_state",
            returnType = GDEXTENSION_VARIANT_TYPE_STRING,
            call = staticCFunction(::loaderProbeCall),
            ptrcall = staticCFunction(::loaderProbePtrCall),
        )
        report("KotlinFormatLoader registered (parent $PARENT_NAME)")
        return true
    }

    /**
     * No instance is destroyed here: the loader object is owned by `ResourceLoader`'s loader array once
     * registered, so the driver has to call `remove_resource_format_loader` before the class can go.
     * Unregistering a class with live instances is what ClassDB refuses (see KotlinScript.unregister).
     */
    /**
     * P2-12 — every KotlinFormatLoader object still alive, the extension's own one included. A script may create one
     * and register it with `ResourceLoader` itself (phase1f/g/l do); when that script fails before its own cleanup,
     * `ResourceLoader` still holds the object at shutdown — *after* this extension has unregistered the class — and
     * its last release then runs a destructor ClassDB no longer has, which was a SIGSEGV at exit
     * (logs/qoder-parity/p2-12-leaked-loader-before.log, exit 139).
     */
    private val liveLoaders = LinkedHashSet<LoaderState>()

    /** P2-12 — user loaders taken out of `ResourceLoader` at shutdown. */
    var objectsReclaimed = 0L
        private set

    fun noteCreated(state: LoaderState) = withBindingLock { liveLoaders.add(state) }

    fun noteFreed(state: LoaderState) = withBindingLock { liveLoaders.remove(state) }

    /**
     * Takes every loader user code left registered out of `ResourceLoader` while the class is still registered, so
     * the engine's reference is released here, through a destructor that still exists. Each removal is reported by
     * name — a leak the user caused stays visible — and an object that survives even this (something else still
     * holds it) is reported as the one remaining hazard rather than silently left.
     */
    private fun reclaimUserLoaders() {
        val stranded = withBindingLock { liveLoaders.mapNotNull { it.objectPtr } }
        if (stranded.isEmpty()) return
        for (loader in stranded) {
            val removed = changeResourceLoader("remove_resource_format_loader", 405397102L, loader)
            count("reclaimed")
            report("WARNING: a KotlinFormatLoader created by user code was still registered at shutdown; " +
                "removed it from ResourceLoader before unregistering the class (removed=$removed)")
        }
        val survivors = withBindingLock { liveLoaders.size }
        report("Kotlin resource loaders at shutdown: created=$objectsCreated freed=$objectsFreed reclaimed=$objectsReclaimed")
        if (survivors > 0) {
            report("ERROR: $survivors KotlinFormatLoader object(s) are still referenced after shutdown removal; " +
                "their last release will run after the class is gone")
        }
    }

    fun unregister() {
        stop()
        reclaimUserLoaders()
        handle?.let { unregisterNativeClass(it.className) }
        handle = null
    }
}

private fun loaderVirtuals(): List<NativeVirtual> = listOf(
    NativeVirtual("_recognize_path", staticCFunction(::gdVirtualLoaderRecognizePath)),
    NativeVirtual("_handles_type", staticCFunction(::gdVirtualLoaderHandlesType)),
    NativeVirtual("_exists", staticCFunction(::gdVirtualLoaderExists)),
    NativeVirtual("_get_resource_type", staticCFunction(::gdVirtualLoaderGetResourceType)),
    NativeVirtual("_load", staticCFunction(::gdVirtualLoaderLoad)),
    // P5-165 — `kt`, for every type hint the loader handles (and the empty hint): what
    // `ResourceLoader.get_recognized_extensions_for_type` answers, and what the editor's filesystem scan reads to
    // decide which files it lists. Without it the FileSystem dock and EditorFileSystem skipped every `.kt`.
    NativeVirtual("_get_recognized_extensions", staticCFunction(::gdVirtualLoaderRecognizedExtensions)),
)

private fun loaderCreate(
    userdata: COpaquePointer?,
    notifyPostinitialize: GDExtensionBool,
): GDExtensionObjectPtr? {
    KotlinFormatLoaderType.count("created")
    val state = LoaderState()
    val created = createWithParent(
        parent = KotlinFormatLoaderType.PARENT_NAME,
        className = KotlinFormatLoaderType.CLASS_NAME,
        state = state,
        notifyPostinitialize = notifyPostinitialize,
    )
    if (created != null) {
        state.objectPtr = created
        KotlinFormatLoaderType.noteCreated(state)
    }
    return created
}

/** P5-16 — a loader object that outlived the old library (hot reload) gets a state from the new one. */
private fun loaderRecreate(userdata: COpaquePointer?, objectPtr: GDExtensionObjectPtr?): GDExtensionClassInstancePtr? {
    val state = LoaderState()
    state.objectPtr = objectPtr
    KotlinFormatLoaderType.noteCreated(state)
    return StableRef.create(state).asCPointer()
}

private fun loaderFree(userdata: COpaquePointer?, instance: GDExtensionClassInstancePtr?) {
    if (instance == null) return
    val ref = instance.asStableRef<LoaderState>()
    KotlinFormatLoaderType.noteFreed(ref.get())
    ref.dispose()
    KotlinFormatLoaderType.count("freed")
}

/**
 * `bool _recognize_path(String path, StringName type) const`.
 *
 * Both argument shapes appear here for the first time: `String` is Direct, so `p_args[0]` points at a
 * live engine string and `string_to_utf8_chars` is the only reader; `StringName` is Direct too, so the
 * comparison goes through `stringNameEquals` on the slot itself. The return is `bool` = one byte.
 */
private fun gdVirtualLoaderRecognizePath(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinFormatLoaderType.count("recognize_path")
    val path = stringFromSlot(args?.get(0))
    if (path == null) {
        KotlinFormatLoaderType.count("string_read")
        writeBoolSlot(rRet, false)
        return
    }
    KotlinFormatLoaderType.count("string_read")
    val typeIsEmpty = stringNameEquals(args?.get(1), cachedStringName("").address)
    KotlinFormatLoaderType.count(if (typeIsEmpty) "type_empty" else "type_named")
    writeBoolSlot(rRet, path.endsWith(".${KotlinFormatLoaderType.SCRIPT_EXTENSION}"))
}

/** `bool _handles_type(StringName type) const` — the type the driver hints with, not a path. */
private fun gdVirtualLoaderRecognizedExtensions(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinFormatLoaderType.count("recognized_extensions")
    writePackedStrings(rRet, listOf(KotlinFormatLoaderType.SCRIPT_EXTENSION))
}

private fun gdVirtualLoaderHandlesType(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinFormatLoaderType.count("handles_type")
    val name = args?.get(0)
    val handled = stringNameEquals(name, cachedStringName(KotlinFormatLoaderType.RESOURCE_TYPE).address) ||
        stringNameEquals(name, cachedStringName("Script").address) ||
        stringNameEquals(name, cachedStringName("Resource").address)
    writeBoolSlot(rRet, handled)
}

/**
 * `bool _exists(String path) const` — answered from [generatedScriptPaths], not from the filesystem.
 *
 * Measured before this virtual existed: with no answer, the engine's default is `FileAccess::exists(p_path)`
 * (resource_loader.cpp:147-153), so `ResourceLoader.exists("res://scripts/player.kt")` reported **false** for a
 * deployed copy that had been moved off disk while `load()` of the same path still returned a bound
 * `KotlinScript` — `_load` is reached through `recognize_path` alone (resource_loader.cpp:277-300) and never
 * opens the file. A release package that carries no `.kt` at all is that measurement taken to its end: every
 * script would read as missing while every scene still loads. The registry is what actually answers loads, so
 * the registry is what answers this.
 *
 * Answering at all is what takes the fallback away: `GDVIRTUAL_CALL(_exists, …)` returning true short-circuits
 * the `FileAccess` line, and `get_virtual2` hands out function pointers per (class, name), not per path, so the
 * engine default cannot be kept for the paths the registry misses. The consequence is asserted, not assumed:
 * a `.kt` sitting on disk with no table behind it now reads as **not existing**, which is what its own `_load`
 * already says by refusing with `load_unbound` (see [noteUnbound]). `scene/phase1l.gd` L-d pins both halves.
 */
private fun gdVirtualLoaderExists(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinFormatLoaderType.count("exists")
    val path = stringFromSlot(args?.get(0))
    if (path == null) {
        KotlinFormatLoaderType.count("string_read")
        KotlinFormatLoaderType.count("exists_missing")
        writeBoolSlot(rRet, false)
        return
    }
    KotlinFormatLoaderType.count("string_read")
    val registered = generatedScriptPaths.containsKey(path)
    KotlinFormatLoaderType.count(if (registered) "exists_registered" else "exists_missing")
    writeBoolSlot(rRet, registered)
}

/** `String _get_resource_type(String path) const` — `""` means "not mine". */
private fun gdVirtualLoaderGetResourceType(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinFormatLoaderType.count("get_resource_type")
    val path = stringFromSlot(args?.get(0)) ?: ""
    if (path.isNotEmpty()) KotlinFormatLoaderType.count("string_read")
    // P5-167 — `KotlinScript` only for a `.kt` the generated registry holds a script class for. A `.kt` with no script
    // class in it (helper code beside the scripts, `generic_helpers.kt`) is Kotlin source, not a resource this loader
    // can produce: answering "" is how a loader says so, and since P5-165 lists `.kt` files the editor's first scan
    // otherwise tried to load each one ("Failed loading resource", measured on a fresh clone).
    val script = path.endsWith(".${KotlinFormatLoaderType.SCRIPT_EXTENSION}") && generatedScriptPaths.containsKey(path)
    writeStringSlot(rRet, if (script) KotlinFormatLoaderType.RESOURCE_TYPE else "")
}

/**
 * `Variant _load(String path, String original_path, bool use_sub_threads, int cache_mode)` — the one
 * required virtual, and the only place in the binding so far that has to hand an **object** back.
 *
 * `PtrToArg<Variant>::EncodeT` is `Variant` itself, so the slot is a live default-constructed (NIL)
 * Variant the engine owns; with no `variant_assign` proc in 4.8 the write is the from-type constructor
 * over the top of it, which is the same rule spike 1 established for `String` slots and NIL has no
 * resources to release. `ResourceFormatLoader::load` then reads the result: an INT means an error code
 * and anything else is adopted as a `Ref<Resource>` (resource_loader.cpp:165-182).
 *
 * Ownership, measured in phase 1G: `classdb_construct_object3` hands back refcount 1
 * (`_instantiate_from_gdextension`, core/object/class_db.cpp:530-535 — "Caller expects refcount=1, creation
 * func returns with refcount=1. It's a match."), and the engine's adoption calls `reference()` on top of
 * that, so a load left one reference too many behind: the exit counters read `created=5 freed=3` plus
 * `ERROR: 1 resources still in use at exit`, where the same driver run through a GDScript loader balanced
 * at `created=3 freed=3`. A C++ loader gets away with it because its own `Ref` dies at the end of `_load`,
 * i.e. *after* the caller adopted the Variant; an extension virtual cannot act after it returns, so the
 * construction reference is queued on [RefCountBridge] and given back at the next language `_frame`.
 */
private fun gdVirtualLoaderLoad(
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rRet: GDExtensionTypePtr?,
) {
    KotlinFormatLoaderType.count("load")
    val path = stringFromSlot(args?.get(0)) ?: ""
    val originalPath = stringFromSlot(args?.get(1)) ?: ""
    val useSubThreads = args?.get(2)?.reinterpret<UByteVar>()?.pointed?.value?.toInt() ?: -1
    val cacheMode = args?.get(3)?.reinterpret<LongVar>()?.pointed?.value ?: -1L
    KotlinFormatLoaderType.noteLoadArguments(path, originalPath, useSubThreads, cacheMode)

    // Resolve before constructing. A path with no generated table behind it is the stale-deploy case the
    // spec's build section warns about, and the only honest answer is a failed load: constructing the object
    // anyway handed the engine a `Script` whose instances ran some other class's methods, which looked green.
    val table = generatedScriptPaths[path]
    if (table == null) {
        KotlinFormatLoaderType.count("load_unbound")
        KotlinFormatLoaderType.noteUnbound(path)
        KotlinScriptType.noteBindMiss(path)
        writeVariantError(rRet, FAILED_CODE)
        return
    }
    val scriptClassName = KotlinScriptType.handle?.nameRef?.address
    val script = scriptClassName?.let { Gd.constructObject3?.invoke(it) }
    if (script == null || rRet == null) {
        KotlinFormatLoaderType.count("load_fail")
        writeVariantError(rRet, FAILED_CODE)
        return
    }
    val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_OBJECT)
    if (toVariant == null) {
        KotlinFormatLoaderType.count("load_fail")
        writeVariantError(rRet, FAILED_CODE)
        return
    }
    memScoped {
        val holder = alloc<COpaquePointerVar>()
        holder.value = script
        toVariant.invoke(rRet, holder.ptr)
    }
    bindScriptObject(script, table)
    KotlinScriptType.count("bind_ok")
    RefCountBridge.deferRelease(script)
    KotlinFormatLoaderType.count("load_defer")
    KotlinFormatLoaderType.count("load_script")
}

/** `Error` is an enum, so `FAILED` crosses as an int64 inside an INT Variant (resource_loader.cpp:168). */
private const val FAILED_CODE = -1L

private fun writeVariantError(slot: GDExtensionVariantPtr?, code: Long) {
    if (slot == null) return
    val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_INT) ?: return
    memScoped {
        val value = alloc<LongVar>()
        value.value = code
        toVariant.invoke(slot, value.ptr)
    }
}

private fun loaderProbeCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstVariantPtrVar>?,
    argumentCount: GDExtensionInt,
    rReturn: GDExtensionVariantPtr?,
    rError: CPointer<GDExtensionCallError>?,
) {
    ok(rError)
    variantWriteString(rReturn, KotlinFormatLoaderType.probeState())
}

/**
 * The ptrcall half, required for the same reason as `KotlinScript`'s: a statically typed GDScript caller
 * (`var l: KotlinFormatLoader = …`) reaches `call_with_ptrargs`, and a method registered without a ptrcall
 * faults there instead of falling back to the varcall.
 */
private fun loaderProbePtrCall(
    methodUserdata: COpaquePointer?,
    instance: GDExtensionClassInstancePtr?,
    args: CPointer<GDExtensionConstTypePtrVar>?,
    rReturn: GDExtensionTypePtr?,
) {
    stringConstructInPlace(rReturn, KotlinFormatLoaderType.probeState())
}

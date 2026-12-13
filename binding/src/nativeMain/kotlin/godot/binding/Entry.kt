package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * GDExtension entry point.
 *
 * Signature is `GDExtensionInitializationFunction` (gdextension_interface.h:752) and the symbol name
 * must match `entry_symbol` in godot_kotlin.gdextension.
 */
@OptIn(ExperimentalForeignApi::class)
@CName("game_library_init")
fun gameLibraryInit(
    getProcAddress: GDExtensionInterfaceGetProcAddress?,
    library: GDExtensionClassLibraryPtr,
    initialization: CPointer<GDExtensionInitialization>?,
): GDExtensionBool {
    Gd.boot(getProcAddress, library)
    val record = initialization ?: return 0.toUByte()

    record.pointed.minimum_initialization_level = GDEXTENSION_INITIALIZATION_SCENE
    record.pointed.userdata = null
    record.pointed.initialize = staticCFunction(::onInitialize)
    record.pointed.deinitialize = staticCFunction(::onDeinitialize)

    report("entry ok, godot=${godotVersionString()}")
    return 1.toUByte()
}

/**
 * Every Variant slot this binding carves has to fit the Variant the *loaded-into* engine builds, and only the
 * engine can say which that is: `Variant` is 24 bytes when `real_t` is float and 40 when it is double
 * (core/variant/variant.h:163-167). `Variant` itself is not registered for the size query, but `CaretInfo` is
 * (two `Rect2`s, servers/register_server_types.cpp:167) and flips with `real_t`: 40 bytes or 72.
 *
 * Asked at the scene level, not from the entry function: the library is opened before `register_server_types()`
 * (main/main.cpp:755, versus the `INITIALIZATION_LEVEL_SERVERS` pass at :760 and scene at :793), and an
 * unregistered name answers 0 with a `!native_structs.has` error — which is how the first attempt at this
 * witness, asking for `Vector2` and `Callable`, read as `0` for both: neither is a `GDREGISTER_NATIVE_STRUCT`
 * name, so the witness only asks for names that are.
 *
 * Answers false when the engine is a double-precision build, because then every `VariantSlot` this binding carves
 * is 8 bytes short of the Variant the engine writes into it. Refusing to register is the difference between a
 * readable startup message and silent heap corruption in a build the binding was never tested against.
 */
private fun reportAbiWitness(): Boolean {
    val caretInfo = nativeStructSize("CaretInfo")
    // Only these two answers are shapes this binding has measured. A size query that did not answer (0, or a
    // name ClassDB does not know) must not be rounded down to the single-precision number, because the stride now
    // also spaces a published array the engine walks with its own arithmetic — see [engineVariantLongs].
    val variantBytes = when (caretInfo) {
        72L -> 40L
        40L -> 24L
        else -> 0L
    }
    engineVariantLongs = variantBytes / 8L
    val slotBytes = VARIANT_LONGS * 8L
    report(
        "abi witness: ObjectID=${nativeStructSize("ObjectID")} CaretInfo=$caretInfo " +
            "variant=$variantBytes slot=$slotBytes real_t=${if (caretInfo == 72L) "double" else "float"}"
    )
    if (variantBytes == 0L) {
        report("ERROR: engine did not answer the Variant size query (CaretInfo=$caretInfo) — Kotlin not registered")
        return false
    }
    if (variantBytes > slotBytes) {
        report("ERROR: engine Variant is $variantBytes bytes but this binding's slots hold $slotBytes — Kotlin not registered")
        return false
    }
    return true
}

/** The engine's own `sizeof` for a native struct, or -1 when the proc is missing. */
@OptIn(ExperimentalForeignApi::class)
private fun nativeStructSize(name: String): Long = memScoped {
    val size = Gd.nativeStructSize ?: return@memScoped -1L
    size.invoke(cachedStringName(name).address).toLong()
}

@OptIn(ExperimentalForeignApi::class)
private fun onInitialize(userdata: COpaquePointer?, level: GDExtensionInitializationLevel) {
    when (level) {
        GDEXTENSION_INITIALIZATION_SCENE -> {
            MainThread.record()
            // Built before anything can load: after this the lock exists, so the first worker thread to take a
            // resource load is not also the thread that constructs it.
            BindingLock.warmUp()
            // Nothing above the language registration may run against an engine whose Variant this binding
            // cannot hold, so the witness decides before the first class is registered.
            if (!reportAbiWitness()) return
            NativeHello.register()
            Phase1B.register()
            kotlinLanguageRegistered = registerKotlinLanguage()
            // The script class is registered after the language because `_get_language` and
            // `get_language_func` hand out the language's `Object*`; it must already exist.
            kotlinScriptRegistered = registerKotlinScript()
            // Registered last: its `_load` virtual constructs a `KotlinScript`, so that class has to
            // exist before the loader can hand one back to `ResourceLoader`.
            kotlinFormatLoaderRegistered = KotlinFormatLoaderType.register()
            // Matrix 3.1 — the `.kt` saver behind the editor's "New Script" dialog; added to ResourceSaver in the
            // editor only (a game never saves source).
            kotlinFormatSaverRegistered = KotlinFormatSaverType.register()
            // Legacy ABI probes install/remove their own loaders and explicitly opt out. Normal projects
            // need no bootstrap GDScript. This flag is for the test runner, never required by a game.
            val manualProbe = platform.posix.getenv("GODOT_KOTLIN_MANUAL_LOADER")?.toKString() == "1"
            if (kotlinLanguageRegistered && kotlinScriptRegistered && kotlinFormatLoaderRegistered && !manualProbe) {
                if (!KotlinFormatLoaderType.start()) report("ERROR: automatic Kotlin resource loader startup failed")
                if (kotlinFormatSaverRegistered && godot.api.Engine.isEditorHint()) KotlinFormatSaverType.start()
            }
        }
        GDEXTENSION_INITIALIZATION_EDITOR -> {
            if (kotlinScriptRegistered && godot.api.Engine.isEditorHint() && godot.api.OS.getName() == "macOS") {
                KotlinGitStatus.register()
            }
        }
        else -> Unit
    }
}

/**
 * `ScriptServer` holds the language as a raw pointer, so it has to leave that list before its
 * `Object` is destroyed. Engine-side `ScriptServer::finish_languages()` (main/main.cpp:5317) runs
 * before extension deinitialize (main/main.cpp:5343), so a registered language always sees
 * `_finish` first.
 */
@OptIn(ExperimentalForeignApi::class)
private var kotlinLanguageRegistered = false

@OptIn(ExperimentalForeignApi::class)
private var kotlinScriptRegistered = false

@OptIn(ExperimentalForeignApi::class)
private var kotlinFormatLoaderRegistered = false

@OptIn(ExperimentalForeignApi::class)
private var kotlinFormatSaverRegistered = false

@OptIn(ExperimentalForeignApi::class)
private fun onDeinitialize(userdata: COpaquePointer?, level: GDExtensionInitializationLevel) {
    if (level == GDEXTENSION_INITIALIZATION_EDITOR) KotlinGitStatus.unregister()
    if (level != GDEXTENSION_INITIALIZATION_SCENE) return
    // P5-16 — an editor hot reload deinitializes with the main loop still running; the live script instances are
    // moved into engine metadata first, while their scripts and this language are still registered.
    if (kotlinLanguageRegistered && HotReload.reloading()) HotReload.park()
    // Deferred references first, while every class is still registered: an object whose last reference is
    // one of these is destroyed here, and destroying an instance of a class ClassDB no longer knows about
    // is the failure mode `unregister` exists to avoid.
    RefCountBridge.drainDeferred()
    // Remove the extension-owned loader before unregistering its class (also done earlier in _finish).
    if (kotlinFormatSaverRegistered) KotlinFormatSaverType.unregister()
    kotlinFormatSaverRegistered = false
    if (kotlinFormatLoaderRegistered) KotlinFormatLoaderType.unregister()
    kotlinFormatLoaderRegistered = false
    if (kotlinScriptRegistered) unregisterKotlinScript()
    kotlinScriptRegistered = false
    if (kotlinLanguageRegistered) unregisterKotlinLanguage()
    kotlinLanguageRegistered = false
    Phase1B.unregister()
    NativeHello.unregister()
    releaseSceneMetadata()
}

@OptIn(ExperimentalForeignApi::class)
private fun godotVersionString(): String {
    val read = Gd.getGodotVersion2 ?: return "unknown"
    memScoped {
        val version = alloc<GDExtensionGodotVersion2>()
        read.invoke(version.ptr)
        val text = version.string ?: return "unknown"
        return text.toKString()
    }
}

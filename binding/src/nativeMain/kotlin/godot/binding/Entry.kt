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

@OptIn(ExperimentalForeignApi::class)
private fun onInitialize(userdata: COpaquePointer?, level: GDExtensionInitializationLevel) {
    when (level) {
        GDEXTENSION_INITIALIZATION_SCENE -> {
            // Built before anything can load: after this the lock exists, so the first worker thread to take a
            // resource load is not also the thread that constructs it.
            BindingLock.warmUp()
            NativeHello.register()
            Phase1B.register()
            kotlinLanguageRegistered = registerKotlinLanguage()
            // The script class is registered after the language because `_get_language` and
            // `get_language_func` hand out the language's `Object*`; it must already exist.
            kotlinScriptRegistered = registerKotlinScript()
            // Registered last: its `_load` virtual constructs a `KotlinScript`, so that class has to
            // exist before the loader can hand one back to `ResourceLoader`.
            kotlinFormatLoaderRegistered = KotlinFormatLoaderType.register()
            // Legacy ABI probes install/remove their own loaders and explicitly opt out. Normal projects
            // need no bootstrap GDScript. This flag is for the test runner, never required by a game.
            val manualProbe = platform.posix.getenv("GODOT_KOTLIN_MANUAL_LOADER")?.toKString() == "1"
            if (kotlinLanguageRegistered && kotlinScriptRegistered && kotlinFormatLoaderRegistered && !manualProbe) {
                if (!KotlinFormatLoaderType.start()) report("ERROR: automatic Kotlin resource loader startup failed")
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
private fun onDeinitialize(userdata: COpaquePointer?, level: GDExtensionInitializationLevel) {
    if (level != GDEXTENSION_INITIALIZATION_SCENE) return
    // Deferred references first, while every class is still registered: an object whose last reference is
    // one of these is destroyed here, and destroying an instance of a class ClassDB no longer knows about
    // is the failure mode `unregister` exists to avoid.
    RefCountBridge.drainDeferred()
    // Remove the extension-owned loader before unregistering its class (also done earlier in _finish).
    if (kotlinFormatLoaderRegistered) KotlinFormatLoaderType.unregister()
    kotlinFormatLoaderRegistered = false
    if (kotlinScriptRegistered) unregisterKotlinScript()
    kotlinScriptRegistered = false
    if (kotlinLanguageRegistered) unregisterKotlinLanguage()
    kotlinLanguageRegistered = false
    Phase1B.unregister()
    NativeHello.unregister()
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

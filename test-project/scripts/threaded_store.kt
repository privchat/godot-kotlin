// P5-331 — the Kotlin side of the matrix 6.5 background-loading parity cell. The shared driver threaded_probe.gd
// loads this class exactly where the official .NET reference project loads ThreadedStore.cs.
//
// The generation shapes differ and the driver measures the behaviour, not the shape:
//  * C# emits ResourceLoader as `static partial class` because the dump marks it a singleton
//    (modules/mono/editor/bindings_generator.cpp:2183-2184) and its nested enum as `public enum ThreadLoadStatus : long`
//    (:2259) with the common THREAD_LOAD_ prefix stripped (:1457-1489 _determine_enum_prefix, :1522
//    snake_to_pascal_case) — InvalidResource/InProgress/Failed/Loaded. Kotlin emits `object ResourceLoader :
//    GodotObject()` and a `value class ThreadLoadStatus(val value: Long)` whose companion keeps the dump's own
//    suffixes (engine-resourceloader.kt:21-29). Both answer the same four integers; kotlin_enum compares them.
//  * `load_threaded_request` answers enum::Error, which C# spells `Error` (also `: long`) and Kotlin spells
//    `GodotError(val value: Long)`. `load_threaded_get` answers Resource, which C# spells `Resource` and Kotlin
//    spells `Resource?` behind an explicit `owner: GodotScript` because a RefCounted handout needs a lease
//    (EngineCall.ownedRef). `load_threaded_get_status` answers the nested enum and takes the progress Array.
//  * THE PROGRESS OUT-CHANNEL IS A REAL LANGUAGE DIFFERENCE, measured by kotlin_progress rather than assumed.
//    core/core_bind.cpp:59-71 resizes the caller's Array to 1 and writes r_progress[0]; Godot's Array is a shared
//    mutable reference (core/variant/array.cpp `operator=` only `_ref`s, `resize` mutates `_p->array` in place with
//    no copy-on-write detach), and the C# generator passes the caller's own native handle
//    (bindings_generator.cpp:5001-5003, cs_in_expr `(%1)(%0 ?? new()).NativeValue`, c_arg_in `&%s`), so a C#
//    Godot.Collections.Array observes the write. Kotlin's generated parameter is `List<Any?>`
//    (engine-resourceloader.kt:88-89) and `variantSArg` → `signalArgument` builds a FRESH native Array from it
//    (PackedMarshalling.kt:127-134, SignalArguments.kt `is List<*> -> SArg.Items`); the engine writes into that
//    temporary and the immutable Kotlin list can never see it. So C# reports size=1 and Kotlin size=0.
//    A second, smaller consequence of the same shape: ClassDB::is_default_array_arg compares by IDENTITY
//    (core/object/class_db.cpp:2084-2087, `Array::create_read_only()` sentinel), so Kotlin's `emptyList()` default
//    is not the sentinel and a default-argument call still asks the engine to compute progress.
//
// The engine semantics every cell leans on, read in the locked checkout:
//  * CACHE_MODE_REUSE on an already-cached path never reaches a worker: core/io/resource_loader.cpp:800-810 sets
//    status = THREAD_LOAD_LOADED and progress = 1.0 from ResourceCache and returns the token. CACHE_MODE_IGNORE
//    always spawns one (:845 add_native_task), so it answers a DISTINCT instance.
//  * Collecting erases the user token (:985-996), so afterwards get_status answers THREAD_LOAD_INVALID_RESOURCE
//    (:893-896) and get answers an empty Ref (:941-948). Both are print_verbose, i.e. silent without --verbose.
//  * The scripting get wrapper SWALLOWS the error (core/core_bind.cpp:73-77 takes `Error error` and drops it), so a
//    failed or unrequested collection is a null with no diagnostic from that channel.
//  * Main-thread polling is explicitly supported: get busy-waits (:963-981) and get_status pumps
//    _ensure_load_progress on a repeated same-frame call (:917-927). kotlin_spin/kotlin_sub/kotlin_missing use a
//    bounded synchronous loop instead of engine frames; the worker advances on its own thread.
//  * A missing .tres DOES print, but NOT the line a first reading of _load predicts. The base
//    ResourceFormatLoader::recognize_path matches by EXTENSION (core/io/resource_loader.cpp:62-80), so the text
//    loader claims .tres, :285-288 sets found = true, and the `Resource file not found` branch (:325) is never
//    reached. Measured refusal pair: `Cannot open file '<path>'.` (scene/resources/resource_format_text.cpp:1404)
//    then `Failed loading resource: <path>.` (:317 ERR_FAIL_COND_V_MSG(found, …)). That pair is the one refusal
//    this driver asks for, and its measured line count is pinned in dev.RELEASE_ERROR_LINES.
//
// Every engine-computed expectation is handed IN by the driver from GDScript's own reference file, so no cell
// embeds a formula the two languages could evaluate differently. Nothing prints an absolute path or a project
// name: `user://` roots differ between the two projects.
package test.project

import godot.api.*
import godot.scripting.GodotScript

class ThreadedStore : GodotScript() {
    fun kotlin_state(): String = "script=ThreadedStore"

    private fun ok(error: GodotError): Long = error.value

    private val spinCap = 100000

    /** The four ThreadLoadStatus integers, against the driver's own ClassDB constants. */
    fun kotlin_enum(invalid: Long, progress: Long, failed: Long, loaded: Long): String {
        return "invalid=" + (ResourceLoader.ThreadLoadStatus.INVALID_RESOURCE.value == invalid) +
            " progress=" + (ResourceLoader.ThreadLoadStatus.IN_PROGRESS.value == progress) +
            " failed=" + (ResourceLoader.ThreadLoadStatus.FAILED.value == failed) +
            " loaded=" + (ResourceLoader.ThreadLoadStatus.LOADED.value == loaded)
    }

    /** One request with every default left to the generated signature (typeHint "", subThreads false, REUSE). */
    fun kotlin_request(path: String, err: Long): String {
        val answer = ok(ResourceLoader.loadThreadedRequest(path))
        return "ok=" + (answer == err)
    }

    /** A single status read after the driver polled with engine frames; the typed enum and its integer must agree. */
    fun kotlin_status(path: String, expected: Long): String {
        val status = ResourceLoader.loadThreadedGetStatus(path)
        return "loaded=" + (status == ResourceLoader.ThreadLoadStatus.LOADED) +
            " value=" + (status.value == expected)
    }

    /**
     * The progress out-channel. Kotlin hands the engine a fresh native Array built from an immutable List, so the
     * write cannot come back: size stays 0 and there is no value to read. C# hands its own handle and reads 1.0.
     * This cell is the language difference, printed rather than hidden — see the header.
     */
    fun kotlin_progress(path: String): String {
        val progress = ArrayList<Any?>()
        val status = ResourceLoader.loadThreadedGetStatus(path, progress)
        val size = progress.size.toLong()
        val value = if (size > 0) progress[0].toString() else "<none>"
        return "size=$size value=$value loaded=" + (status == ResourceLoader.ThreadLoadStatus.LOADED)
    }

    /** Collect the token: a non-null Resource whose name is the one the driver saved. */
    fun kotlin_get(path: String, name: String): String {
        val loaded = ResourceLoader.loadThreadedGet(this, path) ?: return "non_null=false name=false"
        val named = loaded.resourceName == name
        loaded.release()
        return "non_null=true name=$named"
    }

    /** After collection the token is gone: status INVALID_RESOURCE and a null get, both silent. */
    fun kotlin_after(path: String, invalid: Long): String {
        val status = ResourceLoader.loadThreadedGetStatus(path)
        val again = ResourceLoader.loadThreadedGet(this, path)
        val nullGet = again == null
        again?.release()
        return "status_invalid=" + (status.value == invalid) + " get_null=$nullGet"
    }

    /** A path that was never requested answers the same pair, without a diagnostic. */
    fun kotlin_unknown(path: String, invalid: Long): String {
        val status = ResourceLoader.loadThreadedGetStatus(path)
        val loaded = ResourceLoader.loadThreadedGet(this, path)
        val nullGet = loaded == null
        loaded?.release()
        return "status_invalid=" + (status.value == invalid) + " get_null=$nullGet"
    }

    /**
     * Synchronous main-thread polling with the default single-worker mode: request, spin until the status leaves
     * IN_PROGRESS, then collect. The cap makes a stuck load a failed assertion instead of a hung process.
     */
    fun kotlin_spin(path: String, err: Long, loaded: Long): String {
        val requested = ok(ResourceLoader.loadThreadedRequest(path))
        var status = ResourceLoader.loadThreadedGetStatus(path)
        var spins = 0
        while (status == ResourceLoader.ThreadLoadStatus.IN_PROGRESS && spins < spinCap) {
            status = ResourceLoader.loadThreadedGetStatus(path)
            spins += 1
        }
        val answer = ResourceLoader.loadThreadedGet(this, path)
        val got = answer != null
        answer?.release()
        return "ok=" + (requested == err) + " loaded=" + (status.value == loaded) + " got=$got"
    }

    /** The explicit four-argument form with use_sub_threads = true, i.e. LOAD_THREAD_DISTRIBUTE. */
    fun kotlin_sub(path: String, err: Long, loaded: Long): String {
        val requested = ok(ResourceLoader.loadThreadedRequest(path, "", true, ResourceLoader.CacheMode.IGNORE))
        var status = ResourceLoader.loadThreadedGetStatus(path)
        var spins = 0
        while (status == ResourceLoader.ThreadLoadStatus.IN_PROGRESS && spins < spinCap) {
            status = ResourceLoader.loadThreadedGetStatus(path)
            spins += 1
        }
        val answer = ResourceLoader.loadThreadedGet(this, path)
        val got = answer != null
        answer?.release()
        return "ok=" + (requested == err) + " loaded=" + (status.value == loaded) + " got=$got"
    }

    /**
     * A path with no file: the request still succeeds (the token is created before any loader runs), the task ends
     * FAILED, and the collection is a null. This is the only cell that asks the engine for a refusal.
     */
    fun kotlin_missing(path: String, err: Long, failed: Long): String {
        val requested = ok(ResourceLoader.loadThreadedRequest(path, "", false, ResourceLoader.CacheMode.IGNORE))
        var status = ResourceLoader.loadThreadedGetStatus(path)
        var spins = 0
        while (status == ResourceLoader.ThreadLoadStatus.IN_PROGRESS && spins < spinCap) {
            status = ResourceLoader.loadThreadedGetStatus(path)
            spins += 1
        }
        val answer = ResourceLoader.loadThreadedGet(this, path)
        val nullGet = answer == null
        answer?.release()
        return "ok=" + (requested == err) + " failed=" + (status.value == failed) + " get_null=$nullGet"
    }

    /**
     * Cache mode against the driver's own cached instance id: IGNORE bypasses ResourceCache and answers a distinct
     * object, REUSE takes the engine's synchronous cached fast path and answers the very same one.
     */
    fun kotlin_cache(path: String, cachedId: Long, cached: Boolean, distinct: Boolean, same: Boolean): String {
        val has = ResourceLoader.hasCached(path)
        val reference = ResourceLoader.getCachedRef(this, path)
        val refSame = reference != null && reference.instanceId == cachedId
        reference?.release()
        val ignoreReq = ok(ResourceLoader.loadThreadedRequest(path, "", false, ResourceLoader.CacheMode.IGNORE))
        var ignoreStatus = ResourceLoader.loadThreadedGetStatus(path)
        var spins = 0
        while (ignoreStatus == ResourceLoader.ThreadLoadStatus.IN_PROGRESS && spins < spinCap) {
            ignoreStatus = ResourceLoader.loadThreadedGetStatus(path)
            spins += 1
        }
        val ignored = ResourceLoader.loadThreadedGet(this, path)
        val bypassed = ignored != null && ignored.instanceId != cachedId
        ignored?.release()
        val reuseReq = ok(ResourceLoader.loadThreadedRequest(path, "", false, ResourceLoader.CacheMode.REUSE))
        var reuseStatus = ResourceLoader.loadThreadedGetStatus(path)
        spins = 0
        while (reuseStatus == ResourceLoader.ThreadLoadStatus.IN_PROGRESS && spins < spinCap) {
            reuseStatus = ResourceLoader.loadThreadedGetStatus(path)
            spins += 1
        }
        val reused = ResourceLoader.loadThreadedGet(this, path)
        val kept = reused != null && reused.instanceId == cachedId
        reused?.release()
        return "cached=" + (has == cached) + " ref=" + refSame +
            " ignore_distinct=" + (bypassed == distinct) + " reuse_same=" + (kept == same) +
            " requests=" + (ignoreReq == 0L && reuseReq == 0L)
    }

    /**
     * A Script resource through the same threaded channel. With CACHE_MODE_IGNORE the Kotlin loader's `_load` is
     * entered on a WorkerThreadPool thread (core/io/resource_loader.cpp:845); the driver separately proves the
     * collected script still dispatches, and desktop:threaded_load measures the thread identity itself.
     */
    fun kotlin_script(path: String): String {
        val requested = ok(ResourceLoader.loadThreadedRequest(path, "", false, ResourceLoader.CacheMode.IGNORE))
        var status = ResourceLoader.loadThreadedGetStatus(path)
        var spins = 0
        while (status == ResourceLoader.ThreadLoadStatus.IN_PROGRESS && spins < spinCap) {
            status = ResourceLoader.loadThreadedGetStatus(path)
            spins += 1
        }
        val loaded = ResourceLoader.loadThreadedGet(this, path)
        val nonNull = loaded != null
        loaded?.release()
        return "non_null=$nonNull requested=" + (requested == 0L) +
            " loaded=" + (status == ResourceLoader.ThreadLoadStatus.LOADED)
    }
}
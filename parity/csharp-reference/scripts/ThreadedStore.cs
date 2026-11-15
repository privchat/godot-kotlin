// C# counterpart of binding/src/scripts/kotlin/threaded_store.kt (P5-331, matrix 6.5 后台加载线程).
//
// The measured C# mechanism, pinned to the locked 4.8-beta2 checkout:
//   * ResourceLoader is `static partial class` because the dump marks it a singleton
//     (modules/mono/editor/bindings_generator.cpp:2183-2184). Its nested enum is emitted as
//     `public enum ThreadLoadStatus : long` (:2259) with the common THREAD_LOAD_ prefix stripped
//     (:1457-1489 _determine_enum_prefix, :1522 snake_to_pascal_case), so the four constants are
//     InvalidResource / InProgress / Failed / Loaded. Error is a global enum, also `: long`.
//     Kotlin answers a `value class ThreadLoadStatus(val value: Long)` and `GodotError(val value: Long)`;
//     both sides compare the same integers, which is what kotlin_enum and every status cell measure.
//   * THE PROGRESS OUT-CHANNEL IS A REAL LANGUAGE DIFFERENCE, measured by kotlin_progress rather than assumed.
//     core/core_bind.cpp:59-71 resizes the caller's Array to 1 and writes r_progress[0]. Godot's Array is a shared
//     mutable reference (core/variant/array.cpp `operator=` only `_ref`s, `resize` mutates `_p->array` in place,
//     no copy-on-write detach), and the generator passes the caller's OWN native handle
//     (bindings_generator.cpp:5001-5003: cs_type Godot.Collections.Array, cs_in_expr
//     `(%1)(%0 ?? new()).NativeValue`, c_arg_in `&%s`), so the write is observable here: size=1, value=1.0.
//     Kotlin's generated parameter is an immutable `List<Any?>` and `variantSArg` builds a FRESH native Array
//     from it (PackedMarshalling.kt:127-134 → SignalArguments.kt `is List<*> -> SArg.Items`), so the engine
//     writes into a temporary the Kotlin list can never see: size=0. This cell is printed, not hidden.
//   * load_threaded_get answers Resource and the scripting wrapper SWALLOWS the error
//     (core/core_bind.cpp:73-77 takes `Error error` and drops it), so a failed or unrequested collection is a
//     null with no diagnostic from that channel. Kotlin's `Resource?` behind an explicit owner lease is the
//     same observable with a different lifetime mechanism (EngineCall.ownedRef).
//   * CACHE_MODE_REUSE on a cached path never reaches a worker (core/io/resource_loader.cpp:800-810 sets
//     THREAD_LOAD_LOADED and progress 1.0 from ResourceCache); CACHE_MODE_IGNORE always spawns one (:845).
//     Collecting erases the user token (:985-996), after which status is INVALID_RESOURCE (:893-896) and get is
//     an empty Ref (:941-948) — both print_verbose, i.e. silent. Main-thread polling is explicitly supported
//     (:917-927 get_status, :963-981 get), so the bounded synchronous loops below are a supported pattern.
//   * A missing .tres DOES print, but NOT the line a first reading of _load predicts: the base
//     ResourceFormatLoader::recognize_path matches by EXTENSION (core/io/resource_loader.cpp:62-80), so the text
//     loader claims .tres, :285-288 sets found = true, and `Resource file not found` (:325) is never reached.
//     Measured pair: `Cannot open file '<path>'.` (scene/resources/resource_format_text.cpp:1404) then
//     `Failed loading resource: <path>.` (:317 ERR_FAIL_COND_V_MSG(found, …)). That is the one refusal this driver
//     asks for; its measured line count is pinned in dev.RELEASE_ERROR_LINES.
// Every engine-computed expectation is handed IN by the shared driver from GDScript's own reference file.
using System.Collections.Generic;
using Godot;
using Godot.Collections;

public partial class ThreadedStore : Node
{
    public string kotlin_state() => "script=ThreadedStore";

    private const int SpinCap = 100000;

    public string kotlin_enum(long invalid, long progress, long failed, long loaded)
    {
        return "invalid=" + KFormat.B((long)ResourceLoader.ThreadLoadStatus.InvalidResource == invalid)
            + " progress=" + KFormat.B((long)ResourceLoader.ThreadLoadStatus.InProgress == progress)
            + " failed=" + KFormat.B((long)ResourceLoader.ThreadLoadStatus.Failed == failed)
            + " loaded=" + KFormat.B((long)ResourceLoader.ThreadLoadStatus.Loaded == loaded);
    }

    public string kotlin_request(string path, long err)
    {
        long answer = (long)ResourceLoader.LoadThreadedRequest(path);
        return "ok=" + KFormat.B(answer == err);
    }

    public string kotlin_status(string path, long expected)
    {
        var status = ResourceLoader.LoadThreadedGetStatus(path);
        return "loaded=" + KFormat.B(status == ResourceLoader.ThreadLoadStatus.Loaded)
            + " value=" + KFormat.B((long)status == expected);
    }

    public string kotlin_progress(string path)
    {
        var progress = new Godot.Collections.Array();
        var status = ResourceLoader.LoadThreadedGetStatus(path, progress);
        long size = progress.Count;
        string value = size > 0 ? KFormat.D((double)progress[0]) : "<none>";
        return "size=" + size + " value=" + value
            + " loaded=" + KFormat.B(status == ResourceLoader.ThreadLoadStatus.Loaded);
    }

    public string kotlin_get(string path, string name)
    {
        var loaded = ResourceLoader.LoadThreadedGet(path);
        if (loaded == null) return "non_null=false name=false";
        bool named = loaded.ResourceName == name;
        loaded.Dispose();
        return "non_null=true name=" + KFormat.B(named);
    }

    public string kotlin_after(string path, long invalid)
    {
        var status = ResourceLoader.LoadThreadedGetStatus(path);
        var again = ResourceLoader.LoadThreadedGet(path);
        bool nullGet = again == null;
        if (again != null) again.Dispose();
        return "status_invalid=" + KFormat.B((long)status == invalid) + " get_null=" + KFormat.B(nullGet);
    }

    public string kotlin_unknown(string path, long invalid)
    {
        var status = ResourceLoader.LoadThreadedGetStatus(path);
        var loaded = ResourceLoader.LoadThreadedGet(path);
        bool nullGet = loaded == null;
        if (loaded != null) loaded.Dispose();
        return "status_invalid=" + KFormat.B((long)status == invalid) + " get_null=" + KFormat.B(nullGet);
    }

    public string kotlin_spin(string path, long err, long loaded)
    {
        long requested = (long)ResourceLoader.LoadThreadedRequest(path);
        var status = ResourceLoader.LoadThreadedGetStatus(path);
        int spins = 0;
        while (status == ResourceLoader.ThreadLoadStatus.InProgress && spins < SpinCap)
        {
            status = ResourceLoader.LoadThreadedGetStatus(path);
            spins += 1;
        }
        var answer = ResourceLoader.LoadThreadedGet(path);
        bool got = answer != null;
        if (answer != null) answer.Dispose();
        return "ok=" + KFormat.B(requested == err) + " loaded=" + KFormat.B((long)status == loaded)
            + " got=" + KFormat.B(got);
    }

    public string kotlin_sub(string path, long err, long loaded)
    {
        long requested = (long)ResourceLoader.LoadThreadedRequest(path, "", true, ResourceLoader.CacheMode.Ignore);
        var status = ResourceLoader.LoadThreadedGetStatus(path);
        int spins = 0;
        while (status == ResourceLoader.ThreadLoadStatus.InProgress && spins < SpinCap)
        {
            status = ResourceLoader.LoadThreadedGetStatus(path);
            spins += 1;
        }
        var answer = ResourceLoader.LoadThreadedGet(path);
        bool got = answer != null;
        if (answer != null) answer.Dispose();
        return "ok=" + KFormat.B(requested == err) + " loaded=" + KFormat.B((long)status == loaded)
            + " got=" + KFormat.B(got);
    }

    public string kotlin_missing(string path, long err, long failed)
    {
        long requested = (long)ResourceLoader.LoadThreadedRequest(path, "", false, ResourceLoader.CacheMode.Ignore);
        var status = ResourceLoader.LoadThreadedGetStatus(path);
        int spins = 0;
        while (status == ResourceLoader.ThreadLoadStatus.InProgress && spins < SpinCap)
        {
            status = ResourceLoader.LoadThreadedGetStatus(path);
            spins += 1;
        }
        var answer = ResourceLoader.LoadThreadedGet(path);
        bool nullGet = answer == null;
        if (answer != null) answer.Dispose();
        return "ok=" + KFormat.B(requested == err) + " failed=" + KFormat.B((long)status == failed)
            + " get_null=" + KFormat.B(nullGet);
    }

    public string kotlin_cache(string path, long cachedId, bool cached, bool distinct, bool same)
    {
        bool has = ResourceLoader.HasCached(path);
        var reference = ResourceLoader.GetCachedRef(path);
        bool refSame = reference != null && (long)reference.GetInstanceId() == cachedId;
        if (reference != null) reference.Dispose();
        long ignoreReq = (long)ResourceLoader.LoadThreadedRequest(path, "", false, ResourceLoader.CacheMode.Ignore);
        var ignoreStatus = ResourceLoader.LoadThreadedGetStatus(path);
        int spins = 0;
        while (ignoreStatus == ResourceLoader.ThreadLoadStatus.InProgress && spins < SpinCap)
        {
            ignoreStatus = ResourceLoader.LoadThreadedGetStatus(path);
            spins += 1;
        }
        var ignored = ResourceLoader.LoadThreadedGet(path);
        bool bypassed = ignored != null && (long)ignored.GetInstanceId() != cachedId;
        if (ignored != null) ignored.Dispose();
        long reuseReq = (long)ResourceLoader.LoadThreadedRequest(path, "", false, ResourceLoader.CacheMode.Reuse);
        var reuseStatus = ResourceLoader.LoadThreadedGetStatus(path);
        spins = 0;
        while (reuseStatus == ResourceLoader.ThreadLoadStatus.InProgress && spins < SpinCap)
        {
            reuseStatus = ResourceLoader.LoadThreadedGetStatus(path);
            spins += 1;
        }
        var reused = ResourceLoader.LoadThreadedGet(path);
        bool kept = reused != null && (long)reused.GetInstanceId() == cachedId;
        if (reused != null) reused.Dispose();
        return "cached=" + KFormat.B(has == cached) + " ref=" + KFormat.B(refSame)
            + " ignore_distinct=" + KFormat.B(bypassed == distinct) + " reuse_same=" + KFormat.B(kept == same)
            + " requests=" + KFormat.B(ignoreReq == 0L && reuseReq == 0L);
    }

    public string kotlin_script(string path)
    {
        long requested = (long)ResourceLoader.LoadThreadedRequest(path, "", false, ResourceLoader.CacheMode.Ignore);
        var status = ResourceLoader.LoadThreadedGetStatus(path);
        int spins = 0;
        while (status == ResourceLoader.ThreadLoadStatus.InProgress && spins < SpinCap)
        {
            status = ResourceLoader.LoadThreadedGetStatus(path);
            spins += 1;
        }
        var loaded = ResourceLoader.LoadThreadedGet(path);
        bool nonNull = loaded != null;
        if (loaded != null) loaded.Dispose();
        return "non_null=" + KFormat.B(nonNull) + " requested=" + KFormat.B(requested == 0L)
            + " loaded=" + KFormat.B(status == ResourceLoader.ThreadLoadStatus.Loaded);
    }
}
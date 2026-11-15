// C# counterpart of binding/src/scripts/kotlin/ref_life_store.kt (P5-325, matrix 6.1 引用责任).
//
// The measured C# mechanism, pinned to the locked 4.8-beta2 checkout:
//   * every RefCounted-derived managed wrapper owns one native reference — bindings_generator.cpp:3899
//     `itype.memory_own = itype.is_ref_counted;` feeds the IntPtr constructor at :2374-2375, which stores it in
//     GodotObject.base.cs:73-76 `_memoryOwn`. runtime_interop.cpp:197-198 says it outright: "The managed instance
//     also counts as a reference."
//   * Dispose() is deterministic, not GC: GodotObject.base.cs:106-110 `Dispose(true); GC.SuppressFinalize(this);`,
//     :135-139 takes the `_memoryOwn` branch into godotsharp_internal_refcounted_disposed, and
//     runtime_interop.cpp:199-201 does `pre_unsafe_unreference(rc); if (rc->unreference()) memdelete(rc);`.
//     GC only enters through the finalizer `~GodotObject() { Dispose(false); }` (base.cs:98-101); when the native
//     count falls to 1 the strong GCHandle is swapped to a weak one and "the managed instance takes responsibility
//     of deleting the owner when GCed" (csharp_script.cpp:1296-1314).
//   * GodotObjectExtensions.cs:55-58 `IsInstanceValid` only tests `NativeInstance != IntPtr.Zero`, and Dispose sets
//     NativePtr to zero (base.cs:145) — so it answers wrapper validity, NOT ObjectDB liveness. The shared driver
//     therefore reads liveness itself with GDScript's is_instance_id_valid, never through either twin.
//
// Language difference this driver records as data rather than asserting: a Kotlin `RefCounted` parameter is a
// borrow (keeping the wrapper does not pin the object), while the C# wrapper handed to the same parameter already
// holds a reference, so the object survives the caller dropping its handle until the managed side is collected.
//
// The explicit hold below is the managed field itself, NOT an extra Reference(). Measured: adding Reference() on
// top made this twin answer count=3 and left the subject alive after Dispose (failures=3), because Dispose returns
// exactly ONE reference — the wrapper's own (runtime_interop.cpp:197-201 for an unscripted RefCounted,
// csharp_script.cpp:1913-1947 for a scripted one) — and base.cs:106-110 then calls GC.SuppressFinalize, so the extra
// manual reference is never returned. Reference()/Unreference() is the balanced manual pair; Dispose() is the
// wrapper-ownership pair. Kotlin's retainFor()/release() is the latter, so that is what this twin mirrors.
using System.Collections.Generic;
using Godot;

public partial class RefLifeStore : Resource
{
    [Export] public string label = "reflife";

    private RefCounted borrowed;
    private RefCounted held;
    private readonly List<RefCounted> edges = new();

    public string kotlin_borrow(RefCounted target)
    {
        borrowed = target;
        return "count=" + target.GetReferenceCount();
    }

    public string kotlin_count(RefCounted target) => "count=" + target.GetReferenceCount();

    public string kotlin_hold(RefCounted target)
    {
        held = target;
        return "count=" + target.GetReferenceCount();
    }

    // The disposal entry point. C# reaches the native unreference through IDisposable; Kotlin through release().
    public string kotlin_dispose()
    {
        if (held == null)
        {
            return "cleared=none";
        }
        held.Dispose();
        held = null;
        borrowed = null;
        return "cleared=true";
    }

    public RefCounted kotlin_make()
    {
        var created = new LabelSettings();
        held = created;
        return created;
    }

    public long kotlin_link(RefCounted target)
    {
        edges.Add(target);
        return edges.Count;
    }

    // Dispose() answers void, so the count is of edges handed back, not of objects observed to die.
    public string kotlin_unlink()
    {
        int died = 0;
        foreach (var edge in edges)
        {
            edge.Dispose();
            died++;
        }
        edges.Clear();
        return "edges_released=" + died;
    }

    public string kotlin_state() => "id=" + GetInstanceId() + " script=RefLifeStore label=" + label;
}
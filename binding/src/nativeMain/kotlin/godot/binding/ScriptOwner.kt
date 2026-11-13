package godot.binding

/**
 * P5-301 — the script instance whose user code is running on this thread.
 *
 * A generated property read *is* a return value: the getter's Variant carries the only reference the engine hands
 * this side, so the read has to take a lease for somebody. An accessor spells that somebody as a parameter
 * (`getShape(owner)`), but property syntax has no place for one — `collider.shape` cannot say who owns the answer.
 * This is the ambient answer, and it is why the 372 reference counted properties the generator refused can now be
 * emitted: the dispatcher mounts the instance before it runs user code, and the generated read takes it from here.
 *
 * Thread-local for the same reason [ScriptProfiler]'s active sample is: the engine dispatches one instance on one
 * thread, and a WorkerThreadPool thread loading a `.kt` must not inherit whichever instance the main thread happens
 * to be running. [withOwner] restores the previous value, so a callback that re-enters user code on the same thread
 * hands the outer frame its own owner back rather than leaving the inner one mounted.
 *
 * Construction is deliberately *not* a mounted context. `KotlinScript.instanceCreate` builds the state inside the
 * `<init>` boundary and calls `noteInstanceCreated` only after the constructor returns, so during construction
 * there is no registered instance for [OwnedRefs.requireOwner] to accept. The boundary clears the owner instead of
 * inheriting an outer one, which makes a construction-time property read a named refusal rather than a lease
 * charged to whichever script happened to create this one.
 */
@kotlin.native.concurrent.ThreadLocal
private var mountedOwner: godot.scripting.GodotScript? = null

internal object ScriptOwner {
    /**
     * The instance whose user code is running. The refusal names the reason rather than answering null: a property
     * read that silently took no reference would hand back a wrapper the engine could free under it.
     */
    fun require(): godot.scripting.GodotScript = mountedOwner
        ?: error("no script instance is running on this thread: a reference counted property read needs an owner")

    /** Mount [owner] for exactly as long as [body] runs; null clears the context. */
    fun <R> withOwner(owner: godot.scripting.GodotScript?, body: () -> R): R {
        val previous = mountedOwner
        mountedOwner = owner
        try {
            return body()
        } finally {
            mountedOwner = previous
        }
    }
}
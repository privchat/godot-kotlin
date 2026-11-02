// The second half of scene/member_probe.gd's swap case (B2 — a handle is an `(object, method)` pair, not a closure).
//
// Why this file exists: `store.kotlin_hello` produces the engine's own `Callable(owner, "kotlin_hello")`, which
// resolves the *name* against whatever script instance the object carries at call time. That is standard Godot
// semantics for the object-plus-method spelling and the reason a stored handle survives `set_script`; the only way
// to tell "resolves by name each call" from "captured the instance it came from" is to put a *different* body under
// the same name and call the old handle. So [MemberStoreB] declares the one method [MemberStore] declares, with a
// body that says which class ran, and nothing else.
//
// The swap case also measures the other edge of the same rule: after `set_script(null)` the name resolves to no
// instance at all, and the answer has to be the engine's ordinary refusal rather than a Kotlin-side guess.
package test.project

import godot.scripting.GodotScript

class MemberStoreB : GodotScript() {
    /** The same name as `MemberStore.kotlin_hello`, answering differently on purpose. */
    fun kotlin_hello(): String {
        return "hello-from-b"
    }

    /**
     * Every script under `res://scripts/` declares this: scene/phase1l.gd mounts each file it finds and reads the
     * class name back out of `kotlin_state`, so a script without it aborts that driver mid-loop and leaves its node
     * alive. The swap case does not need it; the payload enumeration does.
     */
    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName"
    }
}

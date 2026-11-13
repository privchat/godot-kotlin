// X20 (P5-301) — the one context where a reference counted property read cannot be honoured, and must say so.
//
// A property read takes its lease for the script instance that is running, and the engine only knows that instance
// once `_instance_create` has registered it: `KotlinScript.kt` builds the state inside the `<init>` boundary and
// calls `noteInstanceCreated` *after* the constructor returns. So during construction there is no current instance
// to own anything, and `ScriptOwner.require()` refuses by name rather than handing back a wrapper whose reference
// nobody would ever release.
//
// This is a bounded capability, not a defect to work around by reordering registration: an `init` block is outside
// the script subset anyway (script-tables.gradle.kts refuses it), so the construction-time shape a script can
// actually write is a property initializer, which is what this class uses. The refusal is caught and reported
// through `kotlin_state` so the driver can assert the *reason*, and the instance still attaches — a refusal here
// costs one field, not the script.
package test.project

import godot.api.asCollisionShape2D
import godot.scripting.Godot
import godot.scripting.Node2D

class RefcountedCtorStore : Node2D() {
    private val ctorRead: String = readAtConstruction()

    private fun readAtConstruction(): String {
        val collider = Godot.instantiate("CollisionShape2D").asCollisionShape2D()
        val answer = try {
            "read=" + (collider.shape != null)
        } catch (failure: IllegalStateException) {
            "ERROR " + failure.message
        }
        collider.free()
        return answer
    }

    fun kotlin_state(): String = "script=RefcountedCtorStore ctor=" + ctorRead
}
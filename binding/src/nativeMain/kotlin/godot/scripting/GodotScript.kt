package godot.scripting

import godot.binding.NodeAccess
import godot.binding.signalArgumentAt
import kotlin.reflect.KFunction0
import kotlin.reflect.KFunction1
import kotlin.reflect.KFunction2
import kotlin.reflect.KFunction3
import kotlin.reflect.KFunction4

/**
 * The binding-side runtime surface a script class consumes.
 */

/**
 * Marks an exported property. [exactInt64Inspector] opts a writable List<Long?>, List<List<Long?>>, Map<String, Long?>,
 * Map<Long, Long?>, or writable lists and String/Int64-key maps of Int64 rows into exact decimal Inspector editing.
 * String/Int64-keyed nested Int64 dictionaries support the same editor. Rows and nested maps accept null only
 * when their cell type is nullable.
 * Generated enum rows and row maps support either cell nullability. Nullable enum lists and scalar maps also support this editor.
 * [valueRowsInspector] opts writable Boolean or String row lists and String/Int64-keyed row maps into bounded row editing.
 * Boolean and String rows use JSON, and 8-, 16-, and 32-bit integer maps use exact decimal input.
 * String and narrow integer row maps also accept generated engine enum and flag keys, stored as signed Int64. Cells accept null only
 * when declared nullable. Narrow integer cells reject overflow and non-integer Variant types. Nonnullable String row lists
 * retain the packed-string ABI.
 */
@Target(AnnotationTarget.PROPERTY)
annotation class Export(val range: String = "", val exactInt64Inspector: Boolean = false, val valueRowsInspector: Boolean = false)

/** Expose a public scalar val with an explicit getter to Object.get without storage or Inspector registration. */
@Target(AnnotationTarget.PROPERTY)
annotation class GodotRead

/**
 * Publishes the script class under its own name as a global class (P1-8) — the Kotlin spelling of GDScript's
 * `class_name` and C#'s `[GlobalClass]`. The editor's filesystem scan registers it, so it appears in the type
 * pickers and other scripts can name it.
 */
@Target(AnnotationTarget.CLASS)
annotation class GlobalClass

/**
 * The script runs in the editor (P1-9) — GDScript's `@tool`, C#'s `[Tool]`: the editor builds a real instance and
 * calls its lifecycle methods instead of showing a placeholder. Not inherited; each tool script declares it.
 */
@Target(AnnotationTarget.CLASS)
annotation class Tool

/** P1-10 — who may call an `@Rpc` method: `MultiplayerAPI.RPC_MODE_ANY_PEER` / `RPC_MODE_AUTHORITY`. */
enum class RpcMode { ANY_PEER, AUTHORITY }

/** P1-10 — `MultiplayerPeer.TransferMode`. */
enum class TransferMode { UNRELIABLE, UNRELIABLE_ORDERED, RELIABLE }

/**
 * A method peers may call through `rpc()`/`rpc_id()` (P1-10) — GDScript's `@rpc`, C#'s `[Rpc]`. The defaults are the
 * engine's: authority only, reliable, not called locally, channel 0. The generator reads the arguments as written,
 * so they have to be literals.
 */
@Target(AnnotationTarget.FUNCTION)
annotation class Rpc(
    val mode: RpcMode = RpcMode.AUTHORITY,
    val callLocal: Boolean = false,
    val transferMode: TransferMode = TransferMode.RELIABLE,
    val channel: Int = 0,
)

/**
 * P5-36 — an Inspector button that calls this method in the editor: GDScript's `@export_tool_button`, C#'s
 * `[ExportToolButton]`. Only on a [Tool] script, only on a method without parameters; [icon] names an editor icon.
 */
@Target(AnnotationTarget.FUNCTION)
annotation class ExportToolButton(val text: String, val icon: String = "")

/** The `res://` icon a global class shows in the editor (P1-8) — GDScript's `@icon`, C#'s `[Icon]`. */
@Target(AnnotationTarget.CLASS)
annotation class Icon(val path: String)

/**
 * Base class of a script class.
 */
open class GodotScript {
    /** Unique identity of this Kotlin script incarnation, independent of the engine object id. */
    internal val referenceIdentity = Any()
    // Unbound references only. The registration belongs to this incarnation, never the reused node ID.
    private var methodCallbacks: MutableMap<kotlin.reflect.KFunction<*>, Callable>? = null

    internal fun methodCallback(method: kotlin.reflect.KFunction<*>, make: () -> Long): Callable {
        check(godot.api.Thread.isMainThread()) { "Method callbacks require the main thread" }
        godot.binding.OwnedRefs.requireOwner(this)
        val cache = methodCallbacks ?: mutableMapOf<kotlin.reflect.KFunction<*>, Callable>().also { methodCallbacks = it }
        cache[method]?.takeIf { it.isValid() }?.let { return it }
        val id = make()
        check(id > 0L) { "Could not register method callback ${method.name}" }
        return Callable.ofHandout(id).also { cache[method] = it }
    }

    /** The script class name. */
    var scriptName: String = ""
        internal set

    /** The owner's engine object id. */
    var instanceId: Long = 0L
        internal set

    /**
     * Emits the signal that [signal] names on the object this script is attached to, with no arguments.
     *
     * The reference is to the `@Signal` declaration itself, so the arity and every parameter type are checked by
     * the Kotlin compiler before anything reaches the engine. That is the whole of the argument contract here:
     * Godot's `Object::emit_signalp` forwards the emitter's own `p_args`/`p_argcount` to the connection list
     * without consulting the signal's declaration
     * ([core/object/object.cpp:1256-1340](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1256)),
     * so a mis-shaped emission is not caught on the emitting side and nothing downstream can be assumed to
     * agree with it. Declaring the signal and emitting it by reference is where this layer enforces the shape.
     *
     * Four arguments is the ceiling this file spells out; a fifth parameter fails to compile rather than
     * silently truncating. The generator refuses one at the declaration, so the message names the rule.
     *
     * Living on [GodotScript] rather than [Node] is deliberate: `Object::emit_signalp` is an `Object` method, so a
     * script attached to a `Resource` declares and emits signals the same way a node does.
     */
    fun emitSignal(signal: KFunction0<Unit>) = NodeAccess.emitSignal(instanceId, signal.name, emptyList())

    /** [emitSignal] with the one argument declared by [signal]. */
    fun <P1> emitSignal(signal: KFunction1<P1, Unit>, value: P1) =
        NodeAccess.emitSignal(instanceId, signal.name, listOf(signalArgumentAt(value, signal.name, 0)))

    /** [emitSignal] with the two arguments declared by [signal]. */
    fun <P1, P2> emitSignal(signal: KFunction2<P1, P2, Unit>, value1: P1, value2: P2) = NodeAccess.emitSignal(
        instanceId,
        signal.name,
        listOf(signalArgumentAt(value1, signal.name, 0), signalArgumentAt(value2, signal.name, 1)),
    )

    /** [emitSignal] with the three arguments declared by [signal]. */
    fun <P1, P2, P3> emitSignal(signal: KFunction3<P1, P2, P3, Unit>, value1: P1, value2: P2, value3: P3) =
        NodeAccess.emitSignal(
            instanceId,
            signal.name,
            listOf(
                signalArgumentAt(value1, signal.name, 0),
                signalArgumentAt(value2, signal.name, 1),
                signalArgumentAt(value3, signal.name, 2),
            ),
        )

    /** [emitSignal] with the four arguments declared by [signal]. */
    fun <P1, P2, P3, P4> emitSignal(
        signal: KFunction4<P1, P2, P3, P4, Unit>,
        value1: P1,
        value2: P2,
        value3: P3,
        value4: P4,
    ) = NodeAccess.emitSignal(
        instanceId,
        signal.name,
        listOf(
            signalArgumentAt(value1, signal.name, 0),
            signalArgumentAt(value2, signal.name, 1),
            signalArgumentAt(value3, signal.name, 2),
            signalArgumentAt(value4, signal.name, 3),
        ),
    )
}

@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.RefCounted
import kotlinx.cinterop.*

/**
 * One argument of a signal, on the emitting side.
 *
 * A signal argument is **snapshotted**, not borrowed. `Object::emit_signalp` hands each connection the caller's
 * own `const Variant **` array
 * ([core/object/object.cpp:1325-1331](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1325))
 * and that array belongs to the emitting frame, so a handler that stored the argument would hold a pointer into
 * memory the emitter owns. Building each argument into a Variant of its own — which is what
 * [NodeAccess.emitSignal] does — costs one allocation per emission and removes the lifetime question entirely.
 * That is the same reason the container boundary is documented as a snapshot (§5novies), and the same reason an
 * object argument carries its **instance id** and never a pointer: the id is what every wrapper in this binding
 * re-validates on each access, so an object that dies between the emission and the handler's read answers
 * "no longer alive" instead of dereferencing a stale `Object *`.
 *
 * The declared Kotlin parameter type is the compile-time check. `Node.emitSignal` takes a `KFunctionN` reference
 * to the `@Signal` declaration itself, so `@Signal fun damaged(amount: Long)` cannot be handed a `Boolean`
 * without a Kotlin type error; [signalArgument] is the narrow end of that funnel and exists to name the Variant
 * type, not to police it.
 */
internal sealed class SArg {
    class Number(val value: Long) : SArg()
    class Decimal(val value: Double) : SArg()
    class Flag(val value: Boolean) : SArg()

    class Text(val value: String) : SArg()

    /** A live object at the moment of the emission, by id. Whether it is still live when the handler reads it is the handler's question. */
    class Object(val instanceId: Long) : SArg()

    /** The name a refusal message quotes. */
    fun kind(): String = when (this) {
        is Number -> "INT"
        is Decimal -> "FLOAT"
        is Flag -> "BOOL"
        is Text -> "STRING"
        is Object -> "OBJECT"
    }
}

/**
 * The one Kotlin value shape a signal argument may take, or null when [value] has no Variant spelling here.
 *
 * A container, a `Callable`, or any other class reaches null because the signal channel has no writer for it
 * yet, not because the value is illegal Kotlin — the `@Signal` declaration would have had to name the type for
 * a reference to reach this function at all.
 */
internal fun signalArgument(value: Any?): SArg? = when (value) {
    is Long -> SArg.Number(value)
    is Double -> SArg.Decimal(value)
    is Boolean -> SArg.Flag(value)
    is String -> SArg.Text(value)
    is Node2D -> SArg.Object(value.instanceId)
    is Node -> SArg.Object(value.instanceId)
    is RefCounted -> SArg.Object(value.instanceId)
    else -> null
}

/** [signalArgument] with the refusal turned into the message a script sees, and a counted boundary. */
internal fun signalArgumentAt(value: Any?, signal: String, index: Int): SArg =
    signalArgument(value) ?: run {
        KotlinScriptType.count("sig_emit_refused")
        error("signal '$signal' argument $index is not a type this binding can emit")
    }

/**
 * Writes this argument into a fresh slot of [mem], or answers null when it cannot be written.
 *
 * An object argument whose id is no longer alive answers null rather than a NIL slot: the emitter asked to send
 * *this* object, and quietly turning that into `null` would make a use-after-free ordering bug look like a
 * successful emission of a null argument. [NodeAccess.emitSignal] refuses and names the index.
 */
internal fun SArg.build(mem: MemScope): VariantSlot? = when (this) {
    is SArg.Number -> {
        val slot = VariantSlot.uninitialized(mem)
        if (variantWriteInt(slot.pointer, value)) slot else null
    }
    is SArg.Decimal -> {
        val slot = VariantSlot.uninitialized(mem)
        if (variantWriteFloat(slot.pointer, value)) slot else null
    }
    is SArg.Flag -> {
        val slot = VariantSlot.uninitialized(mem)
        if (variantWriteBool(slot.pointer, value)) slot else null
    }
    is SArg.Text -> {
        val slot = VariantSlot.uninitialized(mem)
        if (variantWriteString(slot.pointer, value)) slot else null
    }
    is SArg.Object -> {
        val pointer = NodeAccess.pointerOrNull(instanceId) ?: return null
        val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_OBJECT) ?: return null
        val slot = VariantSlot.uninitialized(mem)
        // `variant_from_type_constructor(OBJECT)` is `VariantTypeConstructor<Object *>::type_from_variant`,
        // i.e. `Variant((Object *)p_from)`. For a `RefCounted`-derived argument that constructor runs
        // `init_ref()` (core/variant/variant.cpp:2541-2549), so the emitted Variant holds its own reference for
        // as long as the engine's copies do; nothing here has to balance it. For a `Node` the constructor is a
        // plain pointer store — the engine's `Variant(Object*)` never refs a plain Object.
        mem.alloc<COpaquePointerVar>().also { it.value = pointer }.let { holder ->
            toVariant.invoke(slot.pointer, holder.ptr)
        }
        slot
    }
}

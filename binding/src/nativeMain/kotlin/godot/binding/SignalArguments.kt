@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.RefCounted
import kotlinx.cinterop.*

/**
 * One argument of a signal, in either direction.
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
 * The receiving side reads the same array the emitter built, and the same rule applies to it: [readSignalArguments]
 * copies every argument out before the handler runs, which is why a connection needs no `endCall` partner like
 * [CallableBridge.borrowArgument] does.
 *
 * The declared Kotlin parameter type is the compile-time check on the emitting half. `GodotScript.emitSignal`
 * takes a `KFunctionN` reference to the `@Signal` declaration itself, so `@Signal fun damaged(amount: Long)`
 * cannot be handed a `Boolean` without a Kotlin type error; [signalArgument] is the narrow end of that funnel and
 * exists to name the Variant type, not to police it. A *connection* has no such reference to check — connecting
 * names a signal by string — so [godot.scripting.SignalArgs]' typed getters are where a handler that asked for the
 * wrong shape finds out.
 */
internal sealed class SArg {
    class Number(val value: Long) : SArg()
    class Decimal(val value: Double) : SArg()
    class Flag(val value: Boolean) : SArg()

    class Text(val value: String) : SArg()

    /** A live object at the moment of the read, by id. A dead one is [Nil] — what the engine's `Variant` turns into. */
    class Object(val instanceId: Long) : SArg()

    object Nil : SArg()

    /** A Variant this layer cannot name as a Kotlin value yet — an ARRAY, a `Vector2`, a `Callable`. */
    class Unsupported(val typeName: String) : SArg()

    /** The name a refusal message quotes, and the word a driver asserts on. */
    fun kind(): String = when (this) {
        is Number -> "INT"
        is Decimal -> "FLOAT"
        is Flag -> "BOOL"
        is Text -> "STRING"
        is Object -> "OBJECT"
        is Nil -> "NIL"
        is Unsupported -> typeName
    }
}

/**
 * The one Kotlin value shape a signal argument may take, or null when [value] has no Variant spelling here.
 *
 * A container, a `Callable`, or any other class reaches null because the signal channel has no writer for it
 * yet, not because the value is illegal Kotlin — the `@Signal` declaration would have had to name the type for
 * a reference to reach this function at all. A `null` argument is `SArg.Nil`: a declared `Node?` parameter that
 * emits nothing emits the engine's NIL, which is what GDScript compares against.
 */
internal fun signalArgument(value: Any?): SArg? = when (value) {
    null -> SArg.Nil
    is Long -> SArg.Number(value)
    is Double -> SArg.Decimal(value)
    is Boolean -> SArg.Flag(value)
    is String -> SArg.Text(value)
    is Node2D -> SArg.Object(value.instanceId)
    is Node -> SArg.Object(value.instanceId)
    is RefCounted -> SArg.Object(value.instanceId)
    else -> null
}

/**
 * [signalArgument] with the refusal turned into the message a script sees, and a counted boundary.
 *
 * [channel] names where the value was meant to go — `signal 'damaged'`, `connection 7`, `callable 3` — because
 * the same snapshot builder serves an emission, a deferred fire and a callable call, and a refusal that says only
 * "argument 0" cannot be attributed.
 */
internal fun signalArgumentAt(value: Any?, channel: String, index: Int): SArg =
    signalArgument(value) ?: run {
        KotlinScriptType.count("sig_emit_refused")
        error("$channel argument $index is not a type this binding can emit")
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
    is SArg.Nil -> {
        val construct = Gd.variantConstruct ?: return null
        val slot = VariantSlot.uninitialized(mem)
        val error = mem.alloc<GDExtensionCallError>()
        // Written first: `variant_construct` only fills the struct on the paths it knows about, and a stack
        // leftover read back as OK would make a failure look like a live NIL.
        error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
        construct.invoke(GDEXTENSION_VARIANT_TYPE_NIL, slot.pointer, null, 0, error.ptr)
        if (error.error == GDEXTENSION_CALL_OK) slot else {
            slot.destroy()
            null
        }
    }
    // Only the receiving side ever builds one, and an argument the binding cannot name has no Variant spelling.
    is SArg.Unsupported -> null
}

/**
 * Every argument the engine delivered into this connection's call, read as a snapshot.
 *
 * `argument_count` is the *emitter's*, not ours: a connection can be made to a signal this binding did not
 * declare, and GDScript does not check an `emit_signal` arity against the declaration — `emit_signalp` goes
 * straight to the connection list (object.cpp:1256). So this reads what is there. A shape with no Kotlin value
 * becomes [SArg.Unsupported] rather than an error, because the handler may never touch that index; the refusal
 * belongs to [godot.scripting.SignalArgs], where a typed getter is asked for it.
 */
internal fun readSignalArguments(args: CPointer<GDExtensionConstVariantPtrVar>?, count: Long): List<SArg> {
    if (args == null || count <= 0L) return emptyList()
    val out = ArrayList<SArg>(count.toInt())
    for (index in 0L until count) {
        val value = readSignalArgument(args[index])
        // A refusal counts as a read the way `arg_reads` does: the engine handed the value over, this layer is
        // the one that could not name it.
        if (value !is SArg.Unsupported) KotlinScriptType.count("sig_reads")
        out.add(value)
    }
    return out
}

/** One Variant of an emission, or [SArg.Unsupported] when this layer has no reader for its type. */
private fun readSignalArgument(value: GDExtensionConstVariantPtr?): SArg {
    if (value == null) return SArg.Nil
    val type = variantTypeOf(value) ?: return SArg.Unsupported("UNKNOWN")
    val fromVariant = Gd.variantToTypeConstructor?.invoke(type)
    return when (type) {
        GDEXTENSION_VARIANT_TYPE_INT -> {
            if (fromVariant == null) SArg.Unsupported("INT") else memScoped {
                val out = alloc<LongVar>()
                fromVariant.invoke(out.ptr, value)
                SArg.Number(out.value)
            }
        }
        GDEXTENSION_VARIANT_TYPE_FLOAT -> {
            if (fromVariant == null) SArg.Unsupported("FLOAT") else memScoped {
                val out = alloc<DoubleVar>()
                fromVariant.invoke(out.ptr, value)
                SArg.Decimal(out.value)
            }
        }
        GDEXTENSION_VARIANT_TYPE_BOOL -> {
            if (fromVariant == null) SArg.Unsupported("BOOL") else memScoped {
                val out = alloc<UByteVar>()
                fromVariant.invoke(out.ptr, value)
                SArg.Flag(out.value.toInt() != 0)
            }
        }
        // STRING_NAME is normalised to text here because a script has no `StringName` to declare and no getter to
        // ask for one with — the same reason [ScriptCallFrame.stringArg] accepts both spellings.
        GDEXTENSION_VARIANT_TYPE_STRING, GDEXTENSION_VARIANT_TYPE_STRING_NAME ->
            variantText(value)?.let { SArg.Text(it) } ?: SArg.Unsupported("STRING")
        GDEXTENSION_VARIANT_TYPE_OBJECT ->
            // The id-only read, for the reason [ScriptCallFrame.objectArgId] states: 4.8 clears nothing from
            // `ObjData` when an object dies, so the pointer form would dereference a freed object on its way to an
            // id. An argument whose object is gone arrives as NIL — the value the emitter conceptually holds — and
            // is counted as `obj_gone`, which keeps "the emitter dropped it" distinguishable from "it was never an
            // object".
            liveObjectId(value)?.let { SArg.Object(it) } ?: SArg.Nil
        GDEXTENSION_VARIANT_TYPE_NIL -> SArg.Nil
        else -> SArg.Unsupported(variantChannelName(type))
    }
}

/**
 * The name a refusal message quotes for a type this channel cannot read.
 *
 * 4.8 exports `variant_get_type_name`, but a full engine-enum-to-text table would be a second copy of
 * [godot.gdext.GDExtensionVariantType] to maintain; only the shapes a signal can plausibly carry are spelled
 * out, and everything else is `TYPE_<n>` — still a stable assertion target for a driver.
 */
private fun variantChannelName(type: GDExtensionVariantType): String = when (type) {
    GDEXTENSION_VARIANT_TYPE_ARRAY -> "ARRAY"
    GDEXTENSION_VARIANT_TYPE_DICTIONARY -> "DICTIONARY"
    GDEXTENSION_VARIANT_TYPE_CALLABLE -> "CALLABLE"
    GDEXTENSION_VARIANT_TYPE_VECTOR2 -> "VECTOR2"
    GDEXTENSION_VARIANT_TYPE_VECTOR3 -> "VECTOR3"
    else -> "TYPE_OTHER"
}

/** Wraps one snapshot as the typed wrapper a handler asked for, or null when it is not that class. */
internal fun SArg.unwrapNode(): Node? = when (this) {
    is SArg.Object -> if (NodeAccess.isNode(instanceId)) Node().also { it.instanceId = instanceId } else null
    else -> null
}

internal fun SArg.unwrapNode2D(): Node2D? = when (this) {
    is SArg.Object -> if (NodeAccess.isNode2D(instanceId)) Node2D().also { it.instanceId = instanceId } else null
    else -> null
}

internal fun SArg.unwrapRefCounted(): RefCounted? = when (this) {
    is SArg.Object -> if (NodeAccess.isRefCounted(instanceId)) RefCounted.wrap(instanceId) else null
    else -> null
}

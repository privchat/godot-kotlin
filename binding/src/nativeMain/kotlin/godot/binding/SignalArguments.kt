@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.Callable
import godot.scripting.GodotObject
import godot.scripting.Node
import godot.scripting.Node2D
import godot.scripting.RefCounted
import godot.scripting.StringName
import kotlinx.cinterop.*

internal fun checkedIntegerSArg(value: Long, min: Long, max: Long, argument: String, width: String): SArg {
    require(value in min..max) { "$argument must fit $width" }
    return SArg.Number(value)
}

// Preserve native rounding and explicit infinities, but reject a finite input that would become infinity.
internal fun checkedFloat32SArg(value: Double, argument: String): SArg {
    require(!value.isFinite() || value.toFloat().isFinite()) { "$argument must fit float32" }
    return SArg.Decimal(value)
}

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
 * copies every argument out before the handler runs — a container into Kotlin-owned [CValue]s, an object into an id.
 * **One shape is the exception**: a `Callable` argument is a pointer to the emitter's Variant, so [SArg.CallableArg]
 * holds a *ticket* into [CallableBridge]'s incoming table and that ticket expires with the handler call, exactly as
 * a method parameter's borrow expires with its frame. [SignalSnapshot.borrowIds] is what [CallableBridge.dispatchArgs]
 * hands back to [CallableBridge.endCall].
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

    /**
     * An engine `StringName`, in either direction.
     *
     * On the write side this is the one name shape a script can *declare* and still reach the engine's name table:
     * [godot.scripting.StringName] holds the text and this class is what turns it back into a
     * `TYPE_STRING_NAME` Variant, so a `@Signal fun renamed(what: StringName)` emits what a GDScript listener
     * typed as `StringName` expects. On the read side it is the mirror of [variantText]'s tolerance in reverse:
     * `&"player"` and `"player"` are the same contents but different Variants, and a handler that asks `kind()`
     * deserves to see which one the emitter wrote.
     */
    class Name(val value: String) : SArg()

    /** A live object at the moment of the read, by id. A dead one is [Nil] — what the engine's `Variant` turns into. */
    class Object(val instanceId: Long) : SArg()

    /**
     * An `Array` whose every element this layer could read — scalars, objects by id, or a mixture.
     *
     * The elements are [CValue]s because that is the model the container boundary already uses for them, and the
     * rules a handler applies to them are [ContainerRules] — the same functions a `List<Long>` parameter runs, which
     * is what makes "the element rule is the parameter rule applied elementwise" true on this channel too.
     */
    class Items(
        val values: List<CValue>,
        val elementBuiltin: Long = 0,
        val packedType: GDExtensionVariantType? = null,
        val elementClass: String = "",
        val elementScriptId: Long = 0L,
    ) : SArg()

    /**
     * A `Dictionary` snapshot. Signals and script parameters keep their text-keyed contract.
     * Generated typed Dictionary accessors can additionally carry their declared key and value types.
     */
    class Entries(
        val values: List<Pair<CValue, CValue>>,
        val keyBuiltin: Long = 0,
        val valueBuiltin: Long = 0,
        val rejectDuplicateKeys: Boolean = false,
        val classes: DictionaryClasses = DictionaryClasses.EMPTY,
    ) : SArg()

    /**
     * A `Callable`, in whichever state the wrapper is in.
     *
     * On the receiving side this is always a **borrow**: the emission's argument array outlives only the handler
     * call, so [SignalSnapshot] carries the ids [readSignalArguments] registered and [CallableBridge.dispatchArgs]
     * ends them when the handler returns. A handler that wants it longer calls
     * [godot.scripting.Callable.retainFor], which is the same rule a `Callable` method parameter follows.
     */
    class CallableArg(val value: Callable) : SArg()

    /** Generated calls use this for a default or cleared callback. Godot expects CALLABLE even when it is empty. */
    object EmptyCallable : SArg()

    /** Matrix 1.13 (P5-95) — an engine `Signal` value (object + name), in either direction; no lifetime of its own. */
    class SignalValue(val value: godot.scripting.GodotSignal) : SArg()

    object Nil : SArg()

    /** A Variant this layer cannot name as a Kotlin value — a `Vector2`, a nested array, an array holding a dead object. */
    class Unsupported(val typeName: String) : SArg()

    /** P2-7 — a Packed array argument being written (generated engine calls only); see PackedMarshalling.kt. */
    class Packed(val packedType: GDExtensionVariantType, val items: List<CValue>) : SArg()

    /** P2-15 — an `RID`, as its id, in either direction. */
    class Rid(val id: Long) : SArg()

    /** P2-7 — a `NodePath`, as its text, in either direction. */
    class Path(val path: String) : SArg()

    /** P2-1 — one math struct, by kind and components; read and written through the shared codec. */
    class Math(val mathKind: MathKind, val components: DoubleArray) : SArg()

    /** The name a refusal message quotes, and the word a driver asserts on. */
    fun kind(): String = when (this) {
        is Number -> "INT"
        is Decimal -> "FLOAT"
        is Flag -> "BOOL"
        is Text -> "STRING"
        is Name -> "STRING_NAME"
        is Object -> "OBJECT"
        is Items -> "ARRAY"
        is Entries -> "DICTIONARY"
        is CallableArg, EmptyCallable -> "CALLABLE"
        is SignalValue -> "SIGNAL"
        is Nil -> "NIL"
        is Math -> mathKind.label
        is Packed -> "PACKED_ARRAY"
        is Path -> "NODE_PATH"
        is Rid -> "RID"
        is Unsupported -> typeName
    }
}

/**
 * One emission, read.
 *
 * [values] is the snapshot a handler reads and may keep; [borrowIds] is the bookkeeping behind any CALLABLE
 * argument in it, and those are valid only until the handler returns. The pair exists because the two halves have
 * different lifetimes: reading an array gives Kotlin-owned values (ids, numbers, text), while a callable argument
 * is a pointer into the emitter's array.
 */
internal class SignalSnapshot(val values: List<SArg>, val borrowIds: List<Long>) {
    companion object {
        val empty = SignalSnapshot(emptyList(), emptyList())
    }
}

/**
 * The one Kotlin value shape a signal argument may take, or null when [value] has no Variant spelling here.
 *
 * A nested container reaches null because the element rules stop one level down, and an element this channel
 * cannot name refuses the whole container rather than dropping that element — the same all-or-nothing rule a
 * declared parameter follows. Note that no *declaration* ever reaches these two branches: the generator refuses a
 * `@Signal` parameter whose type is a container or a `Callable`, so a container gets here only through the dynamic
 * vararg entries ([godot.scripting.Callable.callWith], [godot.scripting.Godot.callConnectionArgs]), where there is no declaration
 * to check and the Kotlin value's own type is all there is.
 *
 * A `null` argument is `SArg.Nil`: a declared `Node?` parameter that emits nothing emits the engine's NIL, which is
 * what GDScript compares against.
 */
internal fun signalArgument(value: Any?): SArg? = when (value) {
    null -> SArg.Nil
    is Long -> SArg.Number(value)
    is Double -> SArg.Decimal(value)
    // P5-79 — Kotlin's narrow numerics (P5-30/P5-45 boundary types) widen to the engine's INT/FLOAT here too, so an
    // `emitSignal`/`callWith`/`bind`/`callDeferred` argument written as `3` or `1.5f` is not refused for its width.
    is Int -> SArg.Number(value.toLong())
    is Short -> SArg.Number(value.toLong())
    is Byte -> SArg.Number(value.toLong())
    is Float -> SArg.Decimal(value.toDouble())
    // P5-86 — unsigned values; a ULong above Long.MAX has no INT spelling and is refused like any unwritable value.
    is UInt -> SArg.Number(value.toLong())
    is UShort -> SArg.Number(value.toLong())
    is UByte -> SArg.Number(value.toLong())
    is ULong -> if (value <= Long.MAX_VALUE.toULong()) SArg.Number(value.toLong()) else null
    is Boolean -> SArg.Flag(value)
    is String -> SArg.Text(value)
    is godot.scripting.NodePath -> SArg.Path(value.path)
    is godot.scripting.RID -> SArg.Rid(value.id)
    is godot.scripting.Vector2, is godot.scripting.Vector2i, is godot.scripting.Vector3, is godot.scripting.Rect2,
    is godot.scripting.Color, is godot.scripting.Vector3i, is godot.scripting.Vector4, is godot.scripting.Vector4i, is godot.scripting.Rect2i, is godot.scripting.Quaternion, is godot.scripting.Plane, is godot.scripting.AABB, is godot.scripting.Transform2D, is godot.scripting.Basis, is godot.scripting.Transform3D, is godot.scripting.Projection ->
        mathComponents(value)!!.let { (kind, components) -> SArg.Math(kind, components) }
    is StringName -> SArg.Name(value.text)
    is Node2D -> SArg.Object(value.instanceId)
    is Node -> SArg.Object(value.instanceId)
    is RefCounted -> SArg.Object(value.instanceId)
    // The unclassed object: any live engine object the script is holding without promising what it is. Checked
    // last of the four because [Node]/[Node2D]/[RefCounted] all derive from it, and the answer is the same id.
    is GodotObject -> SArg.Object(value.instanceId)
    // P5-8 — a script object whose script derives from GodotScript (an `Object` script) is not a GodotObject wrapper,
    // but it is attached to one: the emission carries that object's id, as for any other object argument.
    is godot.scripting.GodotScript -> SArg.Object(value.instanceId)
    is Callable -> SArg.CallableArg(value)
    // P5-95 — a Signal value, so a `@Signal` parameter, `emit`, `callWith` and `bind` can carry one.
    is godot.scripting.GodotSignal -> SArg.SignalValue(value)
    is List<*> -> {
        val items = ArrayList<CValue>(value.size)
        for (element in value) {
            val mapped = containerValue(element) ?: return null
            items.add(mapped)
        }
        SArg.Items(items)
    }
    is Map<*, *> -> {
        val entries = ArrayList<Pair<CValue, CValue>>(value.size)
        for ((key, element) in value) {
            val name = key as? String ?: return null
            val mapped = containerValue(element) ?: return null
            entries.add(CValue.Text(name) to mapped)
        }
        SArg.Entries(entries)
    }
    else -> null
}

/** A container element as the writer that builds the engine's Variant wants it, or null when it has no spelling. */
internal fun containerValue(
    value: Any?,
    nesting: Int = 0,
    fileDictionaryKeys: Boolean = false,
    inspectorDictionaryScripts: Boolean = false,
): CValue? = when (value) {
    is Long -> CValue.Number(value)
    is Double -> CValue.Decimal(value)
    is Int -> CValue.Number(value.toLong())
    is Short -> CValue.Number(value.toLong())
    is Byte -> CValue.Number(value.toLong())
    is Float -> CValue.Decimal(value.toDouble())
    is Boolean -> CValue.Flag(value)
    is String -> CValue.Text(value)
    is Node2D -> CValue.Instance(value.instanceId)
    is Node -> CValue.Instance(value.instanceId)
    is RefCounted -> {
        if (fileDictionaryKeys && value.referenceTicket != 0L && !value.ownsReference) return null
        CValue.Instance(value.instanceId)
    }
    is GodotObject -> CValue.Instance(value.instanceId)
    // P5-95 — Callable and Signal elements of an emitted container, written by their own property writers.
    is Callable -> CValue.Prop(CallableValue(value))
    is godot.scripting.GodotSignal -> CValue.Prop(SignalValue(value))
    // P5-137 — the element shapes a generated container argument names: names, paths, RIDs, math structs and one
    // nested level of List/Map (a `typedarray::Dictionary` argument, an Array of Arrays).
    null -> CValue.Nil
    is StringName -> CValue.Name(value.text)
    is godot.scripting.NodePath -> CValue.Prop(NodePathValue(value))
    is godot.scripting.RID -> CValue.Prop(RidPropValue(value.id))
    is godot.scripting.PackedArray -> value.containerValue()
    is godot.scripting.PackedStringArray -> CValue.PackedTexts(value.values)
    is List<*> -> {
        if (nesting >= MAX_CONTAINER_NESTING) return null
        val typed = if (fileDictionaryKeys) value as? godot.scripting.InspectorTypedArraySnapshot else null
        val elementScript = typed?.elementScript
        val elementClass = typed?.elementClassName.orEmpty()
        if (elementScript != null && !elementScript.ownsReference) return null
        val items = value.map { cell ->
            if (elementScript != null && cell != null &&
                !matchesInspectorScript(cell, elementClass, elementScript.instanceId)
            ) return null
            containerValue(cell, nesting + 1, fileDictionaryKeys, inspectorDictionaryScripts) ?: return null
        }
        CValue.Items(items, typed?.elementType?.value ?: 0L, elementClass,
            elementScriptId = elementScript?.instanceId ?: 0L)
    }
    is Map<*, *> -> {
        if (nesting >= MAX_CONTAINER_NESTING) return null
        if (fileDictionaryKeys) {
            val typed = value as? godot.scripting.FileDictionarySnapshot
            val keyScript = typed?.keyScript
            val valueScript = typed?.valueScript
            if (inspectorDictionaryScripts &&
                (keyScript?.ownsReference == false || valueScript?.ownsReference == false)
            ) return null
            val entries = value.entries.map { (key, item) ->
                if (inspectorDictionaryScripts && typed != null &&
                    (!matchesInspectorDictionaryScript(key, typed.keyClassName, keyScript) ||
                        !matchesInspectorDictionaryScript(item, typed.valueClassName, valueScript))
                ) return null
                val encoded = when (key) {
                    null -> CValue.Nil
                    is GodotObject -> {
                        if (key is RefCounted && key.referenceTicket != 0L && !key.ownsReference) return null
                        CValue.Instance(key.instanceId)
                    }
                    is godot.scripting.RID -> CValue.Prop(RidPropValue(key.id))
                    is String -> CValue.Text(key)
                    is StringName -> CValue.Name(key.text)
                    is godot.scripting.NodePath -> CValue.Prop(NodePathValue(key))
                    is Long -> CValue.Number(key)
                    is Int -> CValue.Number(key.toLong())
                    is Short -> CValue.Number(key.toLong())
                    is Byte -> CValue.Number(key.toLong())
                    is Double -> CValue.Decimal(key)
                    is Float -> CValue.Decimal(key.toDouble())
                    is Boolean -> CValue.Flag(key)
                    is godot.scripting.PackedArrayKey -> key.array.containerValue()
                    is godot.scripting.ArrayDictionaryKey -> key.containerKey()
                    is godot.scripting.DictionaryVariantKey -> key.containerKey()
                    else -> {
                        val (kind, components) = mathComponents(key) ?: return null
                        CValue.Prop(mathPropOf(kind, components))
                    }
                }
                val encodedItem = containerValue(item, nesting + 1, fileDictionaryKeys = true,
                    inspectorDictionaryScripts = inspectorDictionaryScripts) ?: return null
                encoded to encodedItem
            }
            CValue.FileDictionary(entries, typed?.keyType?.value ?: 0L, typed?.valueType?.value ?: 0L,
                classes = typed?.writeSchema() ?: DictionaryClasses.EMPTY)
        } else {
            CValue.Entries(value.entries.map { (key, item) ->
                ((key as? String) ?: return null) to (containerValue(item, nesting + 1) ?: return null)
            })
        }
    }
    else -> mathComponents(value)?.let { (kind, components) -> CValue.Prop(mathPropOf(kind, components)) }
}

private fun matchesInspectorDictionaryScript(value: Any?, className: String, script: RefCounted?): Boolean =
    value == null || script == null || !NodeAccess.isClassOf(script.instanceId, "GDScript") ||
        matchesInspectorScript(value, className, script.instanceId)

private fun matchesInspectorScript(value: Any, elementClass: String, schemaScriptId: Long): Boolean {
    val objectValue = value as? GodotObject ?: return false
    if (!NodeAccess.isClassOf(objectValue.instanceId, elementClass)) return false
    var scriptId: Long? = null
    NodeAccess.callGenerated(objectValue.instanceId, "Object", "get_script", 1214101251L, 0, emptyList(),
        consumeRaw = { scriptId = liveObjectId(it) })
    // Match the current native GDScript ancestry before asking Godot to insert the value.
    repeat(32) {
        val current = scriptId ?: return false
        if (current == schemaScriptId) return true
        if (!NodeAccess.isClassOf(current, "GDScript")) return false
        NodeAccess.callGenerated(current, "Script", "get_base_script", 278624046L, 0, emptyList(),
            consumeRaw = { scriptId = liveObjectId(it) })
    }
    return false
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
    is SArg.Name -> {
        // A real `StringName`, built from the text through a String Variant — see [variantWriteStringName] for
        // why not `cachedStringName`, which would mangle any name outside Latin-1. A refused constructor leaves
        // the slot a well-formed NIL (the proc default-constructs before matching), so the caller's rollback
        // destroys nothing extra and the emission is refused by the null answer, counted `name_fail`.
        //
        // `raw` rather than `uninitialized` because that guarantee only holds once the proc has been reached:
        // [variantWriteStringName] also answers false from its two early returns, where nothing wrote this slot at
        // all, and the `destroy()` below must not release it.
        val slot = VariantSlot.raw(mem)
        if (variantWriteStringName(slot, value)) slot else {
            KotlinScriptType.count("name_fail")
            slot.destroy()
            null
        }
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
    is SArg.Items -> CValue.Items(values, elementBuiltin, elementClass, elementScriptId = elementScriptId).build(mem)

    is SArg.Entries -> buildDictionaryEntries(mem, values, keyBuiltin, valueBuiltin, rejectDuplicateKeys, classes)

    is SArg.CallableArg -> {
        val wrapper = value
        // The same two writes `returnCallable` uses, one per state the wrapper can be in: a handout is our own
        // `CallableCustom` and the engine's copy takes a reference on it; a borrow or retained copy is copied
        // straight out of the Variant it came in. Either way this slot is destroyed by the caller once the callee
        // has read it, so the reference the copy took is the callee's, not ours.
        if (wrapper.isHandout) {
            val source = CallableBridge.handoutSource(wrapper.handoutId)
            val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_CALLABLE)
            if (source == null || toVariant == null) null
            else {
                val slot = VariantSlot.uninitialized(mem)
                toVariant.invoke(slot.pointer, source)
                slot
            }
        } else {
            val source = CallableBridge.incomingSource(wrapper.incomingId)
            if (source == null) null
            else {
                // `raw`: [variantCopyInto] answers false without touching the slot when `variant_new_copy` is
                // missing, and the rollback below must not release storage nothing constructed.
                val slot = VariantSlot.raw(mem)
                if (variantCopyInto(slot, source)) slot else {
                    slot.destroy()
                    null
                }
            }
        }
    }
    SArg.EmptyCallable -> {
        val slot = VariantSlot.raw(mem)
        if (variantWriteEmpty(slot.pointer, GDEXTENSION_VARIANT_TYPE_CALLABLE)) slot.also { it.markConstructed() } else null
    }
    is SArg.Packed -> buildPacked(mem, packedType, items)
    // P5-95 — a Signal value, built by the engine's own `Signal(Object, StringName)` constructor.
    is SArg.SignalValue -> {
        val slot = VariantSlot.raw(mem)
        if (SignalBridge.write(slot.pointer, value)) slot.also { it.markConstructed() } else null
    }
    is SArg.Path -> buildNodePath(mem, path)
    is SArg.Rid -> {
        val slot = VariantSlot.uninitialized(mem)
        if (writeRid(slot.pointer, id)) slot else null
    }
    is SArg.Math -> {
        val slot = VariantSlot.uninitialized(mem)
        if (writeMath(slot.pointer, mathKind, components)) {
            slot.markConstructed()
            slot
        } else null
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
 *
 * An ARRAY or DICTIONARY argument is walked into Kotlin-owned [CValue]s, so the snapshot keeps no pointer into the
 * emitter's array and the handler may store it. A CALLABLE argument cannot be snapshotted that way — it *is* a
 * pointer to a `Callable` the emitter owns — so its id is listed in [SignalSnapshot.borrowIds] and the dispatcher
 * ends it when the handler returns.
 */
internal fun readSignalArguments(args: CPointer<GDExtensionConstVariantPtrVar>?, count: Long): SignalSnapshot {
    if (args == null || count <= 0L) return SignalSnapshot.empty
    val out = ArrayList<SArg>(count.toInt())
    val borrows = ArrayList<Long>()
    for (index in 0L until count) {
        val value = readSignalArgument(args[index], borrows)
        // A refusal counts as a read the way `arg_reads` does: the engine handed the value over, this layer is
        // the one that could not name it.
        if (value !is SArg.Unsupported) KotlinScriptType.count("sig_reads")
        out.add(value)
    }
    return SignalSnapshot(out, borrows)
}

/**
 * One Variant of an emission, or [SArg.Unsupported] when this layer has no reader for its type.
 *
 * For a container, `Unsupported` means the *walk* refused — a nested array, a NIL hole, an element whose object died
 * between the emission and this read — and the walk already counted the reason (`container_fail`, or `obj_gone` for
 * the dead object). The handler still sees the kind it asked about (`kind()` answers ARRAY) and a refusal at the
 * getter, which is the same division of labour the method-parameter channel has: the ledger says what broke, the
 * exception says what the script asked for.
 */
internal fun readSignalArgument(
    value: GDExtensionConstVariantPtr?, borrows: MutableList<Long>, allowDictionaryValueKeys: Boolean = false,
    allowDictionaryArrayKeys: Boolean = false,
): SArg {
    if (value == null) return SArg.Nil
    val type = variantTypeOf(value) ?: return SArg.Unsupported("UNKNOWN")
    // Asked for only where a branch actually uses it. `variant_get_to_type_constructor` answers null *and prints an
    // engine error* for NIL (`core/extension/gdextension_interface.cpp:728-730`), and NIL is what every `void`
    // method returns through this reader — so fetching it for every type put an `ERROR:` line in the log for each
    // generated call, which is noise a driver cannot tell apart from a real fault.
    val fromVariant = when (type) {
        GDEXTENSION_VARIANT_TYPE_INT, GDEXTENSION_VARIANT_TYPE_FLOAT, GDEXTENSION_VARIANT_TYPE_BOOL ->
            Gd.variantToTypeConstructor?.invoke(type)
        else -> null
    }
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
        // The two text spellings stay *distinct* on this channel — a `StringName` the emitter wrote is reported as
        // one — because a connected handler has no declaration to align with and `kind()` is all it has. The
        // getters are tolerant anyway ([godot.scripting.SignalArgs.string] reads both), which is the same division
        // the parameter channel makes in [ScriptCallFrame.stringArg]: the value survives either spelling, the
        // ledger says which one arrived.
        GDEXTENSION_VARIANT_TYPE_STRING -> variantText(value)?.let { SArg.Text(it) } ?: SArg.Unsupported("STRING")
        GDEXTENSION_VARIANT_TYPE_STRING_NAME -> variantText(value)?.let { SArg.Name(it) } ?: SArg.Unsupported("STRING_NAME")
        GDEXTENSION_VARIANT_TYPE_OBJECT ->
            // The id-only read, for the reason [ScriptCallFrame.objectArgId] states: 4.8 clears nothing from
            // `ObjData` when an object dies, so the pointer form would dereference a freed object on its way to an
            // id. An argument whose object is gone arrives as NIL — the value the emitter conceptually holds — and
            // is counted as `obj_gone`, which keeps "the emitter dropped it" distinguishable from "it was never an
            // object".
            liveObjectId(value)?.let { SArg.Object(it) } ?: SArg.Nil
        GDEXTENSION_VARIANT_TYPE_ARRAY ->
            readVariantArray(value)?.let {
                SArg.Items(it.items, it.elementBuiltin, elementClass = it.elementClass, elementScriptId = it.elementScriptId)
            }
                ?: SArg.Unsupported("ARRAY")
        GDEXTENSION_VARIANT_TYPE_DICTIONARY ->
            if (ContainerNesting.fileDictionaryKeys) {
                readFileDictionary(value)?.let { SArg.Entries(it.entries, it.keyBuiltin, it.valueBuiltin, classes = it.classes) }
                    ?: SArg.Unsupported("DICTIONARY")
            } else {
                (if (allowDictionaryArrayKeys) readArrayKeyDictionary(value) else readDictionary(value, allowDictionaryValueKeys))
                    ?.let { SArg.Entries(it) } ?: SArg.Unsupported("DICTIONARY")
            }
        GDEXTENSION_VARIANT_TYPE_CALLABLE -> {
            // A ticket, not a copy: valid until the dispatcher ends this snapshot's borrows. A handler that keeps it
            // past the call gets `cb_stale` from [CallableBridge], never a read of the emitter's stack.
            val id = CallableBridge.borrowArgument(value)
            if (id < 0) SArg.Unsupported("CALLABLE") else {
                borrows.add(id)
                SArg.CallableArg(Callable.ofBorrow(id))
            }
        }
        GDEXTENSION_VARIANT_TYPE_NIL -> SArg.Nil
        GDEXTENSION_VARIANT_TYPE_SIGNAL -> SignalBridge.read(value)?.let { SArg.SignalValue(it) } ?: SArg.Unsupported("SIGNAL")
        GDEXTENSION_VARIANT_TYPE_NODE_PATH -> variantText(value)?.let { SArg.Path(it) } ?: SArg.Unsupported("NODE_PATH")
        GDEXTENSION_VARIANT_TYPE_RID -> readRid(value)?.let { SArg.Rid(it) } ?: SArg.Unsupported("RID")
        in packedTypes -> memScoped { walkIndexed(this, value) }
            ?.let { SArg.Items(it, packedType = type) } ?: SArg.Unsupported("PACKED_ARRAY")
        else -> MathKind.of(type)?.let { kind -> readMath(value, kind)?.let { SArg.Math(kind, it) } }
            ?: SArg.Unsupported(variantChannelName(type))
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

/**
 * [godot.scripting.GodotObject] — the same snapshot with **no class test**, so the only promise left is that
 * `ObjectDB` still answers for the id. A handler that needs a class asks the wrapper, which is the point of the
 * type: an emission of `child_entered_tree` plus a resource reaches one handler that checks per argument.
 */
internal fun SArg.unwrapGodotObject(): GodotObject? = when (this) {
    is SArg.Object -> if (NodeAccess.isAlive(instanceId)) GodotObject.wrap(instanceId) else null
    else -> null
}

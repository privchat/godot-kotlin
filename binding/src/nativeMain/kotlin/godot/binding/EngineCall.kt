@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import godot.scripting.PackedByteArray
import godot.scripting.StringName
import godot.scripting.Transform3D
import kotlinx.cinterop.*

/**
 * The typed readers the generated engine table calls the engine through.
 *
 * Every one of them is the same three steps — build the arguments, call, read the answer back — and the whole
 * reason they are hand-written instead of generated is that the *call* is the part with the sharp edges: the
 * `MethodBind` is looked up by the (class, name, hash) triple the pinned `extension_api.json` reports, the
 * arguments are Variants this frame owns, and the answer is a Variant the engine wrote into storage allocated
 * here. The generated file only ever spells the triple, the declared argument count and the argument list.
 *
 * Two decisions are worth stating because they shape what the generator is allowed to emit:
  * the **Variant path**, not `ptrcall`. `MethodBind::ptrcall` reads exactly `get_argument_count()` slots and
   * fills nothing, so a method with an optional argument would need the engine's default encoded in the
   * generated body; the Variant path (`MethodBind::call`) takes an argument *count* and substitutes the
   * defaults the engine itself declares. It also means every argument is a Variant, so the same [SArg]
   * writers the signal channel uses serve here, and no builtin struct layout has to be assumed. The cost is
   * one Variant per argument per call, which is what GDScript pays too.
  * **one reader per declared return type, and a refusal when the engine answers something else.** The dump
   * promises `float` for `Timer.get_wait_time`; a `NIL` or an `INT` arriving anyway is a binding bug or a wrong
   * hash, and `[c]`-style silent coercion would hide both. `mismatch` names the call site, which is what makes
   * a stale triple readable.
 */
internal object EngineCall {
    /** One generated call site: the triple it was built from, for the message a refusal raises. */
    private fun site(type: String, name: String) = "$type.$name"

    /**
     * Calls [name] on object [id] as class [type] and reads the answer as the snapshot the signal channel uses.
     *
     * [declaredArgs] is the argument count the pinned dump declares for that bind, and it is a parameter rather
     * than a lookup because the generated call site is the only place that knows it: `:generateEngineApi` emits it
     * from `ApiMethod.arguments.size`, so a wrapper cannot state a count its own argument list contradicts without
     * the emitter changing too. `NodeAccess.callGenerated` refuses a mismatch before it carves anything, which is
     * the guard the engine does not provide outside DEBUG.
     *
     * A method declared to return a class answers [SArg.Object] with the id, and a declared `null` (or an object
     * whose lifetime ended inside the call) answers [SArg.Nil] — the reader in
     * [godot.binding.readSignalArgument] already makes that distinction, and the generated wrapper turns it into
     * a nullable Kotlin wrapper or a refusal according to the dump's own nullability.
     */
    fun call(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): SArg =
        NodeAccess.callGenerated(id, type, name, hash, declaredArgs, args.toList())

    /** A method the dump declares `void`: the call is the whole of the work. */
    fun void(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg) {
        call(id, type, name, hash, declaredArgs, *args)
    }

    fun boolean(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): Boolean =
        when (val answer = call(id, type, name, hash, declaredArgs, *args)) {
            is SArg.Flag -> answer.value
            else -> mismatch(type, name, "BOOL", answer)
        }

    fun long(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): Long =
        when (val answer = call(id, type, name, hash, declaredArgs, *args)) {
            is SArg.Number -> answer.value
            else -> mismatch(type, name, "INT", answer)
        }

    fun double(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): Double =
        when (val answer = call(id, type, name, hash, declaredArgs, *args)) {
            // An INT widening to Double is the one exception, and it is the engine's own: a `real_t` property
            // that is currently exactly integral comes back as INT from some getters.
            is SArg.Number -> answer.value.toDouble()
            is SArg.Decimal -> answer.value
            else -> mismatch(type, name, "FLOAT", answer)
        }

    /** Text, tolerant of both spellings — the same reason [godot.binding.ScriptCallFrame.stringArg] is. */
    fun string(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): String =
        when (val answer = call(id, type, name, hash, declaredArgs, *args)) {
            is SArg.Text -> answer.value
            is SArg.Name -> answer.value
            else -> mismatch(type, name, "STRING", answer)
        }

    /** A name, and the one place a `String` answer is *not* accepted: the caller asked for the interned type. */
    fun stringName(
        id: Long,
        type: String,
        name: String,
        hash: Long,
        declaredArgs: Int,
        vararg args: SArg,
    ): StringName =
        when (val answer = call(id, type, name, hash, declaredArgs, *args)) {
            is SArg.Name -> StringName(answer.value)
            else -> mismatch(type, name, "STRING_NAME", answer)
        }

    /** An object the dump promises is always there: `null` from the engine is a broken promise, so it raises. */
    /**
     * P2-3 — a reference counted answer, taken over for [owner]: the reference is taken and registered *while the
     * returned Variant is still alive*, so the object cannot reach zero between the engine's answer and this side's
     * credential (`NodeAccess.callGenerated`'s `whileAlive`). Answers the object id and the ownership ticket, or
     * null for a NIL answer. Every failure after the reference was taken gives it back before raising.
     */
    fun ownedRef(
        owner: godot.scripting.GodotScript,
        id: Long,
        type: String,
        name: String,
        hash: Long,
        declaredArgs: Int,
        vararg args: SArg,
        requiredClass: String? = null,
    ): Pair<Long, Long>? {
        OwnedRefs.requireOwner(owner)
        var taken: Pair<Long, Long>? = null
        val answer = NodeAccess.callGenerated(id, type, name, hash, declaredArgs, args.toList()) { result ->
            if (result is SArg.Object && (requiredClass == null || NodeAccess.isClassOf(result.instanceId, requiredClass))) {
                val pointer = RefCountBridge.pointerOf(result.instanceId)
                    ?: error("${site(type, name)} answered object ${result.instanceId}, which is already gone")
                check(RefCountBridge.reference(pointer)) { "${site(type, name)}: the answer could not be referenced" }
                val ticket = try {
                    OwnedRefs.register(owner, result.instanceId)
                } catch (failure: Throwable) {
                    RefCountBridge.release(pointer)
                    throw failure
                }
                taken = result.instanceId to ticket
                KotlinScriptType.count("api_owned_return")
            }
        }
        if (requiredClass != null) return taken
        return when (answer) {
            is SArg.Object -> taken
            is SArg.Nil -> null
            else -> mismatch(type, name, "OBJECT", answer)
        }
    }

    /**
     * P5-155 — an `Object` answer (class unknown until it arrives), decided while the engine's Variant is alive: a
     * reference counted object has its reference taken and registered for [owner] (ticket non-null, released by
     * `release()` or the owner's death), anything else is answered by id only (ticket null) — a borrowed wrapper the
     * call boundary re-validates on every use, so a freed object is refused by name rather than dereferenced. NIL, or
     * an object already gone when the engine answered, is null.
     */
    fun ownedObject(
        owner: godot.scripting.GodotScript,
        id: Long,
        type: String,
        name: String,
        hash: Long,
        declaredArgs: Int,
        vararg args: SArg,
    ): Pair<Long, Long?>? {
        OwnedRefs.requireOwner(owner)
        var taken: Pair<Long, Long?>? = null
        val answer = NodeAccess.callGenerated(id, type, name, hash, declaredArgs, args.toList()) { result ->
            if (result !is SArg.Object) return@callGenerated
            taken = retainObjectAnswer(owner, result.instanceId) { site(type, name) }
        }
        return when (answer) {
            is SArg.Object -> taken
            is SArg.Nil -> null
            else -> mismatch(type, name, "OBJECT", answer)
        }
    }

    /**
     * P5-155 — a `Callable` answer, copied into a hold registered for [owner] while the engine's returned Variant is
     * alive ([CallableBridge.hold], the same retained copy `Callable.retainFor` makes), and the call's borrow ended
     * before returning. An empty Callable (`is_null`) is null. The copy lives until `release()` or the owner's death
     * ([CallableBridge.releaseOwner]); whether calling it still reaches anything is Godot's own `is_valid()`.
     */
    fun heldCallable(
        owner: godot.scripting.GodotScript,
        id: Long,
        type: String,
        name: String,
        hash: Long,
        declaredArgs: Int,
        vararg args: SArg,
    ): godot.scripting.Callable? {
        OwnedRefs.requireOwner(owner)
        var kept = 0L
        val answer = NodeAccess.callGenerated(id, type, name, hash, declaredArgs, args.toList()) { result ->
            if (result !is SArg.CallableArg) return@callGenerated
            kept = retainCallableAnswer(owner, result.value.incomingId) { site(type, name) }
        }
        return when (answer) {
            is SArg.CallableArg -> if (kept > 0L) godot.scripting.Callable.ofRetained(kept) else null
            is SArg.Nil -> null
            else -> mismatch(type, name, "CALLABLE", answer)
        }
    }

    private fun retainObjectAnswer(owner: godot.scripting.GodotScript, instanceId: Long, location: () -> String): Pair<Long, Long?> {
        if (!NodeAccess.isRefCounted(instanceId)) return instanceId to null
        val pointer = RefCountBridge.pointerOf(instanceId)
            ?: error("${location()} answered object $instanceId, which is already gone")
        check(RefCountBridge.reference(pointer)) { "${location()}: the answer could not be referenced" }
        val ticket = try {
            OwnedRefs.register(owner, instanceId)
        } catch (failure: Throwable) {
            RefCountBridge.release(pointer)
            throw failure
        }
        KotlinScriptType.count("api_owned_return")
        return instanceId to ticket
    }

    private fun retainCallableAnswer(owner: godot.scripting.GodotScript, borrowed: Long, location: () -> String): Long {
        if ((CallableBridge.builtin(0L, borrowed, "is_null", emptyList()) as? SArg.Flag)?.value == true) return 0
        val retained = CallableBridge.hold(borrowed, owner.instanceId)
        check(retained > 0L) { "${location()}: the answered Callable could not be kept for instance ${owner.instanceId}" }
        return retained
    }

    /** Copies a top-level Callable or OBJECT reference for [owner] before the return Variant is destroyed. */
    fun ownedVariant(
        owner: godot.scripting.GodotScript,
        id: Long,
        type: String,
        name: String,
        hash: Long,
        declaredArgs: Int,
        vararg args: SArg,
        preservePacked: Boolean = false,
        preserveArrayTypes: Boolean = false,
    ): Any? {
        OwnedRefs.requireOwner(owner)
        val location = { site(type, name) }
        var retained: Any? = null
        ContainerNesting.allowing(fileKeys = preservePacked, arrayTypes = preserveArrayTypes) {
            NodeAccess.callGenerated(id, type, name, hash, declaredArgs, args.toList()) { answer ->
                retained = retainVariantAnswer(owner, answer, preservePacked = preservePacked, location = location)
            }
        }
        return retained
    }

    internal fun retainVariantAnswer(
        owner: godot.scripting.GodotScript, answer: SArg, preservePacked: Boolean, location: () -> String,
    ): Any? = when (answer) {
        is SArg.Object -> {
            val (instanceId, ticket) = retainObjectAnswer(owner, answer.instanceId, location)
            if (ticket == null) godot.scripting.GodotObject.wrap(instanceId)
            else godot.scripting.RefCounted.wrap(instanceId).also { it.referenceTicket = ticket }
        }
        is SArg.CallableArg -> retainCallableAnswer(owner, answer.value.incomingId, location)
            .takeIf { it > 0 }?.let { godot.scripting.Callable.ofRetained(it) }
        else -> if (preservePacked) {
            FileSnapshotRefs(owner).decode { holds -> variantValue(answer, preservePacked = true, holds = holds, site = location) }
        } else variantValue(answer, site = location)
    }

    /**
     * P5-150 — a `typedarray::X` answer whose elements are reference counted, taken over for [owner]: while the
     * engine's answer is alive, every element's reference is taken and registered (one ticket each), and an empty
     * slot answers null. All or none: if any element cannot be taken (gone, not an object, not an [elementClass], the
     * registry refuses),
     * every reference already taken is given back before raising, so a failed read leaves no lease behind.
     */
    fun ownedRefList(
        owner: godot.scripting.GodotScript,
        elementClass: String,
        id: Long,
        type: String,
        name: String,
        hash: Long,
        declaredArgs: Int,
        vararg args: SArg,
    ): List<Pair<Long, Long>?> {
        OwnedRefs.requireOwner(owner)
        val taken = ArrayList<Pair<Long, Long>?>()
        val answer = NodeAccess.callGenerated(id, type, name, hash, declaredArgs, args.toList()) { result ->
            if (result !is SArg.Items) return@callGenerated
            try {
                for (element in result.values) {
                    when (element) {
                        is CValue.Nil -> taken.add(null)
                        is CValue.Instance -> {
                            // An untyped `Array` accessor typed from its property's resource hint can still hold
                            // anything the engine was given; an element of another class refuses the whole read.
                            check(NodeAccess.isClassOf(element.value, elementClass)) {
                                "${site(type, name)} answered object ${element.value}, which is not a $elementClass"
                            }
                            taken.add(element.value to takeOwnedArrayElement(owner, element.value, site(type, name)))
                        }
                        else -> error("${site(type, name)} answered a non-object element in a typed object array")
                    }
                }
            } catch (failure: Throwable) {
                taken.filterNotNull().forEach { (_, ticket) -> OwnedRefs.release(ticket) }
                taken.clear()
                throw failure
            }
        }
        return when (answer) {
            is SArg.Items -> taken
            is SArg.Nil -> emptyList()
            else -> {
                taken.filterNotNull().forEach { (_, ticket) -> OwnedRefs.release(ticket) }
                mismatch(type, name, "ARRAY", answer)
            }
        }
    }

    private fun takeOwnedArrayElement(owner: godot.scripting.GodotScript, id: Long, site: String): Long {
        val pointer = RefCountBridge.pointerOf(id) ?: error("$site answered object $id, which is already gone")
        check(RefCountBridge.reference(pointer)) { "$site: an element could not be referenced" }
        val ticket = try {
            OwnedRefs.register(owner, id)
        } catch (failure: Throwable) {
            RefCountBridge.release(pointer)
            throw failure
        }
        KotlinScriptType.count("api_owned_return")
        return ticket
    }

    /** A named stock Array with an exact alternating Resource/Transform3D layout. */
    fun ownedTransformRows(
        owner: godot.scripting.GodotScript, elementClass: String, resourceFirst: Boolean,
        id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg,
    ): List<Triple<Long, Long, Transform3D>> {
        OwnedRefs.requireOwner(owner)
        val site = site(type, name)
        val taken = ArrayList<Triple<Long, Long, Transform3D>>()
        val answer = NodeAccess.callGenerated(id, type, name, hash, declaredArgs, args.toList()) { result ->
            if (result !is SArg.Items) return@callGenerated
            val values = result.values
            check(values.size % 2 == 0) { "$site answered an incomplete resource placement" }
            val resourceOffset = if (resourceFirst) 0 else 1
            val rows = (values.indices step 2).map { index ->
                val resource = values[index + resourceOffset] as? CValue.Instance
                    ?: error("$site answered a non-object placement resource")
                check(NodeAccess.isClassOf(resource.value, elementClass)) {
                    "$site answered object ${resource.value}, which is not a $elementClass"
                }
                val transform = (values[index + 1 - resourceOffset] as? CValue.Prop)?.value as? MathPropValue
                    ?: error("$site answered a placement without Transform3D")
                check(transform.kind == MathKind.TRANSFORM3D) { "$site answered a placement without Transform3D" }
                resource.value to (mathValue(transform.kind, transform.components()) as Transform3D)
            }
            try {
                for ((resource, transform) in rows) {
                    taken.add(Triple(resource, takeOwnedArrayElement(owner, resource, site), transform))
                }
            } catch (failure: Throwable) {
                taken.forEach { (_, ticket) -> OwnedRefs.release(ticket) }
                taken.clear()
                throw failure
            }
        }
        if (answer is SArg.Items) return taken
        taken.forEach { (_, ticket) -> OwnedRefs.release(ticket) }
        return mismatch(type, name, "ARRAY", answer)
    }

    /**
     * P2-4 — a math struct answer, refused unless it is exactly [kind]. The Kotlin value comes back as `Any` and the
     * generated call site casts it to the declared class, which [mathValue] always produces for that kind.
     */
    fun math(kind: MathKind, id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): Any =
        when (val answer = call(id, type, name, hash, declaredArgs, *args)) {
            is SArg.Math -> if (answer.mathKind == kind) mathValue(kind, answer.components) else mismatch(type, name, kind.label, answer)
            else -> mismatch(type, name, kind.label, answer)
        }

    // P2-7 — Packed array answers, read as the List each declares, and a NodePath. Each element has to be the shape
    // the declared array holds; anything else refuses the whole answer rather than dropping an element.
    private fun items(type: String, name: String, answer: SArg): List<CValue> =
        if (answer is SArg.Items) answer.values else mismatch(type, name, "PACKED_ARRAY", answer)

    fun packedStrings(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): List<String> =
        items(type, name, call(id, type, name, hash, declaredArgs, *args)).map {
            (it as? CValue.Text)?.value ?: error("${site(type, name)} answered a non-text element")
        }

    fun packedLongs(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): List<Long> =
        items(type, name, call(id, type, name, hash, declaredArgs, *args)).map {
            (it as? CValue.Number)?.value ?: error("${site(type, name)} answered a non-integer element")
        }

    fun packedDoubles(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): List<Double> =
        items(type, name, call(id, type, name, hash, declaredArgs, *args)).map {
            when (it) {
                is CValue.Decimal -> it.value
                is CValue.Number -> it.value.toDouble()
                else -> error("${site(type, name)} answered a non-number element")
            }
        }

    fun packedMath(kind: MathKind, id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): List<Any> =
        items(type, name, call(id, type, name, hash, declaredArgs, *args)).map {
            val prop = (it as? CValue.Prop)?.value as? MathPropValue
            if (prop == null || prop.kind != kind) error("${site(type, name)} answered an element that is not ${kind.label}")
            mathValue(kind, prop.components())
        }

    fun rid(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): godot.scripting.RID =
        when (val answer = call(id, type, name, hash, declaredArgs, *args)) {
            is SArg.Rid -> godot.scripting.RID(answer.id)
            else -> mismatch(type, name, "RID", answer)
        }

    fun nodePath(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): godot.scripting.NodePath =
        when (val answer = call(id, type, name, hash, declaredArgs, *args)) {
            is SArg.Path -> godot.scripting.NodePath(answer.path)
            else -> mismatch(type, name, "NODE_PATH", answer)
        }

    /**
     * P2-8 — a `Variant` answer as the Kotlin value its shape names ([variantValue]). An object inside it comes
     * back as a borrowed [godot.scripting.GodotObject] — except a reference counted one, which is refused: the
     * Variant's reference dies with this call and there is no owner here to hand a new one to (the typed members
     * that answer a RefCounted take an `owner` for exactly that reason).
     */
    fun variant(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): Any? =
        readVariant(id, type, name, hash, declaredArgs, args.toList(), preservePacked = false)

    /** Exact packed Variant read for APIs that expect to receive the snapshot back. */
    fun packedVariant(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): Any? =
        readVariant(id, type, name, hash, declaredArgs, args.toList(), preservePacked = true)

    private fun readVariant(
        id: Long, type: String, name: String, hash: Long, declaredArgs: Int, args: List<SArg>, preservePacked: Boolean,
    ): Any? {
        // P5-156 — read *while the engine's returned Variant is alive*: the RefCounted refusal below
        // ([variantValue]'s object rule) has to see the object the answer holds. Read after the slot was destroyed, an
        // object whose only reference was that answer was already gone, the class test failed, and the call quietly
        // handed back a wrapper of a dead id instead of the named refusal.
        var value: Any? = null
        val allowDictionaryValueKeys = when (type) {
            "SyntaxHighlighter" -> name == "get_line_syntax_highlighting"
            "TextServer" -> name == "font_get_variation_coordinates" || name == "font_supported_variation_list" ||
                name == "font_get_opentype_feature_overrides" || name == "font_supported_feature_list"
            "Font" -> name == "get_opentype_features" || name == "get_supported_feature_list" ||
                name == "get_supported_variation_list"
            "FontFile" -> name == "get_variation_coordinates"
            "FontVariation" -> name == "get_variation_opentype"
            else -> false
        }
        val serializedVariant = name == "get_var" && (type == "FileAccess" || type == "StreamPeer" || type == "PacketPeer")
        // OpenXR itself writes StringName keys in this dictionary.
        val xrSystemInfo = type == "XRInterface" && name == "get_system_info"
        val shapedObjectKeys = type == "TextServer" && name == "shaped_text_get_objects"
        ContainerNesting.allowing(fileKeys = serializedVariant || xrSystemInfo || shapedObjectKeys) {
            NodeAccess.callGenerated(
                id, type, name, hash, declaredArgs, args,
                allowDictionaryValueKeys = allowDictionaryValueKeys,
            ) { answer ->
                value = if (type == "CodeEdit" && name == "get_code_completion_options") {
                    codeCompletionOptionMaps(answer)
                } else {
                    variantValue(answer, preservePacked = preservePacked || serializedVariant) { site(type, name) }
                }
            }
        }
        return value
    }

    /** P5-26 — a `Dictionary` answer as a Kotlin map (keys and values through the Variant path). */
    fun dictionary(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): Map<Any?, Any?> =
        when (val value = variant(id, type, name, hash, declaredArgs, *args)) {
            is Map<*, *> -> value.entries.associate { it.key to it.value }
            null -> emptyMap()
            else -> error("Generated API call ${site(type, name)} expected DICTIONARY but the engine answered $value")
        }

    /**
     * P5-303 — a `Dictionary` answer whose keys are Arrays, for the one named property that stores them
     * (`Translation.messages`). The read keeps the engine's own key Variant for the value lookup
     * ([godot.binding.readArrayKeyDictionary]); the Kotlin map still has `List` keys. Every other Dictionary
     * property keeps [dictionary]'s text-key contract.
     */
    fun arrayKeyDictionary(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): Map<Any?, Any?> {
        var result: Map<Any?, Any?> = emptyMap()
        ContainerNesting.allowing {
            NodeAccess.callGenerated(id, type, name, hash, declaredArgs, args.toList(), allowDictionaryArrayKeys = true) { answer ->
                result = when (val value = variantValue(answer) { site(type, name) }) {
                    is Map<*, *> -> value.entries.associate { it.key to it.value }
                    null -> emptyMap()
                    else -> error("Generated API call ${site(type, name)} expected DICTIONARY but the engine answered $value")
                }
            }
        }
        return result
    }

    /** Strict typed Dictionary property view. Dynamic and script/signal Dictionary paths keep their old key rules. */
    inline fun <reified K : Any, reified V : Any> typedDictionary(
        id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg,
    ): Map<K, V> {
        var result: Map<K, V> = emptyMap()
        NodeAccess.callGenerated(id, type, name, hash, declaredArgs, args.toList(), allowDictionaryValueKeys = true) { answer ->
            val entries = variantValue(answer) { "$type.$name" } as? Map<*, *>
                ?: error("$type.$name expected a typed Dictionary")
            result = entries.entries.associate { (key, value) ->
                check(key is K && value is V) { "$type.$name returned a Dictionary entry with incompatible types" }
                key to value
            }
        }
        return result
    }

    /** P5-26 — an `Array`/`typedarray::X` answer as a Kotlin list (elements through the Variant path). */
    fun array(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): List<Any?> =
        when (val value = variant(id, type, name, hash, declaredArgs, *args)) {
            is List<*> -> value.toList()
            null -> emptyList()
            else -> error("Generated API call ${site(type, name)} expected ARRAY but the engine answered $value")
        }

    /** Read only packed or NIL mesh slots; general Array reads retain their existing List representation. */
    fun packedMeshSurface(
        id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg,
    ): List<godot.scripting.PackedArray?> =
        packedMeshSlots(packedMeshArray(id, type, name, hash, declaredArgs, args.toList()), site(type, name))

    fun packedMeshBlendShapes(
        id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg,
    ): List<List<godot.scripting.PackedArray?>> {
        val location = site(type, name)
        return packedMeshArray(id, type, name, hash, declaredArgs, args.toList()).mapIndexed { index, row ->
            check(row is List<*> && row !is godot.scripting.PackedArray && row.isNotEmpty()) {
                "$location returned an invalid blend shape row at $index"
            }
            packedMeshSlots(row, "$location blend shape $index")
        }
    }

    private fun packedMeshArray(
        id: Long, type: String, name: String, hash: Long, declaredArgs: Int, args: List<SArg>,
    ): List<*> {
        val location = site(type, name)
        var values: List<*>? = null
        ContainerNesting.allowing {
            NodeAccess.callGenerated(id, type, name, hash, declaredArgs, args) { answer ->
                check(answer is SArg.Items && answer.packedType == null) {
                    "$location expected an Array of packed mesh slots"
                }
                values = variantValue(answer, preservePacked = true) { location } as List<*>
            }
        }
        return checkNotNull(values) { "$location did not return packed mesh slots" }
    }

    private fun packedMeshSlots(values: List<*>, location: String): List<godot.scripting.PackedArray?> {
        check(values.isEmpty() || values.size == godot.api.Mesh.ArrayType.MAX.value.toInt()) {
            "$location returned an incorrect mesh slot count"
        }
        return values.mapIndexed { slot, value ->
            if (value == null) null else checkNotNull(value as? godot.scripting.PackedArray) {
                "$location returned a non-packed mesh slot at $slot"
            }
        }
    }

    /**
     * P5-332 — a `typedarray::E` answer whose element is a value, declared as `List<E>` the way C# declares
     * `Godot.Collections.Array<E>` for the same dump entry (bindings_generator.cpp:5012-5020). Every element is
     * checked here, so an engine answer of the wrong type is a refusal naming the member rather than a
     * `ClassCastException` wherever the caller happened to cast it.
     *
     * A `Dictionary` element is `Map<String, Any?>`: the container walk keeps only text keys
     * (GodotContainers.kt:1005), so the String key type is that rule's, not this check's — `is E` erases to `Map<*, *>`.
     */
    inline fun <reified E : Any> typedArray(
        id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg,
    ): List<E> = array(id, type, name, hash, declaredArgs, *args).map { value ->
        check(value is E) {
            "$type.$name expected every element to be ${E::class.simpleName} but the engine answered $value"
        }
        value
    }

    /** Strict typed name snapshot. General Variant arrays retain their text conversion. */
    fun stringNameArray(id: Long, type: String, name: String, hash: Long, declaredArgs: Int): List<StringName> {
        var result: List<StringName>? = null
        NodeAccess.callGenerated(id, type, name, hash, declaredArgs, emptyList(), consumeRaw = { answer ->
            result = readTypedStringNames(answer) ?: error("$type.$name expected Array[StringName]")
        })
        return checkNotNull(result) { "$type.$name did not return Array[StringName]" }
    }

    fun packedBytePages(id: Long, type: String, name: String, hash: Long, declaredArgs: Int): List<List<PackedByteArray>> {
        var pages: List<List<PackedByteArray>>? = null
        NodeAccess.callGenerated(id, type, name, hash, declaredArgs, emptyList(), consumeRaw = { answer ->
            pages = readPackedBytePages(answer)
        })
        return checkNotNull(pages) { "$type.$name did not return supported packed byte pages" }
    }

    /** The same for a `typedarray::PackedX` answer: each row is a list, and each row element the packed element type. */
    inline fun <reified E : Any> typedArrayRows(
        id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg,
    ): List<List<E>> = array(id, type, name, hash, declaredArgs, *args).map { row ->
        check(row is List<*>) { "$type.$name expected a list row but the engine answered $row" }
        row.map { value ->
            check(value is E) {
                "$type.$name expected every row element to be ${E::class.simpleName} but the engine answered $value"
            }
            value
        }
    }

    /** A `typedarray::Array` answer: each row is a list, and its elements keep the Variant path's own nullable type. */
    fun typedArrayAnyRows(
        id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg,
    ): List<List<Any?>> = array(id, type, name, hash, declaredArgs, *args).map { row ->
        check(row is List<*>) { "$type.$name expected a list row but the engine answered $row" }
        row.toList()
    }

    fun objectId(id: Long, type: String, name: String, hash: Long, declaredArgs: Int, vararg args: SArg): Long =
        when (val answer = call(id, type, name, hash, declaredArgs, *args)) {
            is SArg.Object -> answer.instanceId
            else -> mismatch(type, name, "OBJECT", answer)
        }

    /** An object the dump allows to be absent (`Node?`-shaped returns, `get_node_or_null`-shaped answers). */
    fun objectIdOrNull(
        id: Long,
        type: String,
        name: String,
        hash: Long,
        declaredArgs: Int,
        vararg args: SArg,
    ): Long? =
        when (val answer = call(id, type, name, hash, declaredArgs, *args)) {
            is SArg.Object -> answer.instanceId
            is SArg.Nil -> null
            else -> mismatch(type, name, "OBJECT", answer)
        }

    private fun mismatch(type: String, name: String, expected: String, answer: SArg): Nothing =
        error("Generated API call ${site(type, name)} expected $expected but the engine answered ${answer.kind()}")
}

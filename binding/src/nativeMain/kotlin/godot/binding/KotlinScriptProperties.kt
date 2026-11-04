@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import kotlinx.cinterop.*

/**
 * M2-B — script-instance properties: the value channel and the `GDExtensionPropertyInfo` table.
 *
 * Two engine facts fix the shape of everything in this file, and both were read from source rather than
 * assumed:
 *
 *  * **A script outranks ClassDB.** `Object::set` tries `script_instance->set()` *first*
 *    ([core/object/object.cpp:203-209](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L203)),
 *    and `Object::get` does the same
 *    ([object.cpp:273-279](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L273)), before the
 *    extension or the native property table is consulted. So a script that answered `position` would shadow
 *    `Node2D.position`; every name we do not declare has to answer "no" and let the engine fall through.
 *  * **The value slot is the engine's live object, not raw memory** — and it arrives as NIL. `Object::get`
 *    declares `Variant ret;` and passes it as `Variant &r_ret`
 *    ([core/object/object.cpp:271-279](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L271)),
 *    and `Variant`'s member has a default initializer `Type type = NIL;`
 *    ([core/variant/variant.h:168](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L168)) which
 *    the empty-bodied `Variant() {}` still runs
 *    ([variant.h:874](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L874)). The typedef says so
 *    too: `GDExtensionScriptInstanceGet`'s `r_ret` is `GDExtensionVariantPtr` (initialized), not the
 *    `GDExtensionUninitializedVariantPtr` flavour (gdextension_interface.h:121-138 vs :578).
 *    So a successful answer **constructs in place over a live NIL** — `get_variant_from_type_constructor` is
 *    `memnew_placement(r_variant, Variant(*((T *)p_value)))`
 *    ([core/variant/variant_internal.h:995-999](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_internal.h#L995)) —
 *    which is safe *because the slot is empty*. The destroy-then-construct helper an earlier batch sketched is
 *    legal here (the object is alive, so `~Variant()` may run) but unnecessary, and 4.8-beta2 exports no
 *    `variant_assign`, so "overwrite a slot that might already hold a value" has no correct cheap form: leave it
 *    alone, or destruct it first. An earlier version of this comment claimed the slot was uninitialised and that
 *    not writing was UB; that attribution was retracted on 2026-11-01 (spec §4, "返回槽初始化契约更正").
 *  * **A failed answer must leave the slot untouched.** `Object::get` reuses one `Variant ret` for the
 *    script, the extension and the native getter in turn, so a `get_func` that wrote a value and then
 *    returned false would hand the next path a constructed Variant. `Object::property_get_revert`
 *    ([object.cpp:668-686](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L668)) is the
 *    same shape, so both callbacks construct only on the success path.
 *  * **"Exported" is a usage-bit over the list we return.** `SceneState::pack` walks
 *    `p_node->get_property_list(&plist)`, skips every entry without `PROPERTY_USAGE_STORAGE`
 *    ([scene/resources/packed_scene.cpp:942-948](file:///Users/brian/projects/MMORPG/godot/scene/resources/packed_scene.cpp#L942)),
 *    and reads each survivor with `p_node->get(name)` (:963). The list order matters on the way back in:
 *    `Object::get_property_list` pushes `script` *before* appending the script instance's properties
 *    ([core/object/object.cpp:601-605](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L601)),
 *    so an instantiated scene re-attaches the script — and creates our instance — before it sets `speed`.
 */

/**
 * One exported property as the language declares it: metadata plus the accessor pair into the instance.
 *
 * The three trailing fields are what an *object or container* export needs on top of the variant type, and the
 * shapes they carry are measured, not guessed. GDScript publishes a `Node2D` export as
 * `type=24 class_name=Node2D hint=34 hint_string=Node2D usage=4102`, a `LabelSettings` export in the same shape with
 * `hint=17`, `Array[Node2D]` as `type=28 class_name="" hint=23 hint_string="24/34:Node2D"`, and
 * `Dictionary[String, LabelSettings]` as `hint_string="4:;24/17:LabelSettings"` — every one of those lines came out
 * of `get_property_list()` on 4.8-beta2 and is re-asserted by `test-project/scene/export_probe.gd`.
 *
 * [elementBuiltin] is the container's element `Variant::Type` number. For a dictionary that is its **value** type:
 * keys are STRING on this boundary, which is what a Kotlin `Map<String, ·>` declares and what
 * [godot.binding.readDictionary] insists on.
 */
internal class ScriptProperty(
    val name: String,
    val type: GDExtensionVariantType,
    val hint: UInt = PROPERTY_HINT_NONE,
    val hintString: String = "",
    val usage: UInt = PROPERTY_USAGE_DEFAULT,
    val read: (ScriptObject) -> PropValue?,
    val write: (ScriptObject, PropValue) -> Boolean,
    val default: PropValue,
    val className: String = "",
    val elementBuiltin: Long = 0,
    val elementClass: String = "",
) {
    /**
     * Whether this property's *declared* type can name a `RefCounted`, which is the only thing that can owe a
     * reference — and therefore the only thing [godot.binding.PropertyRefs.reconcile] has to read back.
     *
     * The declared spelling decides it because the set of exportable object spellings is closed: the generator
     * recognises exactly `Node`, `Node2D` and `RefCounted` as object export types
     * ([binding/script-tables.gradle.kts:377](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/script-tables.gradle.kts#L377)
     * `objectExportTypes`), and writes the one it saw into [className] for a reference or [elementClass] for a
     * container element. `Node` and `Node2D` have no reference count, so a property that declares neither
     * `RefCounted` nor a `RefCounted` element can never hold a lease, and a class whose exports are all nodes or
     * scalars reconciles nothing at all.
     *
     * This is a *prefilter*, not the rule: [godot.binding.PropertyRefs]'s id filter still asks the engine
     * (`NodeAccess.isRefCounted`) before it takes anything, so a wrapper whose declared type says `RefCounted` but
     * whose object is already gone costs no reference here either.
     */
    val holdsReferences: Boolean
        get() = className == "RefCounted" || elementClass == "RefCounted"
}

/** The value side of the boundary. `type` is what the engine's `Variant` will report. */
internal sealed class PropValue(val type: GDExtensionVariantType) {
    abstract fun writeInto(slot: GDExtensionVariantPtr?): Boolean
}

internal class FloatValue(val value: Double) : PropValue(GDEXTENSION_VARIANT_TYPE_FLOAT) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean = variantWriteFloat(slot, value)
}

internal class IntValue(val value: Long) : PropValue(GDEXTENSION_VARIANT_TYPE_INT) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean = variantWriteInt(slot, value)
}

internal class StringValue(val value: String) : PropValue(GDEXTENSION_VARIANT_TYPE_STRING) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean = variantWriteString(slot, value)
}

internal class BoolValue(val value: Boolean) : PropValue(GDEXTENSION_VARIANT_TYPE_BOOL) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean {
        if (slot == null) return false
        val constructor = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_BOOL) ?: return false
        memScoped {
            val encoded = alloc<UByteVar>().also { it.value = if (value) 1u else 0u }
            constructor.invoke(slot, encoded.ptr)
        }
        return true
    }
}

/**
 * An engine object behind an exported property, carried as its instance id.
 *
 * The id and not a pointer: the id is what a `.tscn` stores (a `NodePath` for a node, which the loader resolves
 * back into a *fresh* id on the instantiated scene), it is what the wrappers round-trip through
 * (`Node2D().also { it.instanceId = id }`), and it is the only thing that can be checked for liveness before
 * anything is dereferenced. 4.8 keeps no list of the Variants that point at an object, so a freed object's pointer
 * survives in `ObjData` and reading through it would be a use-after-free; [writeInto] looks the id up in `ObjectDB`
 * first and answers null instead.
 */
internal class ObjectValue(val instanceId: Long) : PropValue(GDEXTENSION_VARIANT_TYPE_OBJECT) {
    /**
     * Three answers, in the order Godot's own null-ing behaviour requires.
     *
     *  * id 0 writes NIL: GDScript's `null` and this binding's "no object" are the same Variant.
     *  * a **dead** id writes NIL too, and returns true with `prop_get_dead` raised. This is a *successful* read of
     *    a property that no longer points anywhere: the engine nulls an `Object` property when its object is
     *    freed, so `obj.prop` reads as `null` afterwards rather than failing. Refusing here would raise
     *    `prop_get_fail` on every Inspector refresh of a freed reference and would break the clean-run invariant
     *    phase1i pins.
     *  * an alive id writes an OBJECT Variant built from the *address of* the pointer, because
     *    `PtrFromVariant<Object *>::variant_from_type` is `memnew_placement(r_ret, Variant(*(Object **)p_from))`
     *    ([core/variant/variant_internal.h:995-999](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_internal.h#L995)).
     *    For a `RefCounted` that construction takes a reference (`ObjData::ref_pointer` → `init_ref()`), and it
     *    belongs to the Variant the engine now owns — which is precisely why [PropertyRefs] holds a reference of
     *    *our own* instead of treating this borrowed one as the property's.
     */
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean {
        if (slot == null) return false
        if (instanceId == 0L) return variantWriteNil(slot)
        val pointer = NodeAccess.pointerOrNull(instanceId)
        val toVariant = if (pointer == null) null else Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_OBJECT)
        if (pointer == null || toVariant == null) {
            KotlinScriptType.count("prop_get_dead")
            return variantWriteNil(slot)
        }
        memScoped {
            val holder = alloc<COpaquePointerVar>()
            holder.value = pointer
            toVariant.invoke(slot, holder.ptr)
        }
        return true
    }
}

/**
 * An `Array` behind an exported property: the elements, plus the element rule they were read or written under.
 *
 * [elementBuiltin] and [elementClass] are not carried for the driver's benefit — they are what makes the answer a
 * *typed* container, and typing is what the scene file needs. `SceneState::pack` converts a container's node
 * references into `NodePath`s only when the container reports a typed OBJECT element, and the loader converts those
 * paths back into nodes only for a typed container
 * ([scene/resources/packed_scene.cpp:693-716](file:///Users/brian/projects/MMORPG/godot/scene/resources/packed_scene.cpp#L693)).
 * An untyped answer would either write a live object pointer into a `.tscn` or hand the loaded property back as
 * paths that never resolve.
 */
internal class ArrayValue(
    val items: List<PropValue>,
    val elementBuiltin: Long = 0,
    val elementClass: String = "",
) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    /**
     * Build the container in our own memory, then let `variant_duplicate` place it in the engine's slot.
     *
     * The same two-step every container return in this binding uses: `Array` is copy-on-write behind one
     * `ArrayPrivate *_p` ([core/variant/array.h:47-56](file:///Users/brian/projects/MMORPG/godot/core/variant/array.h#L47)),
     * so a shallow duplicate is a whole handover, and the slot we built — including the references its element
     * Variants took — is destroyed immediately after, leaving the engine's container as the only holder of its own
     * copies.
     *
     * A failed build leaves the slot **untouched** (a live NIL is what "no answer" looks like to `Object::get`) and
     * counts nothing here: the site that refused already raised its own cell — `obj_gone` for a dead element,
     * `container_fail` for a rollback, `typed_array_fail` for a rejected typing.
     */
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean {
        if (slot == null) return false
        val elements = items.map { it.toContainerElement() ?: return false }
        val duplicate = Gd.variantDuplicate ?: return false
        return memScoped {
            val value = CValue.Items(elements, elementBuiltin, elementClass).build(this) ?: return@memScoped false
            duplicate.invoke(value.pointer, slot, 0u.toUByte())
            value.destroy()
            true
        }
    }

    /** The elements as `Long`s, or null as soon as one is not an INT — the declared rule, applied elementwise. */
    fun longs(): List<Long>? = every { (it as? IntValue)?.value }

    /** The elements as `Double`s; [godot.binding.readPropertyValue] already widened what it accepted. */
    fun doubles(): List<Double>? = every { (it as? FloatValue)?.value }

    /** The elements as `Boolean`s. */
    fun booleans(): List<Boolean>? = every { (it as? BoolValue)?.value }

    /** The elements as text. */
    fun texts(): List<String>? = every { (it as? StringValue)?.value }

    /** The elements' instance ids — what a `List<Node2D>` or `List<RefCounted>` property is stored as. */
    fun objects(): List<Long>? = every { (it as? ObjectValue)?.instanceId }

    private fun <T> every(rule: (PropValue) -> T?): List<T>? {
        val out = ArrayList<T>(items.size)
        for (item in items) out.add(rule(item) ?: return null)
        return out
    }
}

/**
 * A `Dictionary` behind an exported property, with the same typing argument [ArrayValue] explains.
 *
 * The keys are text on this side because a Kotlin `Map<String, ·>` declares them and
 * [godot.binding.readDictionary] refuses a dictionary that is not string-keyed; [elementBuiltin] therefore
 * describes the **values**, and it is the number the engine's typed-dictionary constructor and the
 * `hint_string="4:;24/17:LabelSettings"` metadata both have to agree with.
 */
internal class DictionaryValue(
    val entries: Map<String, PropValue>,
    val valueBuiltin: Long = 0,
    val valueClass: String = "",
) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    /** [ArrayValue.writeInto]'s two-step, over `CValue.Entries`. */
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean {
        if (slot == null) return false
        val pairs = entries.map { (key, value) ->
            key to (value.toContainerElement() ?: return false)
        }
        val duplicate = Gd.variantDuplicate ?: return false
        return memScoped {
            val value = CValue.Entries(pairs, valueBuiltin, valueClass).build(this) ?: return@memScoped false
            duplicate.invoke(value.pointer, slot, 0u.toUByte())
            value.destroy()
            true
        }
    }

    /** The values as `Long`s, or null for the first entry that is not one. */
    fun longMap(): Map<String, Long>? = every { (it as? IntValue)?.value }

    /** The values as `Double`s. */
    fun doubleMap(): Map<String, Double>? = every { (it as? FloatValue)?.value }

    /** The values as `Boolean`s. */
    fun booleanMap(): Map<String, Boolean>? = every { (it as? BoolValue)?.value }

    /** The values as text. */
    fun textMap(): Map<String, String>? = every { (it as? StringValue)?.value }

    /** The values' instance ids — what a `Map<String, Node>` or `Map<String, RefCounted>` property is stored as. */
    fun objectMap(): Map<String, Long>? = every { (it as? ObjectValue)?.instanceId }

    private fun <T> every(rule: (PropValue) -> T?): Map<String, T>? {
        val out = LinkedHashMap<String, T>(entries.size)
        for ((key, value) in entries) out[key] = rule(value) ?: return null
        return out
    }
}

/**
 * This value as a container element, or null when it is not one this boundary can carry.
 *
 * A nested container answers null rather than being flattened: no exported Kotlin property declares one, and the
 * element rules in [godot.binding.ContainerRules] are the scalar rules, so an `Array` inside an `Array` has no
 * element type to ask the engine's constructor for.
 */
internal fun PropValue.toContainerElement(): CValue? = when (this) {
    is IntValue -> CValue.Number(value)
    is FloatValue -> CValue.Decimal(value)
    is StringValue -> CValue.Text(value)
    is BoolValue -> CValue.Flag(value)
    is ObjectValue -> CValue.Instance(instanceId)
    else -> null
}

/**
 * The Variant the engine handed over, read as the **property's own declared shape**.
 *
 * [readPropValue] stays the scalar half of this and keeps its rules unchanged — declared type only, plus lossless
 * INT → FLOAT — because what it cannot do is answer the three types whose correct read depends on the metadata
 * rather than on the variant type alone: an OBJECT needs the declared class to test against, an ARRAY its element
 * rule, a DICTIONARY its value rule. That is the only reason this function exists, and it is why the engine's
 * `Object::set` does *no* coercion of its own: whatever arrives is handed to the script untouched, so the script
 * layer is the one that has to say "that is not a `Node2D`".
 *
 * Three refusals, each counted at the site that raised it rather than here:
 *  * a **dead** object, scalar or element — [godot.binding.liveObjectId] counts `obj_gone`. A freed object cannot
 *    be assigned; the alternative is a property whose pointer dangles.
 *  * a **wrong class**: `node.set("target", label_settings)` arrives as a perfectly typed OBJECT Variant, and the
 *    class test is the only thing between it and a Kotlin `Node2D?` field that would then answer `position` for an
 *    object that has none. [godot.binding.NodeAccess.isClassOf] is the engine's own `is_class`, so a subclass of
 *    the declared class passes and an unrelated one does not.
 *  * **null written to a container**: GDScript declares `Array` and `Dictionary` as non-nullable, and so does
 *    `List<Long>` / `Map<String, Long>` here. The empty container is the null-shaped value an export can hold. A
 *    scalar object property *does* accept NIL — that is `null`, and it is how a resource reference gets cleared.
 */
internal fun readPropertyValue(slot: GDExtensionConstVariantPtr?, property: ScriptProperty): PropValue? {
    if (slot == null) return null
    val actual = variantTypeOf(slot) ?: return null
    return when (property.type) {
        GDEXTENSION_VARIANT_TYPE_OBJECT -> when (actual) {
            GDEXTENSION_VARIANT_TYPE_NIL -> ObjectValue(0L)
            GDEXTENSION_VARIANT_TYPE_OBJECT -> liveObjectId(slot)?.let { id ->
                if (property.className.isEmpty() || NodeAccess.isClassOf(id, property.className)) ObjectValue(id) else null
            }
            else -> null
        }
        GDEXTENSION_VARIANT_TYPE_ARRAY -> readArrayProperty(slot, actual, property)
        GDEXTENSION_VARIANT_TYPE_DICTIONARY -> readDictionaryProperty(slot, actual, property)
        else -> readPropValue(slot, property.type)
    }
}

/** The ARRAY half of [readPropertyValue]: one walk, then the declared element rule over the whole result. */
private fun readArrayProperty(
    slot: GDExtensionConstVariantPtr?,
    actual: GDExtensionVariantType,
    property: ScriptProperty,
): PropValue? {
    if (actual != GDEXTENSION_VARIANT_TYPE_ARRAY) return null
    val items = memScoped { walkIndexed(this, slot) } ?: return null
    val values = when (property.elementBuiltin) {
        GDEXTENSION_VARIANT_TYPE_INT.toLong() -> ContainerRules.longs(items)?.map { IntValue(it) }
        GDEXTENSION_VARIANT_TYPE_FLOAT.toLong() -> ContainerRules.doubles(items)?.map { FloatValue(it) }
        GDEXTENSION_VARIANT_TYPE_BOOL.toLong() -> ContainerRules.booleans(items)?.map { BoolValue(it) }
        GDEXTENSION_VARIANT_TYPE_STRING.toLong() -> ContainerRules.texts(items)?.map { StringValue(it) }
        GDEXTENSION_VARIANT_TYPE_OBJECT.toLong() -> ContainerRules
            .memberIds(items) { id -> NodeAccess.isClassOf(id, property.elementClass) }
            ?.map { ObjectValue(it) }
        else -> null
    } ?: return null
    return ArrayValue(values, property.elementBuiltin, property.elementClass)
}

/** The DICTIONARY half, applying the same rules to the values [godot.binding.readDictionary] keyed by text. */
private fun readDictionaryProperty(
    slot: GDExtensionConstVariantPtr?,
    actual: GDExtensionVariantType,
    property: ScriptProperty,
): PropValue? {
    if (actual != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return null
    val pairs = readDictionary(slot) ?: return null
    val values = when (property.elementBuiltin) {
        GDEXTENSION_VARIANT_TYPE_INT.toLong() -> ContainerRules.longMap(pairs)?.mapValues { IntValue(it.value) }
        GDEXTENSION_VARIANT_TYPE_FLOAT.toLong() -> ContainerRules.doubleMap(pairs)?.mapValues { FloatValue(it.value) }
        GDEXTENSION_VARIANT_TYPE_BOOL.toLong() -> ContainerRules.booleanMap(pairs)?.mapValues { BoolValue(it.value) }
        GDEXTENSION_VARIANT_TYPE_STRING.toLong() -> ContainerRules.textMap(pairs)?.mapValues { StringValue(it.value) }
        GDEXTENSION_VARIANT_TYPE_OBJECT.toLong() -> ContainerRules
            .memberValues(pairs) { id -> NodeAccess.isClassOf(id, property.elementClass) }
            ?.mapValues { ObjectValue(it.value) }
        else -> null
    } ?: return null
    return DictionaryValue(values, property.elementBuiltin, property.elementClass)
}

/**
 * The references that an exported property holds.
 *
 * A `RefCounted` value reaching a Kotlin field has to be *held* by that field, or the resource dies while the
 * property still names it — criterion ①, where the caller drops its last reference and the property is the thing
 * keeping the object alive. The engine's own copy does not help: the reference that
 * `get_variant_from_type_constructor(OBJECT)` takes belongs to the Variant that carried it and goes when that
 * Variant is destroyed, so a property would hold a borrowed pointer, which is the bug class
 * [godot.scripting.RefCounted] documents for wrappers.
 *
 * The order [take] and [swap] are called in is the design rather than an implementation detail:
 *  1. read the incoming value ([readPropertyValue]) — a refusal here costs nothing;
 *  2. [take] a reference on every `RefCounted` the value names, rolling back what it took if any one fails;
 *  3. write the field, and give the new leases back if the write refuses the value;
 *  4. [swap] the leases into place, then release the ones it replaces.
 *
 * New-before-old is what makes re-assigning the same resource harmless (criterion ②): that object's count goes 1→2
 * inside [take] and back 2→1 inside [swap], so it never reaches zero, never dies between the two, and the number of
 * leases the property holds stays at one however many times the same resource is written. A refused write never
 * reaches step 4 either, so the old value *and* its reference both survive — which is the other half of the same
 * sentence, and the reason [swap] is not simply called before `property.write`.
 *
 * Plain `Node`s appear nowhere in this because they have no reference count to take: a node property is an
 * *ownership* question that the scene file answers (criterion ③ saves a `NodePath` and the loader resolves it into
 * the new scene), not a refcount one.
 *
 * **There are two ways a field changes, and only one of them is a `set` call.** Steps 1-4 above run on the engine's
 * channel. The other one is the user's own Kotlin — `style = other`, `style = null`, `pack = listOf(a, b)` inside a
 * method body — which is an ordinary field write that no callback announces, because the field lives in the user's
 * class and this binding has no compiler plugin to rewrite its accessors. [reconcile] is the answer for that path:
 * it runs at the *end of every dispatch into user code* and puts the leases back in agreement with what the fields
 * now name, using the same [take]-and-release machinery the engine channel uses. One ownership rule, two entry
 * points, and no per-property hand-written setter — which is also why it is a diff rather than a "release all, take
 * all": a resource that survives the call keeps its existing ticket and never spends a moment unheld.
 */
internal object PropertyRefs {
    /** The reference-counted ids inside [value] — one per element for a container, none for a node or a scalar. */
    private fun refCountedIds(value: PropValue): List<Long> {
        val ids = when (value) {
            is ObjectValue -> listOf(value.instanceId)
            is ArrayValue -> value.items.mapNotNull { (it as? ObjectValue)?.instanceId }
            is DictionaryValue -> value.entries.values.mapNotNull { (it as? ObjectValue)?.instanceId }
            else -> return emptyList()
        }
        return ids.filter { it != 0L && NodeAccess.isRefCounted(it) }
    }

    /**
     * Take one reference per `RefCounted` in [value] and return the tickets, or null after rolling back its own.
     *
     * Nothing here may throw: this runs between the engine's `Object::set` and the script's own field write, and 4.8
     * has no exception channel on either side — which is why the registration goes through
     * [godot.binding.OwnedRefs.registerIdentity] instead of the checked `register`, and why a failure is an answer
     * (`prop_lease_fail`, then a refused set) rather than an exception.
     */
    fun take(state: ScriptObject, value: PropValue): List<Long>? {
        val ids = refCountedIds(value)
        if (ids.isEmpty()) return emptyList()
        val owner = state.scriptUser
        if (owner == null) {
            // No identity to hold against. A lease with no owner could never be given back — siFree releases by
            // owner identity — so taking the reference here would turn one refused set into a process-lifetime leak.
            KotlinScriptType.count("prop_lease_fail")
            return null
        }
        val identity = owner.referenceIdentity
        val tickets = ArrayList<Long>(ids.size)
        for (id in ids) {
            val pointer = RefCountBridge.pointerOf(id)
            if (pointer == null || !RefCountBridge.reference(pointer)) {
                // The object died in the window between the read and the take, and `reference()` reports that by
                // returning false without touching the count (core/object/ref_counted.cpp:74-88).
                KotlinScriptType.count("prop_lease_fail")
                tickets.forEach { OwnedRefs.release(it) }
                return null
            }
            tickets.add(OwnedRefs.registerIdentity(identity, id))
        }
        return tickets
    }

    /** Hand back leases that were taken but never installed, because the write refused the value. */
    fun giveBack(tickets: List<Long>) {
        tickets.forEach { OwnedRefs.release(it) }
    }

    /** Install [fresh] as this property's leases, then release the ones it replaces. */
    fun swap(state: ScriptObject, name: String, fresh: List<Long>) {
        val previous = withBindingLock {
            val detached = state.propertyLeases.remove(name)
            if (fresh.isNotEmpty()) state.propertyLeases[name] = fresh.toMutableList()
            detached
        }
        // `unreference` is an engine call that can free the object and reenter the language, so the release runs
        // after the lock is gone — the rule [godot.binding.OwnedRefs.releaseAll] follows for the same reason.
        previous?.forEach { OwnedRefs.release(it) }
    }

    /**
     * Put [state]'s leases back in agreement with what its fields name *now*, for the properties that can hold a
     * reference at all.
     *
     * This is the Kotlin-side write path's half of the ownership rule. A field write inside a method body reaches no
     * callback, so the leases this object took on the engine's behalf go stale the moment the user assigns:
     * `style = null` leaves a reference held on a resource the property no longer names, and `style = other` leaves
     * the *old* one held while the new one is held by nobody but the caller's local. Both were only ever corrected by
     * [godot.binding.OwnedRefs.releaseAll] when the instance died, which is a leak for the whole life of the host and
     * a use-after-free window for the replacement.
     *
     * The diff, per property:
     *  1. read the field back through the **same generated accessor** `siGet` uses, so the two channels cannot
     *     disagree about what the property holds — nothing here re-implements a read;
     *  2. [refCountedIds] turns that value into the multiset of live reference-counted ids it names (a multiset,
     *     because a container may name one resource twice and [take] owes it two references, exactly as the engine
     *     channel does);
     *  3. match the tickets already held against that multiset by their handle id: a ticket whose id is still named
     *     is **kept**, so a resource that survives the call is never released and re-taken and never spends a moment
     *     unheld — the same guarantee [swap]'s new-before-old order buys on the engine channel;
     *  4. take a fresh reference for every name left unmatched, then release every ticket left unmatched.
     *
     * Take-before-release is what makes step 4 safe even when the counts shrink: the kept ticket already covers a
     * still-named id, so releasing the surplus cannot drop a live resource to zero.
     *
     * Granularity, stated plainly because it is the one thing this shape cannot do better: the agreement is restored
     * at the **end of the dispatch**, not at the instant of the assignment. There is no compiler plugin here, and the
     * field belongs to the user's class, so "immediately" means "before control returns to the engine" — bounded by
     * the call, not by the host's lifetime. A write made through an alias that outlives the call is picked up by the
     * next one.
     *
     * Runs outside [BindingLock] and makes engine calls ([NodeAccess.isRefCounted], `RefCounted.reference`,
     * `unreference` through [OwnedRefs.release]), which is why the map edits are the only locked regions and the
     * releases happen after them. Nothing here may throw out to a C boundary; the caller wraps it in
     * [godot.binding.userBoundary].
     */
    fun reconcile(state: ScriptObject, properties: List<ScriptProperty>) {
        if (properties.isEmpty()) return
        val owner = state.scriptUser ?: return
        val identity = owner.referenceIdentity
        for (property in properties) {
            val name = property.name
            val current = property.read(state)
            if (current == null) {
                // No generated accessor answers null for the three reference shapes, so this is a table this build
                // did not produce — counted rather than silently skipped, because a silent skip is a lease that
                // never comes back.
                KotlinScriptType.count("prop_reconcile_skip")
                continue
            }
            val named = HashMap<Long, Int>()
            for (id in refCountedIds(current)) named[id] = (named[id] ?: 0) + 1
            val held = withBindingLock { state.propertyLeases[name]?.toList() } ?: emptyList()
            if (held.isEmpty() && named.isEmpty()) continue
            val keep = ArrayList<Long>(held.size)
            val drop = ArrayList<Long>()
            for (ticket in held) {
                val id = OwnedRefs.handleIdOf(ticket)
                val left = if (id == null) 0 else named[id] ?: 0
                if (id != null && left > 0) {
                    named[id] = left - 1
                    keep.add(ticket)
                } else {
                    drop.add(ticket)
                    KotlinScriptType.count("prop_reconcile_drop")
                }
            }
            val fresh = ArrayList<Long>()
            for (id in named.keys) {
                val wanted = named[id] ?: 0
                for (repeat in 0 until wanted) {
                    val pointer = RefCountBridge.pointerOf(id)
                    if (pointer == null || !RefCountBridge.reference(pointer)) {
                        // The field names an object that is gone or a `reference` the engine refused. There is no
                        // lease to install and nothing to roll back — the tickets already taken this round stay,
                        // because they belong to names the property does still hold.
                        KotlinScriptType.count("prop_reconcile_fail")
                        continue
                    }
                    fresh.add(OwnedRefs.registerIdentity(identity, id))
                    KotlinScriptType.count("prop_reconcile_take")
                }
            }
            if (fresh.isEmpty() && drop.isEmpty()) continue
            withBindingLock {
                val installed = keep.size + fresh.size
                if (installed == 0) state.propertyLeases.remove(name)
                else state.propertyLeases[name] = (keep + fresh).toMutableList()
            }
            // After the lock, for the reason [swap] gives: `unreference` can free the resource and reenter.
            drop.forEach { OwnedRefs.release(it) }
        }
    }
}
/**
 * Reads the declared type, allowing only lossless INT -> FLOAT conversion. String parsing and
 * FLOAT -> INT narrowing are deliberately rejected; Inspector range hints are not validators.
 */
internal fun readPropValue(slot: GDExtensionConstVariantPtr?, want: GDExtensionVariantType): PropValue? {
    val actual = variantTypeOf(slot) ?: return null
    if (want == GDEXTENSION_VARIANT_TYPE_FLOAT && actual == GDEXTENSION_VARIANT_TYPE_INT) {
        val integer = variantReadInt(slot) ?: return null
        // Keep integer-to-double conversion lossless for every accepted integer.
        if (integer !in -9007199254740992L..9007199254740992L) return null
        return FloatValue(integer.toDouble())
    }
    if (actual != want) return null
    return when (want) {
        GDEXTENSION_VARIANT_TYPE_FLOAT -> variantReadFloat(slot)?.takeIf { it.isFinite() }?.let { FloatValue(it) }
        GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(slot)?.let { IntValue(it) }
        GDEXTENSION_VARIANT_TYPE_STRING -> variantText(slot)?.let { StringValue(it) }
        GDEXTENSION_VARIANT_TYPE_BOOL -> {
            val constructor = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_BOOL) ?: return null
            memScoped {
                val encoded = alloc<UByteVar>()
                constructor.invoke(encoded.ptr, slot)
                BoolValue(encoded.value.toInt() != 0)
            }
        }
        else -> null
    }
}

/**
 * Reads a FLOAT out of a Variant. FLOAT's `PtrToArg::EncodeT` is `double` (§3.1 width table), so the
 * destination is 8 bytes and `get_variant_to_type_constructor(FLOAT)` is the whole job.
 */
internal fun variantReadFloat(slot: GDExtensionConstVariantPtr?): Double? {
    if (slot == null) return null
    val fromVariant = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_FLOAT) ?: return null
    return memScoped {
        val out = alloc<DoubleVar>()
        fromVariant.invoke(out.ptr, slot)
        out.value
    }
}

/** INT's `EncodeT` is int64, so the same 8-byte discipline applies. */
internal fun variantReadInt(slot: GDExtensionConstVariantPtr?): Long? {
    if (slot == null) return null
    val fromVariant = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_INT) ?: return null
    return memScoped {
        val out = alloc<LongVar>()
        fromVariant.invoke(out.ptr, slot)
        out.value
    }
}

internal fun variantWriteFloat(slot: GDExtensionVariantPtr?, value: Double): Boolean {
    if (slot == null) return false
    val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_FLOAT) ?: return false
    memScoped {
        val source = alloc<DoubleVar>().also { it.value = value }
        toVariant.invoke(slot, source.ptr)
    }
    return true
}

/**
 * The `GDExtensionPropertyInfo` array for one script class, built once and kept for the process lifetime.
 *
 * The engine copies every element into its own `PropertyInfo` (`p_list->push_back(PropertyInfo(pinfo[i]))`,
 * [core/object/script_language_extension.h:824-827](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L824))
 * and then calls `free_property_list_func(instance, pinfo, pcount)`
 * ([same file:829-831](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L829)).
 * A permanent table satisfies that contract — the list only has to stay valid until the free callback, and
 * freeing nothing there is honest as long as the storage is never reallocated. The count drives the loop;
 * there is no null sentinel on this path, and the `pcount > 0` class-category block in the same function is
 * TOOLS-only, so leaving `get_class_category_func` null makes the engine push `Script::get_class_category()`
 * instead of reading from us.
 *
 * `class_name` is the property's own engine class — empty for a scalar, `Node2D` for a node reference,
 * `LabelSettings` for a resource — and `hint_string` either an empty String, the property's own range text, or the
 * container element spelling; all are allocated here and live as long as the table.
 *
 * The class name is not decoration on either consumer. The Inspector's object filter reads it to decide what a
 * droppable reference may be, and `ScriptInstanceExtension`'s property list is what `Object::get_property_list`
 * appends, so GDScript's own `@export` metadata publishes it (a `LabelSettings` export answers
 * `class_name=LabelSettings`) and an empty answer here would advertise a shape GDScript properties do not have.
 */
internal class PropertyInfoTable(private val properties: List<ScriptProperty>) {
    private val nameRefs = properties.map { makeStringName(it.name) }
    private val classRefs = properties.map { makeStringName(it.className) }
    private val hintStrings: List<GDExtensionStringPtr> = properties.map { internedString(it.hintString) }
    val count: UInt = properties.size.toUInt()
    val array: CArrayPointer<GDExtensionPropertyInfo> =
        nativeHeap.allocArray<GDExtensionPropertyInfo>(properties.size.coerceAtLeast(1))

    init {
        for (index in properties.indices) {
            val property = properties[index]
            val slot = array[index]
            slot.type = property.type
            slot.name = nameRefs[index].address
            slot.class_name = classRefs[index].address
            slot.hint = property.hint
            slot.hint_string = hintStrings[index]
            slot.usage = property.usage
        }
    }
}

/**
 * Process-lifetime Godot `String` storage, for `hint_string` and anything else the engine only ever reads
 * through a pointer. `emptyString()` already covers the empty case.
 *
 * Locked for the same reason and with the same single exception as `cachedStringName`: the table is shared by
 * every script class, `PropertyInfoTable` builds it lazily so the first write can land on whichever thread
 * asked for a property list, and 4.8 gives us no `string_destroy` proc to hand the loser of a race back. The
 * engine call inside the region runs once per distinct hint string.
 */
private val internedStrings = HashMap<String, GDExtensionStringPtr>()

internal fun internedString(value: String): GDExtensionStringPtr {
    if (value.isEmpty()) return emptyString()
    return withBindingLock {
        internedStrings.getOrPut(value) {
            val variable = nativeHeap.alloc<COpaquePointerVar>()
            stringConstructUtf8(variable.ptr, value.encodeToByteArray())
            variable.ptr
        }
    }
}

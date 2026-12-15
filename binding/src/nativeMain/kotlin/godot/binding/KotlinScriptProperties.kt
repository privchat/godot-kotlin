@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.NodePath
import godot.scripting.PackedByteArray
import godot.scripting.PackedFloat64Array
import godot.scripting.PackedFloat32Array
import godot.scripting.PackedStringArray
import godot.scripting.PackedInt32Array
import godot.scripting.PackedInt64Array
import godot.scripting.PackedColorArray
import godot.scripting.PackedVector2Array
import godot.scripting.PackedVector3Array
import godot.scripting.PackedVector4Array
import godot.scripting.StringName
import godot.scripting.Vector2
import godot.scripting.Vector2i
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
 * keys are STRING unless [intDictionaryKeys] selects the storage-only integer-keyed enum dictionary.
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
    val intDictionaryKeys: Boolean = false,
    /** P5-23 — the declared node elements are nullable: an empty slot is accepted as a null element. */
    val elementNullable: Boolean = false,
    /** P5-24 — the 1-based line of the `@Export` declaration in its `.kt`, or 0 when unknown. */
    val line: Int = 0,
    /** Matrix 2.4 — the `res://` path of the script file that declares it (the Inspector's per-script section). */
    val ownerPath: String = "",
    /**
     * P3-2d/P3-2e — the *engine* class an incoming object is tested against. Defaults to [className]; a script-class
     * export publishes its global name (`KotlinItem`) as [className], which `ClassDB` does not know, so the generator
     * names the script's engine base here and the generated write checks the script itself.
     */
    val checkClass: String = className,
    /**
     * P3-2d — set by the generator for every reference-bearing export whose declared class is not spelled
     * `RefCounted` (`Texture2D?`, `PackedScene?`, `KotlinItem?`), so the prefilter below stays exact.
     */
    val refBearing: Boolean = false,
    val completionType: String? = null,
    val integerDomain: LongRange? = null,
    val customGetter: Boolean = false,
) {
    /**
     * Whether this property's *declared* type can name a `RefCounted`, which is the only thing that can owe a
     * reference — and therefore the only thing [godot.binding.PropertyRefs.reconcile] has to read back.
     *
     * The declared spelling decides it because the set of exportable object spellings is closed: the generator
     * recognises exactly `Node`, `Node2D` and `RefCounted` as object export types
     * ([binding/script-tables.gradle.kts:383](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/script-tables.gradle.kts#L377)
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
        get() = refBearing || className == "RefCounted" || elementClass == "RefCounted"
}

/** The value side of the boundary. `type` is what the engine's `Variant` will report. */
internal sealed class PropValue(val type: GDExtensionVariantType) {
    abstract fun writeInto(slot: GDExtensionVariantPtr?): Boolean
}

/**
 * P5-36 — a method Callable (`Callable(owner, method)`), the value of an `@ExportToolButton` property. Built with the
 * engine's own two-argument CALLABLE constructor, so the button calls the method through the ordinary script dispatch.
 */
internal class MethodCallableValue(val objectId: Long, val method: String) : PropValue(GDEXTENSION_VARIANT_TYPE_CALLABLE) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean {
        if (slot == null || objectId == 0L) return false
        val construct = Gd.variantConstruct ?: return false
        return memScoped {
            val target = CValue.Instance(objectId).build(this) ?: return@memScoped false
            val name = CValue.Name(method).build(this) ?: run { target.destroy(); return@memScoped false }
            val argv = allocArray<GDExtensionConstVariantPtrVar>(2).also { it[0] = target.pointer; it[1] = name.pointer }
            val callError = alloc<GDExtensionCallError>()
            construct.invoke(GDEXTENSION_VARIANT_TYPE_CALLABLE, slot, argv, 2, callError.ptr)
            target.destroy()
            name.destroy()
            callError.error == GDEXTENSION_CALL_OK
        }
    }
}

/**
 * Matrix 1.13 (P5-92) — an exported `Callable?`, published as CALLABLE exactly as GDScript publishes
 * `@export var c: Callable` (BUILTIN export: type 25, no hint).
 *
 * Two directions in one value. Read side: [held] is the field's callable, written back as the Variant it came from;
 * `null` (or a callable that is gone) is written as the empty `Callable()`, which is what an unset GDScript export
 * reads as. Write side: [source] is the incoming Variant, alive only for the `siSet` that read it — the generated
 * write copies it into a slot owned by the instance (`CallableBridge.holdVariant`) before `siSet` returns, so the
 * pointer is never kept. An empty `Callable()` or NIL arrives as `source == null`, i.e. `null`.
 */
internal class CallableValue(val held: godot.scripting.Callable?, val source: GDExtensionConstVariantPtr? = null) :
    PropValue(GDEXTENSION_VARIANT_TYPE_CALLABLE) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean {
        if (slot == null) return false
        if (held != null && CallableBridge.writeVariant(slot, held)) return true
        return variantWriteEmpty(slot, GDEXTENSION_VARIANT_TYPE_CALLABLE)
    }
}

/**
 * Matrix 1.13 (P5-92) — an exported `GodotSignal?`, published as SIGNAL (`@export var s: Signal`, type 26). A
 * Signal names an object and a name and has no lifetime, so both directions are plain values; `null` is the empty
 * `Signal()` and an empty Signal arrives as `null`.
 */
internal class SignalValue(val value: godot.scripting.GodotSignal?) : PropValue(GDEXTENSION_VARIANT_TYPE_SIGNAL) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean {
        if (slot == null) return false
        if (value != null && !value.isNull && SignalBridge.write(slot, value)) return true
        return variantWriteEmpty(slot, GDEXTENSION_VARIANT_TYPE_SIGNAL)
    }
}

/** The default-constructed Variant of [type] (`Callable()`, `Signal()`), through the engine's zero-argument constructor. */
internal fun variantWriteEmpty(slot: GDExtensionVariantPtr?, type: GDExtensionVariantType): Boolean {
    if (slot == null) return false
    val construct = Gd.variantConstruct ?: return false
    return memScoped {
        val callError = alloc<GDExtensionCallError>()
        construct.invoke(type, slot, null, 0, callError.ptr)
        callError.error == GDEXTENSION_CALL_OK
    }
}

/** `Variant::booleanize`, which for a CALLABLE/SIGNAL is `!is_null()` (variant.cpp `is_zero`). */
internal fun variantTruthy(slot: GDExtensionConstVariantPtr?): Boolean {
    if (slot == null) return false
    return (Gd.variantBooleanize?.invoke(slot)?.toInt() ?: 0) != 0
}

/** P5-27 — an exported `StringName`: written as a real STRING_NAME Variant. */
internal class StringNameValue(val value: godot.scripting.StringName) : PropValue(GDEXTENSION_VARIANT_TYPE_STRING_NAME) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean = variantWriteStringName(slot, value.text)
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

    fun nullableLongs(): List<Long?>? {
        return items.map { it.readNullableScalar({ value -> (value as? IntValue)?.value }) { return null } }
    }

    fun nullableDoubles(): List<Double?>? {
        return items.map { it.readNullableScalar({ value -> (value as? FloatValue)?.value }) { return null } }
    }

    /** The elements as `Double`s; [godot.binding.readPropertyValue] already widened what it accepted. */
    fun doubles(): List<Double>? = every { (it as? FloatValue)?.value }

    /** The elements as `Boolean`s. */
    fun booleans(): List<Boolean>? = every { (it as? BoolValue)?.value }

    fun nullableBooleans(): List<Boolean?>? {
        return items.map { it.readNullableScalar({ value -> (value as? BoolValue)?.value }) { return null } }
    }

    /** The elements as text. */
    fun texts(): List<String>? = every { (it as? StringValue)?.value }

    fun nullableStrings(): List<String?>? {
        return items.map { it.readNullableScalar({ value -> (value as? StringValue)?.value }) { return null } }
    }

    /** P5-28 — the elements as StringNames. */
    fun stringNames(): List<godot.scripting.StringName>? = every { (it as? StringNameValue)?.value }

    fun nullableStringNames(): List<StringName?>? {
        return items.map { it.readNullableScalar({ value -> (value as? StringNameValue)?.value }) { return null } }
    }

    fun nullableNodePaths(): List<NodePath?>? {
        return items.map { it.readNullableScalar({ value -> (value as? NodePathValue)?.value }) { return null } }
    }

    fun nullableVector2s(): List<Vector2?>? {
        return items.map { it.readNullableScalar({ value -> (value as? Vector2Value)?.value }) { return null } }
    }

    fun nullableVector2is(): List<Vector2i?>? {
        return items.map { it.readNullableScalar({ value -> (value as? Vector2iValue)?.value }) { return null } }
    }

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
    val typedStringKeys: Boolean = false,
) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    /** [ArrayValue.writeInto]'s two-step, over `CValue.Entries`. */
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean {
        if (slot == null) return false
        val pairs = entries.map { (key, value) ->
            key to (value.toContainerElement() ?: return false)
        }
        val duplicate = Gd.variantDuplicate ?: return false
        return memScoped {
            val value = CValue.Entries(pairs, valueBuiltin, valueClass, typedStringKeys).build(this) ?: return@memScoped false
            duplicate.invoke(value.pointer, slot, 0u.toUByte())
            value.destroy()
            true
        }
    }

    /** The values as `Long`s, or null for the first entry that is not one. */
    fun longMap(): Map<String, Long>? = every { (it as? IntValue)?.value }

    fun nullableLongMap(): Map<String, Long?>? {
        return entries.mapValues { (_, item) -> item.readNullableScalar({ (it as? IntValue)?.value }) { return null } }
    }

    fun nullableDoubleMap(): Map<String, Double?>? {
        return entries.mapValues { (_, item) -> item.readNullableScalar({ (it as? FloatValue)?.value }) { return null } }
    }

    /** The values as `Double`s. */
    fun doubleMap(): Map<String, Double>? = every { (it as? FloatValue)?.value }

    /** The values as `Boolean`s. */
    fun booleanMap(): Map<String, Boolean>? = every { (it as? BoolValue)?.value }

    fun nullableBooleanMap(): Map<String, Boolean?>? {
        return entries.mapValues { (_, item) -> item.readNullableScalar({ (it as? BoolValue)?.value }) { return null } }
    }

    /** The values as text. */
    fun textMap(): Map<String, String>? = every { (it as? StringValue)?.value }

    fun nullableStringMap(): Map<String, String?>? {
        return entries.mapValues { (_, item) -> item.readNullableScalar({ (it as? StringValue)?.value }) { return null } }
    }

    /** P5-28 — the values as StringNames. */
    fun stringNameMap(): Map<String, godot.scripting.StringName>? = every { (it as? StringNameValue)?.value }

    fun nullableStringNameMap(): Map<String, StringName?>? {
        return entries.mapValues { (_, item) -> item.readNullableScalar({ (it as? StringNameValue)?.value }) { return null } }
    }

    fun nullableNodePathMap(): Map<String, NodePath?>? {
        return entries.mapValues { (_, item) -> item.readNullableScalar({ (it as? NodePathValue)?.value }) { return null } }
    }

    fun nullableVector2Map(): Map<String, Vector2?>? {
        return entries.mapValues { (_, item) -> item.readNullableScalar({ (it as? Vector2Value)?.value }) { return null } }
    }

    fun nullableVector2iMap(): Map<String, Vector2i?>? {
        return entries.mapValues { (_, item) -> item.readNullableScalar({ (it as? Vector2iValue)?.value }) { return null } }
    }

    /** The values' instance ids — what a `Map<String, Node>` or `Map<String, RefCounted>` property is stored as. */
    fun objectMap(): Map<String, Long>? = every { (it as? ObjectValue)?.instanceId }

    private fun <T> every(rule: (PropValue) -> T?): Map<String, T>? {
        val out = LinkedHashMap<String, T>(entries.size)
        for ((key, value) in entries) out[key] = rule(value) ?: return null
        return out
    }
}

private inline fun <T> PropValue.readNullableScalar(read: (PropValue) -> T?, refuse: () -> Nothing): T? =
    if (this is ObjectValue && instanceId == 0L) null else read(this) ?: refuse()

private fun nullableIntegerPropertyElement(item: Long?): PropValue = item?.let(::IntValue) ?: ObjectValue(0L)

private fun nullableDoublePropertyElement(item: Double?): PropValue = item?.let(::FloatValue) ?: ObjectValue(0L)

private fun nullableBooleanPropertyElement(item: Boolean?): PropValue = item?.let(::BoolValue) ?: ObjectValue(0L)

private fun nullableStringPropertyElement(item: String?): PropValue = item?.let(::StringValue) ?: ObjectValue(0L)

private fun nullableStringNamePropertyElement(item: StringName?): PropValue = item?.let(::StringNameValue) ?: ObjectValue(0L)

private fun nullableNodePathPropertyElement(item: NodePath?): PropValue = item?.let(::NodePathValue) ?: ObjectValue(0L)

private fun nullableVector2PropertyElement(item: Vector2?): PropValue = item?.let(::Vector2Value) ?: ObjectValue(0L)

private fun nullableVector2iPropertyElement(item: Vector2i?): PropValue = item?.let(::Vector2iValue) ?: ObjectValue(0L)

/** Variant elements keep the exact positions of both INT and NIL. */
/** Convert each present cell once so an oversized value can never wrap into a Variant INT. */
internal fun nullableULongListForVariant(items: List<ULong?>): List<Long?>? =
    items.map { item ->
        item?.let {
            if (it > Long.MAX_VALUE.toULong()) return null
            it.toLong()
        }
    }

internal fun <K> nullableULongMapForVariant(entries: Map<K, ULong?>): Map<K, Long?>? =
    entries.mapValues { (_, item) ->
        item?.let {
            if (it > Long.MAX_VALUE.toULong()) return null
            it.toLong()
        }
    }

internal fun nullableIntegerArrayValue(items: List<Long?>): ArrayValue =
    ArrayValue(items.map(::nullableIntegerPropertyElement))

internal fun nullableDoubleArrayValue(items: List<Double?>): ArrayValue =
    ArrayValue(items.map(::nullableDoublePropertyElement))

internal fun nullableBooleanArrayValue(items: List<Boolean?>): ArrayValue =
    ArrayValue(items.map(::nullableBooleanPropertyElement))

internal fun nullableStringArrayValue(items: List<String?>): ArrayValue =
    ArrayValue(items.map(::nullableStringPropertyElement))

internal fun nullableStringNameArrayValue(items: List<StringName?>): ArrayValue =
    ArrayValue(items.map(::nullableStringNamePropertyElement))

internal fun nullableNodePathArrayValue(items: List<NodePath?>): ArrayValue =
    ArrayValue(items.map(::nullableNodePathPropertyElement))

internal fun nullableVector2ArrayValue(items: List<Vector2?>): ArrayValue =
    ArrayValue(items.map(::nullableVector2PropertyElement))

internal fun nullableVector2iArrayValue(items: List<Vector2i?>): ArrayValue =
    ArrayValue(items.map(::nullableVector2iPropertyElement))

/** String keys remain typed even though INT and NIL require Variant values. */
internal fun nullableStringIntegerDictionaryValue(entries: Map<String, Long?>): DictionaryValue =
    DictionaryValue(entries.mapValues { (_, item) -> nullableIntegerPropertyElement(item) }, typedStringKeys = true)

internal fun nullableStringDoubleDictionaryValue(entries: Map<String, Double?>): DictionaryValue =
    DictionaryValue(entries.mapValues { (_, item) -> nullableDoublePropertyElement(item) }, typedStringKeys = true)

internal fun nullableStringBooleanDictionaryValue(entries: Map<String, Boolean?>): DictionaryValue =
    DictionaryValue(entries.mapValues { (_, item) -> nullableBooleanPropertyElement(item) }, typedStringKeys = true)

internal fun nullableStringStringDictionaryValue(entries: Map<String, String?>): DictionaryValue =
    DictionaryValue(entries.mapValues { (_, item) -> nullableStringPropertyElement(item) }, typedStringKeys = true)

internal fun nullableStringStringNameDictionaryValue(entries: Map<String, StringName?>): DictionaryValue =
    DictionaryValue(entries.mapValues { (_, item) -> nullableStringNamePropertyElement(item) }, typedStringKeys = true)

internal fun nullableStringNodePathDictionaryValue(entries: Map<String, NodePath?>): DictionaryValue =
    DictionaryValue(entries.mapValues { (_, item) -> nullableNodePathPropertyElement(item) }, typedStringKeys = true)

internal fun nullableStringVector2DictionaryValue(entries: Map<String, Vector2?>): DictionaryValue =
    DictionaryValue(entries.mapValues { (_, item) -> nullableVector2PropertyElement(item) }, typedStringKeys = true)

internal fun nullableStringVector2iDictionaryValue(entries: Map<String, Vector2i?>): DictionaryValue =
    DictionaryValue(entries.mapValues { (_, item) -> nullableVector2iPropertyElement(item) }, typedStringKeys = true)

/** Storage-only integer-keyed engine enum values, with a typed dictionary on each read or revert. */
internal class IntKeyIntegerDictionaryValue(
    val entries: Map<Long, Long?>, private val nullableValues: Boolean = false,
) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean = writePropertyContainer(slot) {
        val valueType = if (nullableValues) GDEXTENSION_VARIANT_TYPE_NIL else GDEXTENSION_VARIANT_TYPE_INT
        buildIntKeyLongDictionary(this, entries, valueType)
    }
}

/** Typed INT keys and only FLOAT/NIL values, held in an independent storage snapshot. */
internal class IntKeyDoubleDictionaryValue(val entries: Map<Long, Double?>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableDoubleDictionary(this, entries) }
}

/** Typed INT keys and only BOOL/NIL values. */
internal class IntKeyBooleanDictionaryValue(val entries: Map<Long, Boolean?>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableBooleanDictionary(this, entries) }
}

/** Typed INT keys and text/NIL values. */
internal class IntKeyStringDictionaryValue(val entries: Map<Long, String?>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableStringDictionary(this, entries) }
}

/** Typed INT keys and actual STRING_NAME/NIL values. */
internal class IntKeyStringNameDictionaryValue(val entries: Map<Long, StringName?>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableStringNameDictionary(this, entries) }
}

internal class IntKeyNodePathDictionaryValue(val entries: Map<Long, NodePath?>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableNodePathDictionary(this, entries) }
}

internal class IntKeyVector2DictionaryValue(val entries: Map<Long, Vector2?>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableVector2Dictionary(this, entries) }
}

internal class IntKeyVector2iDictionaryValue(val entries: Map<Long, Vector2i?>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableVector2iDictionary(this, entries) }
}

internal class IntRowsValue(val value: List<List<Int>>) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntRows(this, value) }
}

internal class NullableIntRowsValue(val value: List<List<Int?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableIntRows(this, value) }
}

/** Bounded storage snapshot for a nested floating-point row export. Every engine read rebuilds independent rows. */
internal class DoubleRowsValue(val value: List<List<Double>>) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    override fun writeInto(slot: GDExtensionTypePtr?) =
        writePropertyContainer(slot) { buildDoubleRows(this, value) }
}

internal class NullableDoubleRowsValue(val value: List<List<Double?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    override fun writeInto(slot: GDExtensionTypePtr?) =
        writePropertyContainer(slot) { buildNullableDoubleRows(this, value) }
}

internal class BooleanRowsValue(val value: List<List<Boolean>>) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildBooleanRows(this, value) }
}

internal class PackedVector2RowsValue(val value: List<List<Vector2>>) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedVector2Rows(this, value) }
}

internal class PackedColorMapValue(val value: Map<String, PackedColorArray>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedColorMap(this, value) }
}

internal class PackedVector2MapValue(val value: Map<String, PackedVector2Array>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedVector2Map(this, value) }
}

internal class PackedVector3MapValue(val value: Map<String, PackedVector3Array>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedVector3Map(this, value) }
}

internal class NamedPackedByteMapValue(val value: Map<StringName, PackedByteArray>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedByteMap(this, value) }
}

internal class NamedPackedInt32MapValue(val value: Map<StringName, PackedInt32Array>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedInt32Map(this, value) }
}

internal class NamedPackedInt64MapValue(val value: Map<StringName, PackedInt64Array>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedInt64Map(this, value) }
}

internal class NamedPackedFloat32MapValue(val value: Map<StringName, PackedFloat32Array>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedFloat32Map(this, value) }
}

internal class NamedPackedFloat64MapValue(val value: Map<StringName, PackedFloat64Array>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedFloat64Map(this, value) }
}

internal class NamedPackedStringMapValue(val value: Map<StringName, PackedStringArray>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedStringMap(this, value) }
}

internal class NamedResourceMapValue(
    val entries: Map<StringName, Long>, val className: String, val nullable: Boolean,
) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedResourceMap(this, entries, className, nullable) }
}

internal class PathResourceMapValue(
    val entries: Map<NodePath, Long>, val className: String, val nullable: Boolean,
) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPathResourceMap(this, entries, className, nullable) }
}

internal class ResourceGroupsValue<K : Any, L : Any>(
    val entries: Map<K, Map<L, Long>>, val shape: ResourceGroupShape<K, L>,
) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    fun read(slot: GDExtensionConstVariantPtr?): ResourceGroupsValue<K, L>? =
        shape.read(slot)?.let { ResourceGroupsValue(it, shape) }

    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { shape.build(this, entries) }
}

internal class ResourceRowsValue<K : Any>(
    val entries: Map<K, List<Long>>, val shape: ResourceRowShape<K>,
) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    fun read(slot: GDExtensionConstVariantPtr?): ResourceRowsValue<K>? =
        shape.read(slot)?.let { ResourceRowsValue(it, shape) }

    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { shape.build(this, entries) }
}

internal class PathPackedVector3MapValue(val value: Map<NodePath, PackedVector3Array>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPathPackedVector3Map(this, value) }
}

internal class PathPackedInt32GroupsValue(val value: Map<NodePath, List<PackedInt32Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPathPackedInt32Groups(this, value) }
}

internal class PathPackedVector2MapValue(val value: Map<NodePath, PackedVector2Array>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPathPackedVector2Map(this, value) }
}

internal class PathPackedColorMapValue(val value: Map<NodePath, PackedColorArray>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPathPackedColorMap(this, value) }
}

internal class NamedPackedVector2MapValue(val value: Map<StringName, PackedVector2Array>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedVector2Map(this, value) }
}

internal class NamedPackedVector3MapValue(val value: Map<StringName, PackedVector3Array>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedVector3Map(this, value) }
}

internal class NamedPackedVector4MapValue(val value: Map<StringName, PackedVector4Array>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedVector4Map(this, value) }
}

internal class NamedPackedColorMapValue(val value: Map<StringName, PackedColorArray>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedColorMap(this, value) }
}

internal class PackedVector2GroupsValue(val value: Map<String, List<PackedVector2Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedVector2Groups(this, value) }
}

internal class PackedVector4GroupsValue(val value: Map<String, List<PackedVector4Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedVector4Groups(this, value) }
}

internal class PackedColorGroupsValue(val value: Map<String, List<PackedColorArray>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedColorGroups(this, value) }
}

internal class PackedFloat32GroupsValue(val value: Map<String, List<PackedFloat32Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedFloat32Groups(this, value) }
}

internal class PackedFloat64GroupsValue(val value: Map<String, List<PackedFloat64Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedFloat64Groups(this, value) }
}

internal class PackedInt32GroupsValue(val value: Map<String, List<PackedInt32Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedInt32Groups(this, value) }
}

internal class PackedInt64GroupsValue(val value: Map<String, List<PackedInt64Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedInt64Groups(this, value) }
}

internal class PackedStringGroupsValue(val value: Map<String, List<PackedStringArray>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedStringGroups(this, value) }
}

internal class PackedByteGroupsValue(val value: Map<String, List<PackedByteArray>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedByteGroups(this, value) }
}

internal class NamedPackedByteGroupsValue(val value: Map<StringName, List<PackedByteArray>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedByteGroups(this, value) }
}

internal class NamedPackedInt32GroupsValue(val value: Map<StringName, List<PackedInt32Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedInt32Groups(this, value) }
}

internal class NamedPackedInt64GroupsValue(val value: Map<StringName, List<PackedInt64Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedInt64Groups(this, value) }
}

internal class NamedPackedFloat32GroupsValue(val value: Map<StringName, List<PackedFloat32Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedFloat32Groups(this, value) }
}

internal class NamedPackedFloat64GroupsValue(val value: Map<StringName, List<PackedFloat64Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedFloat64Groups(this, value) }
}

internal class NamedPackedVector2GroupsValue(val value: Map<StringName, List<PackedVector2Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedVector2Groups(this, value) }
}

internal class NamedPackedVector4GroupsValue(val value: Map<StringName, List<PackedVector4Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedVector4Groups(this, value) }
}

internal class NamedPackedColorGroupsValue(val value: Map<StringName, List<PackedColorArray>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedColorGroups(this, value) }
}

internal class NamedPackedStringGroupsValue(val value: Map<StringName, List<PackedStringArray>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedStringGroups(this, value) }
}

internal class NamedPackedVector3GroupsValue(val value: Map<StringName, List<PackedVector3Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNamedPackedVector3Groups(this, value) }
}

internal class PackedVector3GroupsValue(val value: Map<String, List<PackedVector3Array>>) :
    PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedVector3Groups(this, value) }
}

internal class PackedVector4MapValue(val value: Map<String, PackedVector4Array>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedVector4Map(this, value) }
}

internal class PackedInt32MapValue(val value: Map<String, PackedInt32Array>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedInt32Map(this, value) }
}
internal class PackedInt64MapValue(val value: Map<String, PackedInt64Array>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedInt64Map(this, value) }
}

internal class PackedStringMapValue(val value: Map<String, PackedStringArray>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedStringMap(this, value) }
}

internal class PackedFloat32MapValue(val value: Map<String, PackedFloat32Array>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedFloat32Map(this, value) }
}

internal class PackedFloat64MapValue(val value: Map<String, PackedFloat64Array>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedFloat64Map(this, value) }
}

internal class PackedByteMapValue(val value: Map<String, PackedByteArray>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedByteMap(this, value) }
}

internal class PackedBytePagesValue(val value: List<List<PackedByteArray>>) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedBytePages(this, value) }
}

internal class PackedByteRowsValue(val value: List<PackedByteArray>) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedByteRows(this, value) }
}

internal class PackedStringRowsValue(val value: List<List<String>>) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildPackedStringRows(this, value) }
}

internal class LongRowsValue(val value: List<List<Long>>) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildLongRows(this, value) }
}

internal class NullableLongRowsValue(val value: List<List<Long?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableLongRows(this, value) }
}

internal class NullableStringRowsValue(val value: List<List<String?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableStringRows(this, value) }
}

internal class NullableBooleanRowsValue(val value: List<List<Boolean?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_ARRAY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableBooleanRows(this, value) }
}

internal class ShortRowMapValue(val value: Map<String, List<Short>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildShortRowMap(this, value) }
}

internal class NullableShortRowMapValue(val value: Map<String, List<Short?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableShortRowMap(this, value) }
}

internal class IntKeyShortRowMapValue(val value: Map<Long, List<Short>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyShortRowMap(this, value) }
}

internal class IntKeyNullableShortRowMapValue(val value: Map<Long, List<Short?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableShortRowMap(this, value) }
}

internal class UShortRowMapValue(val value: Map<String, List<UShort>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildUShortRowMap(this, value) }
}

internal class NullableUShortRowMapValue(val value: Map<String, List<UShort?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableUShortRowMap(this, value) }
}

internal class IntKeyUShortRowMapValue(val value: Map<Long, List<UShort>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyUShortRowMap(this, value) }
}

internal class IntKeyNullableUShortRowMapValue(val value: Map<Long, List<UShort?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableUShortRowMap(this, value) }
}

internal class ByteRowMapValue(val value: Map<String, List<Byte>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildByteRowMap(this, value) }
}

internal class NullableByteRowMapValue(val value: Map<String, List<Byte?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableByteRowMap(this, value) }
}

internal class IntKeyByteRowMapValue(val value: Map<Long, List<Byte>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyByteRowMap(this, value) }
}

internal class IntKeyNullableByteRowMapValue(val value: Map<Long, List<Byte?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableByteRowMap(this, value) }
}

internal class UByteRowMapValue(val value: Map<String, List<UByte>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildUByteRowMap(this, value) }
}

internal class NullableUByteRowMapValue(val value: Map<String, List<UByte?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableUByteRowMap(this, value) }
}

internal class IntKeyUByteRowMapValue(val value: Map<Long, List<UByte>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyUByteRowMap(this, value) }
}

internal class IntKeyNullableUByteRowMapValue(val value: Map<Long, List<UByte?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableUByteRowMap(this, value) }
}

internal class UIntRowMapValue(val value: Map<String, List<UInt>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildUIntRowMap(this, value) }
}

internal class NullableUIntRowMapValue(val value: Map<String, List<UInt?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableUIntRowMap(this, value) }
}

internal class IntKeyUIntRowMapValue(val value: Map<Long, List<UInt>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyUIntRowMap(this, value) }
}

internal class IntKeyNullableUIntRowMapValue(val value: Map<Long, List<UInt?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableUIntRowMap(this, value) }
}

internal class IntRowMapValue(val value: Map<String, List<Int>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntRowMap(this, value) }
}

internal class NullableIntRowMapValue(val value: Map<String, List<Int?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableIntRowMap(this, value) }
}

internal class IntKeyIntRowMapValue(val value: Map<Long, List<Int>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyIntRowMap(this, value) }
}

internal class IntKeyNullableIntRowMapValue(val value: Map<Long, List<Int?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableIntRowMap(this, value) }
}

internal class DoubleRowMapValue(val value: Map<String, List<Double>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildDoubleRowMap(this, value) }
}

internal class NullableDoubleRowMapValue(val value: Map<String, List<Double?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableDoubleRowMap(this, value) }
}

internal class IntKeyDoubleRowMapValue(val value: Map<Long, List<Double>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyDoubleRowMap(this, value) }
}

internal class IntKeyNullableDoubleRowMapValue(val value: Map<Long, List<Double?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableDoubleRowMap(this, value) }
}

internal class StringRowMapValue(val value: Map<String, List<String>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildStringRowMap(this, value) }
}

internal class NullableStringRowMapValue(val value: Map<String, List<String?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableStringRowMap(this, value) }
}

internal class IntKeyStringRowMapValue(val value: Map<Long, List<String>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyStringRowMap(this, value) }
}

internal class IntKeyNullableStringRowMapValue(val value: Map<Long, List<String?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableStringRowMap(this, value) }
}

internal class BooleanRowMapValue(val value: Map<String, List<Boolean>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildBooleanRowMap(this, value) }
}

internal class NullableBooleanRowMapValue(val value: Map<String, List<Boolean?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableBooleanRowMap(this, value) }
}

internal class IntKeyBooleanRowMapValue(val value: Map<Long, List<Boolean>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyBooleanRowMap(this, value) }
}

internal class IntKeyNullableBooleanRowMapValue(val value: Map<Long, List<Boolean?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableBooleanRowMap(this, value) }
}

/** Bounded storage snapshot for STRING keys and typed Int64 rows. */
internal class LongRowMapValue(val value: Map<String, List<Long>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildLongRowMap(this, value) }
}

internal class NullableLongRowMapValue(val value: Map<String, List<Long?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNullableLongRowMap(this, value) }
}

/** Bounded storage snapshot for exact INT keys and typed Int64 rows. */
internal class IntKeyLongRowMapValue(val value: Map<Long, List<Long>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyLongRowMap(this, value) }
}

internal class IntKeyNullableLongRowMapValue(val value: Map<Long, List<Long?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNullableLongRowMap(this, value) }
}

internal class NestedInt64MapValue(val value: Map<String, Map<Long, Long>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNestedInt64Map(this, value) }
}

internal class NameKeyNestedNullableInt64MapValue(val value: Map<StringName, Map<Long, Long?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNameKeyNestedNullableInt64Map(this, value) }
}

internal class IntKeyNestedNullableInt64MapValue(val value: Map<Long, Map<Long, Long?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNestedNullableInt64Map(this, value) }
}

internal class NameKeyNestedInt64MapValue(val value: Map<StringName, Map<Long, Long>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNameKeyNestedInt64Map(this, value) }
}

internal class IntKeyNestedInt64MapValue(val value: Map<Long, Map<Long, Long>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNestedInt64Map(this, value) }
}

internal class NestedNullableInt64MapValue(val value: Map<String, Map<Long, Long?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNestedNullableInt64Map(this, value) }
}

internal class NameKeyNestedDoubleMapValue(val value: Map<StringName, Map<Long, Double>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNameKeyNestedDoubleMap(this, value) }
}

internal class NameKeyNestedNullableDoubleMapValue(val value: Map<StringName, Map<Long, Double?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNameKeyNestedNullableDoubleMap(this, value) }
}

internal class NestedDoubleMapValue(val value: Map<String, Map<Long, Double>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNestedDoubleMap(this, value) }
}

internal class NestedNullableDoubleMapValue(val value: Map<String, Map<Long, Double?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildNestedNullableDoubleMap(this, value) }
}

internal class IntKeyNestedDoubleMapValue(val value: Map<Long, Map<Long, Double>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNestedDoubleMap(this, value) }
}

internal class IntKeyNestedNullableDoubleMapValue(val value: Map<Long, Map<Long, Double?>>) : PropValue(GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        writePropertyContainer(slot) { buildIntKeyNestedNullableDoubleMap(this, value) }
}

private fun writePropertyContainer(slot: GDExtensionVariantPtr?, build: MemScope.() -> VariantSlot?): Boolean {
    if (slot == null) return false
    val duplicate = Gd.variantDuplicate ?: return false
    return memScoped {
        val value = build() ?: return@memScoped false
        duplicate.invoke(value.pointer, slot, 0u.toUByte())
        value.destroy()
        true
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
    is StringNameValue -> CValue.Name(value.text)
    is BoolValue -> CValue.Flag(value)
    // P5-23 — id 0 is an empty slot of a nullable-element container; it goes back to the engine as a NIL element.
    is ObjectValue -> if (instanceId == 0L) CValue.Nil else CValue.Instance(instanceId)
    // Matrix 1.4 — a math element (`List<Vector2>` export) is written by its own property writer.
    is MathPropValue, is NodePathValue -> CValue.Prop(this)
    // P5-96 — a Callable/Signal element (`List<Callable>` export) likewise.
    is CallableValue, is SignalValue -> CValue.Prop(this)
    else -> null
}

/**
 * P5-96 — the Callable elements of an incoming `List<Callable>`/`Map<String, Callable>` export value, each read as a
 * borrowed copy ([CallableBridge.borrowCopy]); [expireElementCopies] ends those copies once `siSet` has run the
 * write, which has retained the ones it keeps. A non-CALLABLE element refuses the value, and the copies already made
 * are ended at once.
 */
private fun callableElementCopy(element: GDExtensionConstVariantPtr, copies: MutableList<Long>): CallableValue? {
    if (variantTypeOf(element) != GDEXTENSION_VARIANT_TYPE_CALLABLE) return null
    val id = CallableBridge.borrowCopy(element)
    if (id < 0) return null
    copies.add(id)
    return CallableValue(godot.scripting.Callable.ofBorrow(id))
}

/** The borrowed element copies inside an incoming container value, ended after the write that read them. */
internal fun PropValue.expireElementCopies() {
    val values = when (this) {
        is ArrayValue -> items
        is DictionaryValue -> entries.values
        else -> return
    }
    val ids = values.mapNotNull { (it as? CallableValue)?.held?.takeIf { held -> held.isBorrowed }?.incomingId }
    if (ids.isNotEmpty()) CallableBridge.endCall(ids)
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
            // EditorResourcePicker.Clear passes an empty Ref<Resource> as OBJECT, not NIL.
            GDEXTENSION_VARIANT_TYPE_OBJECT -> checkedObjectId(slot)?.let { id ->
                if (id == 0L || property.checkClass.isEmpty() || NodeAccess.isClassOf(id, property.checkClass)) ObjectValue(id) else null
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
    if (property.default is PackedVector2RowsValue) {
        return readPackedVector2Rows(slot)?.let(::PackedVector2RowsValue)
    }
    if (property.default is PackedBytePagesValue) return readPackedBytePages(slot)?.let(::PackedBytePagesValue)
    if (property.default is PackedByteRowsValue) {
        return readPackedByteRows(slot)?.let(::PackedByteRowsValue)
    }
    if (property.default is PackedStringRowsValue) {
        return readPackedStringRows(slot, bounded = true)?.let(::PackedStringRowsValue)
    }
    if (property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()) {
        return when (property.default) {
            is IntRowsValue -> readIntRows(slot)?.let(::IntRowsValue)
            is NullableIntRowsValue -> readNullableIntRows(slot)?.let(::NullableIntRowsValue)
            is DoubleRowsValue -> readDoubleRows(slot)?.let(::DoubleRowsValue)
            is NullableDoubleRowsValue -> readNullableDoubleRows(slot)?.let(::NullableDoubleRowsValue)
            is BooleanRowsValue -> readBooleanRows(slot)?.let(::BooleanRowsValue)
            is NullableLongRowsValue -> readNullableLongRows(slot)?.let(::NullableLongRowsValue)
            is NullableStringRowsValue -> readNullableStringRows(slot)?.let(::NullableStringRowsValue)
            is NullableBooleanRowsValue -> readNullableBooleanRows(slot)?.let(::NullableBooleanRowsValue)
            else -> readLongRows(slot)?.let(::LongRowsValue)
        }
    }
    // P5-96 — Callable/Signal elements: read from the live element Variants, which the CValue walk cannot carry.
    if (property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_CALLABLE.toLong()) {
        val copies = ArrayList<Long>()
        val read = walkIndexedWith(slot) { element -> callableElementCopy(element, copies) }
        if (read == null) CallableBridge.endCall(copies)
        return read?.let { ArrayValue(it, property.elementBuiltin, "") }
    }
    if (property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_SIGNAL.toLong()) {
        return walkIndexedWith(slot) { element -> SignalBridge.read(element)?.let { SignalValue(it) } }
            ?.let { ArrayValue(it, property.elementBuiltin, "") }
    }
    val items = memScoped { walkIndexed(this, slot) } ?: return null
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_INT.toLong()) {
        return ContainerRules.nullableLongs(items)?.let(::nullableIntegerArrayValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_FLOAT.toLong()) {
        return ContainerRules.nullableDoubles(items)?.let(::nullableDoubleArrayValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_BOOL.toLong()) {
        return ContainerRules.nullableBooleans(items)?.let(::nullableBooleanArrayValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_STRING.toLong()) {
        return ContainerRules.nullableStrings(items)?.let(::nullableStringArrayValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_STRING_NAME.toLong()) {
        return ContainerRules.nullableStrings(items)?.map { it?.let(::StringName) }?.let(::nullableStringNameArrayValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_NODE_PATH.toLong()) {
        return ContainerRules.nullableNodePaths(items)?.let(::nullableNodePathArrayValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_VECTOR2.toLong()) {
        return ContainerRules.nullableVector2s(items)?.let(::nullableVector2ArrayValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_VECTOR2I.toLong()) {
        return ContainerRules.nullableVector2is(items)?.let(::nullableVector2iArrayValue)
    }
    val values = when (property.elementBuiltin) {
        GDEXTENSION_VARIANT_TYPE_INT.toLong() -> ContainerRules.longs(items)?.map { IntValue(it) }
        GDEXTENSION_VARIANT_TYPE_FLOAT.toLong() -> ContainerRules.doubles(items)?.map { FloatValue(it) }
        GDEXTENSION_VARIANT_TYPE_BOOL.toLong() -> ContainerRules.booleans(items)?.map { BoolValue(it) }
        GDEXTENSION_VARIANT_TYPE_STRING.toLong() -> ContainerRules.texts(items)?.map { StringValue(it) }
        GDEXTENSION_VARIANT_TYPE_STRING_NAME.toLong() -> ContainerRules.texts(items)?.map { StringNameValue(godot.scripting.StringName(it)) }
        GDEXTENSION_VARIANT_TYPE_OBJECT.toLong() -> (if (property.elementNullable) ContainerRules
            .nullableMemberIds(items) { id -> NodeAccess.isClassOf(id, property.elementClass) }
            else ContainerRules.memberIds(items) { id -> NodeAccess.isClassOf(id, property.elementClass) })
            ?.map { ObjectValue(it) }
        // Matrix 1.4 — math elements: each must be exactly the declared kind (a Vector2 export takes no Vector2i).
        in mathElementBuiltins -> // Matrix 1.4 (P5-80): every math kind.
            items.map { element ->
                ((element as? CValue.Prop)?.value as? MathPropValue)
                    ?.takeIf { it.kind.variantType.toLong() == property.elementBuiltin } ?: return null
            }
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
    if (property.default is NamedPackedByteMapValue)
        return readNamedPackedByteMap(slot)?.let(::NamedPackedByteMapValue)
    if (property.default is NamedPackedInt32MapValue)
        return readNamedPackedInt32Map(slot)?.let(::NamedPackedInt32MapValue)
    if (property.default is NamedPackedInt64MapValue)
        return readNamedPackedInt64Map(slot)?.let(::NamedPackedInt64MapValue)
    if (property.default is NamedPackedFloat32MapValue)
        return readNamedPackedFloat32Map(slot)?.let(::NamedPackedFloat32MapValue)
    if (property.default is NamedPackedFloat64MapValue)
        return readNamedPackedFloat64Map(slot)?.let(::NamedPackedFloat64MapValue)
    if (property.default is NamedPackedStringMapValue)
        return readNamedPackedStringMap(slot)?.let(::NamedPackedStringMapValue)
    if (property.default is NamedResourceMapValue) {
        val shape = property.default
        return readNamedResourceMap(slot, shape.className, shape.nullable)
            ?.let { NamedResourceMapValue(it, shape.className, shape.nullable) }
    }
    if (property.default is ResourceGroupsValue<*, *>) return property.default.read(slot)
    if (property.default is ResourceRowsValue<*>) return property.default.read(slot)
    if (property.default is PathResourceMapValue) {
        val shape = property.default
        return readPathResourceMap(slot, shape.className, shape.nullable)
            ?.let { PathResourceMapValue(it, shape.className, shape.nullable) }
    }
    if (property.default is PathPackedVector3MapValue)
        return readPathPackedVector3Map(slot)?.let(::PathPackedVector3MapValue)
    if (property.default is PathPackedInt32GroupsValue)
        return readPathPackedInt32Groups(slot)?.let(::PathPackedInt32GroupsValue)
    if (property.default is PathPackedVector2MapValue)
        return readPathPackedVector2Map(slot)?.let(::PathPackedVector2MapValue)
    if (property.default is PathPackedColorMapValue)
        return readPathPackedColorMap(slot)?.let(::PathPackedColorMapValue)
    if (property.default is NamedPackedVector2MapValue)
        return readNamedPackedVector2Map(slot)?.let(::NamedPackedVector2MapValue)
    if (property.default is NamedPackedVector3MapValue)
        return readNamedPackedVector3Map(slot)?.let(::NamedPackedVector3MapValue)
    if (property.default is NamedPackedVector4MapValue)
        return readNamedPackedVector4Map(slot)?.let(::NamedPackedVector4MapValue)
    if (property.default is NamedPackedColorMapValue)
        return readNamedPackedColorMap(slot)?.let(::NamedPackedColorMapValue)
    if (property.default is PackedColorMapValue)
        return readPackedColorMap(slot)?.let(::PackedColorMapValue)
    if (property.default is PackedVector2MapValue)
        return readPackedVector2Map(slot)?.let(::PackedVector2MapValue)
    if (property.default is PackedVector3MapValue)
        return readPackedVector3Map(slot)?.let(::PackedVector3MapValue)
    if (property.default is PackedVector2GroupsValue)
        return readPackedVector2Groups(slot)?.let(::PackedVector2GroupsValue)
    if (property.default is PackedVector4GroupsValue)
        return readPackedVector4Groups(slot)?.let(::PackedVector4GroupsValue)
    if (property.default is PackedColorGroupsValue)
        return readPackedColorGroups(slot)?.let(::PackedColorGroupsValue)
    if (property.default is PackedFloat32GroupsValue)
        return readPackedFloat32Groups(slot)?.let(::PackedFloat32GroupsValue)
    if (property.default is PackedFloat64GroupsValue)
        return readPackedFloat64Groups(slot)?.let(::PackedFloat64GroupsValue)
    if (property.default is PackedInt32GroupsValue)
        return readPackedInt32Groups(slot)?.let(::PackedInt32GroupsValue)
    if (property.default is PackedInt64GroupsValue)
        return readPackedInt64Groups(slot)?.let(::PackedInt64GroupsValue)
    if (property.default is PackedStringGroupsValue)
        return readPackedStringGroups(slot)?.let(::PackedStringGroupsValue)
    if (property.default is PackedByteGroupsValue)
        return readPackedByteGroups(slot)?.let(::PackedByteGroupsValue)
    if (property.default is NamedPackedByteGroupsValue)
        return readNamedPackedByteGroups(slot)?.let(::NamedPackedByteGroupsValue)
    if (property.default is NamedPackedInt32GroupsValue)
        return readNamedPackedInt32Groups(slot)?.let(::NamedPackedInt32GroupsValue)
    if (property.default is NamedPackedInt64GroupsValue)
        return readNamedPackedInt64Groups(slot)?.let(::NamedPackedInt64GroupsValue)
    if (property.default is NamedPackedFloat32GroupsValue)
        return readNamedPackedFloat32Groups(slot)?.let(::NamedPackedFloat32GroupsValue)
    if (property.default is NamedPackedFloat64GroupsValue)
        return readNamedPackedFloat64Groups(slot)?.let(::NamedPackedFloat64GroupsValue)
    if (property.default is NamedPackedVector2GroupsValue)
        return readNamedPackedVector2Groups(slot)?.let(::NamedPackedVector2GroupsValue)
    if (property.default is NamedPackedVector4GroupsValue)
        return readNamedPackedVector4Groups(slot)?.let(::NamedPackedVector4GroupsValue)
    if (property.default is NamedPackedColorGroupsValue)
        return readNamedPackedColorGroups(slot)?.let(::NamedPackedColorGroupsValue)
    if (property.default is NamedPackedStringGroupsValue)
        return readNamedPackedStringGroups(slot)?.let(::NamedPackedStringGroupsValue)
    if (property.default is NamedPackedVector3GroupsValue)
        return readNamedPackedVector3Groups(slot)?.let(::NamedPackedVector3GroupsValue)
    if (property.default is PackedVector3GroupsValue)
        return readPackedVector3Groups(slot)?.let(::PackedVector3GroupsValue)
    if (property.default is PackedVector4MapValue)
        return readPackedVector4Map(slot)?.let(::PackedVector4MapValue)
    if (property.default is PackedInt32MapValue)
        return readPackedInt32Map(slot)?.let(::PackedInt32MapValue)
    if (property.default is PackedInt64MapValue)
        return readPackedInt64Map(slot)?.let(::PackedInt64MapValue)
    if (property.default is PackedStringMapValue)
        return readPackedStringMap(slot)?.let(::PackedStringMapValue)
    if (property.default is PackedFloat32MapValue)
        return readPackedFloat32Map(slot)?.let(::PackedFloat32MapValue)
    if (property.default is PackedFloat64MapValue)
        return readPackedFloat64Map(slot)?.let(::PackedFloat64MapValue)
    if (property.default is PackedByteMapValue)
        return readPackedByteMap(slot)?.let(::PackedByteMapValue)
    if (property.default is NestedInt64MapValue)
        return readNestedInt64Map(slot)?.let(::NestedInt64MapValue)
    if (property.default is NameKeyNestedNullableInt64MapValue)
        return readNameKeyNestedNullableInt64Map(slot)?.let(::NameKeyNestedNullableInt64MapValue)
    if (property.default is IntKeyNestedNullableInt64MapValue)
        return readIntKeyNestedNullableInt64Map(slot)?.let(::IntKeyNestedNullableInt64MapValue)
    if (property.default is NameKeyNestedInt64MapValue)
        return readNameKeyNestedInt64Map(slot)?.let(::NameKeyNestedInt64MapValue)
    if (property.default is IntKeyNestedInt64MapValue)
        return readIntKeyNestedInt64Map(slot)?.let(::IntKeyNestedInt64MapValue)
    if (property.default is NestedNullableInt64MapValue)
        return readNestedNullableInt64Map(slot)?.let(::NestedNullableInt64MapValue)
    if (property.default is NameKeyNestedDoubleMapValue)
        return readNameKeyNestedDoubleMap(slot)?.let(::NameKeyNestedDoubleMapValue)
    if (property.default is NameKeyNestedNullableDoubleMapValue)
        return readNameKeyNestedNullableDoubleMap(slot)?.let(::NameKeyNestedNullableDoubleMapValue)
    if (property.default is NestedDoubleMapValue)
        return readNestedDoubleMap(slot)?.let(::NestedDoubleMapValue)
    if (property.default is NestedNullableDoubleMapValue)
        return readNestedNullableDoubleMap(slot)?.let(::NestedNullableDoubleMapValue)
    if (property.default is IntKeyNestedDoubleMapValue)
        return readIntKeyNestedDoubleMap(slot)?.let(::IntKeyNestedDoubleMapValue)
    if (property.default is IntKeyNestedNullableDoubleMapValue)
        return readIntKeyNestedNullableDoubleMap(slot)?.let(::IntKeyNestedNullableDoubleMapValue)
    if (property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()) {
        return when {
            property.default is ShortRowMapValue -> readShortRowMap(slot)?.let(::ShortRowMapValue)
            property.default is NullableShortRowMapValue -> readNullableShortRowMap(slot)?.let(::NullableShortRowMapValue)
            property.default is IntKeyShortRowMapValue -> readIntKeyShortRowMap(slot)?.let(::IntKeyShortRowMapValue)
            property.default is IntKeyNullableShortRowMapValue -> readIntKeyNullableShortRowMap(slot)?.let(::IntKeyNullableShortRowMapValue)
            property.default is UShortRowMapValue -> readUShortRowMap(slot)?.let(::UShortRowMapValue)
            property.default is NullableUShortRowMapValue -> readNullableUShortRowMap(slot)?.let(::NullableUShortRowMapValue)
            property.default is IntKeyUShortRowMapValue -> readIntKeyUShortRowMap(slot)?.let(::IntKeyUShortRowMapValue)
            property.default is IntKeyNullableUShortRowMapValue -> readIntKeyNullableUShortRowMap(slot)?.let(::IntKeyNullableUShortRowMapValue)
            property.default is ByteRowMapValue -> readByteRowMap(slot)?.let(::ByteRowMapValue)
            property.default is NullableByteRowMapValue -> readNullableByteRowMap(slot)?.let(::NullableByteRowMapValue)
            property.default is IntKeyByteRowMapValue -> readIntKeyByteRowMap(slot)?.let(::IntKeyByteRowMapValue)
            property.default is IntKeyNullableByteRowMapValue -> readIntKeyNullableByteRowMap(slot)?.let(::IntKeyNullableByteRowMapValue)
            property.default is UByteRowMapValue -> readUByteRowMap(slot)?.let(::UByteRowMapValue)
            property.default is NullableUByteRowMapValue -> readNullableUByteRowMap(slot)?.let(::NullableUByteRowMapValue)
            property.default is IntKeyUByteRowMapValue -> readIntKeyUByteRowMap(slot)?.let(::IntKeyUByteRowMapValue)
            property.default is IntKeyNullableUByteRowMapValue -> readIntKeyNullableUByteRowMap(slot)?.let(::IntKeyNullableUByteRowMapValue)
            property.default is UIntRowMapValue -> readUIntRowMap(slot)?.let(::UIntRowMapValue)
            property.default is NullableUIntRowMapValue -> readNullableUIntRowMap(slot)?.let(::NullableUIntRowMapValue)
            property.default is IntKeyUIntRowMapValue -> readIntKeyUIntRowMap(slot)?.let(::IntKeyUIntRowMapValue)
            property.default is IntKeyNullableUIntRowMapValue -> readIntKeyNullableUIntRowMap(slot)?.let(::IntKeyNullableUIntRowMapValue)
            property.default is IntRowMapValue -> readIntRowMap(slot)?.let(::IntRowMapValue)
            property.default is NullableIntRowMapValue -> readNullableIntRowMap(slot)?.let(::NullableIntRowMapValue)
            property.default is IntKeyIntRowMapValue -> readIntKeyIntRowMap(slot)?.let(::IntKeyIntRowMapValue)
            property.default is IntKeyNullableIntRowMapValue -> readIntKeyNullableIntRowMap(slot)?.let(::IntKeyNullableIntRowMapValue)
            property.default is DoubleRowMapValue -> readDoubleRowMap(slot)?.let(::DoubleRowMapValue)
            property.default is NullableDoubleRowMapValue -> readNullableDoubleRowMap(slot)?.let(::NullableDoubleRowMapValue)
            property.default is IntKeyDoubleRowMapValue -> readIntKeyDoubleRowMap(slot)?.let(::IntKeyDoubleRowMapValue)
            property.default is IntKeyNullableDoubleRowMapValue -> readIntKeyNullableDoubleRowMap(slot)?.let(::IntKeyNullableDoubleRowMapValue)
            property.default is StringRowMapValue -> readStringRowMap(slot)?.let(::StringRowMapValue)
            property.default is NullableStringRowMapValue -> readNullableStringRowMap(slot)?.let(::NullableStringRowMapValue)
            property.default is IntKeyStringRowMapValue -> readIntKeyStringRowMap(slot)?.let(::IntKeyStringRowMapValue)
            property.default is IntKeyNullableStringRowMapValue -> readIntKeyNullableStringRowMap(slot)?.let(::IntKeyNullableStringRowMapValue)
            property.default is BooleanRowMapValue -> readBooleanRowMap(slot)?.let(::BooleanRowMapValue)
            property.default is NullableBooleanRowMapValue -> readNullableBooleanRowMap(slot)?.let(::NullableBooleanRowMapValue)
            property.default is IntKeyBooleanRowMapValue -> readIntKeyBooleanRowMap(slot)?.let(::IntKeyBooleanRowMapValue)
            property.default is IntKeyNullableBooleanRowMapValue -> readIntKeyNullableBooleanRowMap(slot)?.let(::IntKeyNullableBooleanRowMapValue)
            property.default is IntKeyNullableLongRowMapValue ->
                readIntKeyNullableLongRowMap(slot)?.let(::IntKeyNullableLongRowMapValue)
            property.intDictionaryKeys -> readIntKeyLongRowMap(slot)?.let(::IntKeyLongRowMapValue)
            property.default is NullableLongRowMapValue -> readNullableLongRowMap(slot)?.let(::NullableLongRowMapValue)
            else -> readLongRowMap(slot)?.let(::LongRowMapValue)
        }
    }
    if (property.intDictionaryKeys) {
        val pairs = readDictionary(slot, allowValueKeys = true) ?: return null
        if (property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_FLOAT.toLong()) {
            return ContainerRules.intKeyNullableDoubleMap(pairs)?.let(::IntKeyDoubleDictionaryValue)
        }
        if (property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_BOOL.toLong()) {
            return ContainerRules.intKeyNullableBooleanMap(pairs)?.let(::IntKeyBooleanDictionaryValue)
        }
        if (property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_STRING.toLong()) {
            return ContainerRules.intKeyNullableStringMap(pairs)?.let(::IntKeyStringDictionaryValue)
        }
        if (property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_STRING_NAME.toLong()) {
            return ContainerRules.intKeyNullableStringMap(pairs)?.mapValues { (_, item) -> item?.let(::StringName) }
                ?.let(::IntKeyStringNameDictionaryValue)
        }
        if (property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_NODE_PATH.toLong()) {
            return ContainerRules.intKeyNullableNodePathMap(pairs)?.let(::IntKeyNodePathDictionaryValue)
        }
        if (property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_VECTOR2.toLong()) {
            return ContainerRules.intKeyNullableVector2Map(pairs)?.let(::IntKeyVector2DictionaryValue)
        }
        if (property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_VECTOR2I.toLong()) {
            return ContainerRules.intKeyNullableVector2iMap(pairs)?.let(::IntKeyVector2iDictionaryValue)
        }
        val values = if (property.elementNullable) ContainerRules.intKeyNullableLongMap(pairs) else ContainerRules.intKeyLongMap(pairs)
        return values?.let { IntKeyIntegerDictionaryValue(it, property.elementNullable) }
    }
    if (property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_CALLABLE.toLong()) {
        val copies = ArrayList<Long>()
        val read = readDictionaryWith(slot) { element -> callableElementCopy(element, copies) }
        if (read == null) CallableBridge.endCall(copies)
        return read?.let { DictionaryValue(it, property.elementBuiltin, "") }
    }
    if (property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_SIGNAL.toLong()) {
        return readDictionaryWith(slot) { element -> SignalBridge.read(element)?.let { SignalValue(it) } }
            ?.let { DictionaryValue(it, property.elementBuiltin, "") }
    }
    val pairs = readDictionary(slot) ?: return null
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_INT.toLong()) {
        return ContainerRules.nullableLongMap(pairs)?.let(::nullableStringIntegerDictionaryValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_FLOAT.toLong()) {
        return ContainerRules.nullableDoubleMap(pairs)?.let(::nullableStringDoubleDictionaryValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_BOOL.toLong()) {
        return ContainerRules.nullableBooleanMap(pairs)?.let(::nullableStringBooleanDictionaryValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_STRING.toLong()) {
        return ContainerRules.nullableStringMap(pairs)?.let(::nullableStringStringDictionaryValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_STRING_NAME.toLong()) {
        return ContainerRules.nullableStringMap(pairs)?.mapValues { (_, item) -> item?.let(::StringName) }
            ?.let(::nullableStringStringNameDictionaryValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_NODE_PATH.toLong()) {
        return ContainerRules.nullableNodePathMap(pairs)?.let(::nullableStringNodePathDictionaryValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_VECTOR2.toLong()) {
        return ContainerRules.nullableVector2Map(pairs)?.let(::nullableStringVector2DictionaryValue)
    }
    if (property.elementNullable && property.elementBuiltin == GDEXTENSION_VARIANT_TYPE_VECTOR2I.toLong()) {
        return ContainerRules.nullableVector2iMap(pairs)?.let(::nullableStringVector2iDictionaryValue)
    }
    val values = when (property.elementBuiltin) {
        GDEXTENSION_VARIANT_TYPE_INT.toLong() -> ContainerRules.longMap(pairs)?.mapValues { IntValue(it.value) }
        GDEXTENSION_VARIANT_TYPE_FLOAT.toLong() -> ContainerRules.doubleMap(pairs)?.mapValues { FloatValue(it.value) }
        GDEXTENSION_VARIANT_TYPE_BOOL.toLong() -> ContainerRules.booleanMap(pairs)?.mapValues { BoolValue(it.value) }
        GDEXTENSION_VARIANT_TYPE_STRING.toLong() -> ContainerRules.textMap(pairs)?.mapValues { StringValue(it.value) }
        GDEXTENSION_VARIANT_TYPE_STRING_NAME.toLong() -> ContainerRules.textMap(pairs)?.mapValues { StringNameValue(godot.scripting.StringName(it.value)) }
        GDEXTENSION_VARIANT_TYPE_OBJECT.toLong() -> (if (property.elementNullable) ContainerRules
            .nullableMemberValues(pairs) { id -> NodeAccess.isClassOf(id, property.elementClass) }
            else ContainerRules.memberValues(pairs) { id -> NodeAccess.isClassOf(id, property.elementClass) })
            ?.mapValues { ObjectValue(it.value) }
        // Matrix 1.4 (P5-85) — math values, each exactly the declared kind.
        in mathElementBuiltins -> mathEntries(pairs, MathKind.entries.first { it.variantType.toLong() == property.elementBuiltin })
        else -> null
    } ?: return null
    return DictionaryValue(values, property.elementBuiltin, property.elementClass)
}

/**
 * The lease table behind an exported property, and the diff that keeps it honest.
 *
 * A `RefCounted` value reaching a Kotlin field has to be *held* by that field, or the resource dies while the
 * property still names it — criterion ①, where the caller drops its last reference and the property is the thing
 * keeping the object alive. The engine's own copy does not help: the reference that
 * `get_variant_from_type_constructor(OBJECT)` takes belongs to the Variant that carried it and goes when that
 * Variant is destroyed, so a property would hold a borrowed pointer, which is the bug class
 * [godot.scripting.RefCounted] documents for wrappers.
 *
 * **The ownership rule is write-time, and there is exactly one of it.** Every reference-bearing `@Export var` is
 * compiled from an accessor the build-time generator appends to the declaration
 * ([godot.binding.ExportedRefs] is the runtime half), and the accessor does, at the instant of the assignment:
 *  1. take a reference on every `RefCounted` the incoming value names, rolling back what it took if any one fails;
 *  2. install the field;
 *  3. [swap] the new leases into the table, which releases the ones they replace.
 *
 * Both channels reach that accessor, so neither has a private copy of the rule: the user's own Kotlin
 * (`style = other`, `style = null`, `pack = listOf(a, b)`) goes through the setter because the setter *is* the
 * property, and the engine's `Object::set` goes through it because `siSet`'s generated write assigns the same
 * property. New-before-old is what makes re-assigning the same resource harmless (criterion ②): that object's count
 * goes 1→2 in step 1 and back 2→1 in step 3, so it never reaches zero, never dies between the two, and the number
 * of leases the property holds stays at one however many times the same resource is written. A write the engine
 * channel refuses never reaches the assignment at all — [readPropertyValue] and the generated write both answer
 * before it — so the old value *and* its reference survive, which is why `siSet` needs no rollback of its own.
 *
 * Plain `Node`s appear nowhere in this because they have no reference count to take: a node property is an
 * *ownership* question that the scene file answers (criterion ③ saves a `NodePath` and the loader resolves it into
 * the new scene), not a refcount one.
 *
 * What is left for [reconcile] and [align] is the one shape no accessor can intercept: a **mutable alias** changed
 * underneath a container the field still names. Container properties settle on every read as well as every write,
 * which bounds that by the next access of the property; the dispatch-boundary pass bounds it by the call. Both are
 * defence lines over the same diff, not a second rule.
 */
internal object PropertyRefs {
    /** The reference-counted ids inside [value] — one per element for a container, none for a node or a scalar. */
    private fun refCountedIds(value: PropValue): List<Long> {
        val ids = when (value) {
            is ObjectValue -> listOf(value.instanceId)
            is ArrayValue -> value.items.mapNotNull { (it as? ObjectValue)?.instanceId }
            is DictionaryValue -> value.entries.values.mapNotNull { (it as? ObjectValue)?.instanceId }
            is ResourceGroupsValue<*, *> -> value.entries.values.flatMap { it.values }
            is ResourceRowsValue<*> -> value.entries.values.flatten()
            is PathResourceMapValue -> value.entries.values.toList()
            is NamedResourceMapValue -> value.entries.values.toList()
            else -> return emptyList()
        }
        return ids.filter { it != 0L && NodeAccess.isRefCounted(it) }
    }

    /** Install [fresh] as this property's leases, then release the ones it replaces — answering how many. */
    fun swap(state: ScriptObject, name: String, fresh: List<Long>): Int {
        val previous = withBindingLock {
            val detached = state.propertyLeases.remove(name)
            if (fresh.isNotEmpty()) state.propertyLeases[name] = fresh.toMutableList()
            detached
        }
        // `unreference` is an engine call that can free the object and reenter the language, so the release runs
        // after the lock is gone — the rule [godot.binding.OwnedRefs.releaseAll] follows for the same reason.
        previous?.forEach { OwnedRefs.release(it) }
        return previous?.size ?: 0
    }

    /**
     * Put one property's leases in agreement with [named] — the multiset of live reference-counted ids the property
     * names right now, one entry per occurrence, because a container may name the same resource twice and owes it
     * two references.
     *
     * This is the diff both ownership entry points share: [godot.binding.ExportedRefs.settle] calls it with the
     * value a read or a write of the property just produced, and [reconcile] calls it with the value the generated
     * accessor read back at a dispatch boundary. Neither re-implements the matching, so the two cannot disagree
     * about what "held" means.
     *
     * The match is by handle id, not by position: a ticket whose id is still named is **kept**, so a resource that
     * survives never spends a moment unheld and is never released and re-taken. Tickets left unmatched are
     * released, ids left unmatched get a fresh reference — taken **before** anything is released, so a shrinking
     * count cannot drop a live resource to zero (the kept ticket already covers a still-named id).
     *
     * Runs outside [BindingLock] and makes engine calls (`RefCounted.reference`, `unreference` through
     * [OwnedRefs.release]), which is why the map edit is the only locked region and the releases happen after it.
     * Re-entrancy needs no guard and gets none: the map is updated *before* the releases run, so a destructor that
     * reenters the language and reads or writes the same property diffs against the tickets that are already
     * installed and changes nothing.
     *
     * Answers how many tickets it changed, so a caller can tell a no-op from a repair without reading the ledger.
     */
    fun align(state: ScriptObject, name: String, identity: Any, named: HashMap<Long, Int>): Int {
        val held = withBindingLock { state.propertyLeases[name]?.toList() } ?: emptyList()
        if (held.isEmpty() && named.isEmpty()) return 0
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
                    // The property names an object that is gone or a `reference` the engine refused. There is no
                    // lease to install and nothing to roll back — the tickets already taken this round stay,
                    // because they belong to names the property does still hold.
                    KotlinScriptType.count("prop_reconcile_fail")
                    continue
                }
                fresh.add(OwnedRefs.registerIdentity(identity, id))
                KotlinScriptType.count("prop_reconcile_take")
            }
        }
        if (fresh.isEmpty() && drop.isEmpty()) return 0
        withBindingLock {
            val installed = keep.size + fresh.size
            if (installed == 0) state.propertyLeases.remove(name)
            else state.propertyLeases[name] = (keep + fresh).toMutableList()
        }
        // After the lock, for the reason [swap] gives: `unreference` can free the resource and reenter.
        drop.forEach { OwnedRefs.release(it) }
        return fresh.size + drop.size
    }

    /** The multiset [align] wants, built from a value the property channel read. */
    fun namedIds(value: PropValue): HashMap<Long, Int> {
        val named = HashMap<Long, Int>()
        for (id in refCountedIds(value)) named[id] = (named[id] ?: 0) + 1
        return named
    }

    /**
     * Add one ticket a container hook took, to the property the mutated container is attached to.
     *
     * The single-element half of [swap]: an owning container changes one element at a time
     * ([godot.binding.ContainerRefs.take] inside `add`/`put`/`set`/`setValue`), and the ticket it took belongs in the
     * same table `releaseAll` drains when the host dies and [align] diffs at a boundary, so the three cannot disagree
     * about what the property holds.
     */
    fun addLease(state: ScriptObject, name: String, ticket: Long) {
        withBindingLock { state.propertyLeases.getOrPut(name) { ArrayList() }.add(ticket) }
    }

    /**
     * Claim exactly one of this property's tickets for [id] and answer it, or null when it holds none.
     *
     * The release half of [addLease], for a container that just stopped naming an element. Matched by handle id and
     * removing one occurrence, because a container may name the same resource twice and owes it two references — the
     * first removal gives back one and leaves the other holding. The id lookup runs under the lock through
     * [OwnedRefs.handleIdOfUnderLock]; the `unreference` itself is the caller's and runs after this returns.
     */
    fun removeLease(state: ScriptObject, name: String, id: Long): Long? = withBindingLock {
        val held = state.propertyLeases[name] ?: return@withBindingLock null
        val index = held.indexOfFirst { OwnedRefs.handleIdOfUnderLock(it) == id }
        if (index < 0) {
            null
        } else {
            val ticket = held.removeAt(index)
            if (held.isEmpty()) state.propertyLeases.remove(name)
            ticket
        }
    }

    /**
     * Drop one ticket from the table **without** releasing it — the rollback half of a mutation the backing
     * collection refused, where the caller gives the reference back itself so the two steps cannot be separated by a
     * reentrant dispatch.
     */
    fun dropLease(state: ScriptObject, name: String, ticket: Long) {
        withBindingLock {
            val held = state.propertyLeases[name] ?: return@withBindingLock
            if (held.remove(ticket) && held.isEmpty()) state.propertyLeases.remove(name)
        }
    }

    /**
     * Put [state]'s leases back in agreement with what its fields name *now*, for the properties that can hold a
     * reference at all.
     *
     * **This is a defence line, not the ownership rule.** The rule is change-time and lives in
     * [godot.binding.ExportedRefs] and [godot.binding.OwnedContainers]: the accessors the generator appends to every
     * reference-bearing `@Export var` take the new credential, install the field, and hand the old credential back at
     * the instant of the assignment, and a container export additionally names an [godot.binding.OwnedContainer] whose
     * every mutation — including a mutation through an alias the author kept, `packAlias.add(x)` — takes or gives back
     * the element's credential inside that call. What is left for this pass is a container the binding could not hook,
     * which is a spelling the generator refuses to compile rather than a reachable shape in script sources. Running at
     * the end of every dispatch into user code bounds even that by the call rather than by the host's lifetime, which
     * is what [godot.binding.OwnedRefs.releaseAll] at `siFree` used to be the only answer for.
     *
     * The read goes through the **same generated accessor** `siGet` uses, so this pass cannot disagree with the
     * engine's own view of what the property holds; on a property whose accessor the write path already settled
     * it is a no-op, because the tickets match the names exactly.
     *
     * Nothing here may throw out to a C boundary; the caller wraps it in [godot.binding.userBoundary].
     */
    fun reconcile(state: ScriptObject, properties: List<ScriptProperty>) {
        if (properties.isEmpty()) return
        val owner = state.scriptUser ?: return
        val identity = owner.referenceIdentity
        for (property in properties) {
            val current = property.read(state)
            if (current == null) {
                // No generated accessor answers null for the three reference shapes, so this is a table this build
                // did not produce — counted rather than silently skipped, because a silent skip is a lease that
                // never comes back.
                KotlinScriptType.count("prop_reconcile_skip")
                continue
            }
            align(state, property.name, identity, namedIds(current))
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
    // P5-27 — a StringName property takes either text spelling: the Inspector's field writes a String.
    if (want == GDEXTENSION_VARIANT_TYPE_STRING_NAME &&
        (actual == GDEXTENSION_VARIANT_TYPE_STRING || actual == GDEXTENSION_VARIANT_TYPE_STRING_NAME)
    ) {
        return variantText(slot)?.let { StringNameValue(godot.scripting.StringName(it)) }
    }
    // P5-92 — an exported Callable/Signal takes its own type or NIL (GDScript's `c = null` on a Callable export is a
    // type error there; here NIL is accepted as the empty value, which is what the field's `null` means).
    if (want == GDEXTENSION_VARIANT_TYPE_CALLABLE &&
        (actual == GDEXTENSION_VARIANT_TYPE_CALLABLE || actual == GDEXTENSION_VARIANT_TYPE_NIL)
    ) {
        return CallableValue(null, if (actual == GDEXTENSION_VARIANT_TYPE_CALLABLE && variantTruthy(slot)) slot else null)
    }
    if (want == GDEXTENSION_VARIANT_TYPE_SIGNAL &&
        (actual == GDEXTENSION_VARIANT_TYPE_SIGNAL || actual == GDEXTENSION_VARIANT_TYPE_NIL)
    ) {
        if (actual == GDEXTENSION_VARIANT_TYPE_NIL || !variantTruthy(slot)) return SignalValue(null)
        return SignalBridge.read(slot)?.let { SignalValue(it) }
    }
    if (actual != want) return null
    MathKind.of(want)?.let { kind -> return readMathPropValue(slot, kind) }
    if (want == GDEXTENSION_VARIANT_TYPE_NODE_PATH) return variantText(slot)?.let { NodePathValue(godot.scripting.NodePath(it)) }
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
 * A scene-lifetime table satisfies that contract — the list only has to stay valid until the free callback, and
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
    private val nameRefs = properties.map { cachedStringName(it.name) }
    private val classRefs = properties.map { cachedStringName(it.className) }
    private val hintStrings: List<GDExtensionStringPtr> = properties.map { internedString(it.hintString) }
    val count: UInt = properties.size.toUInt()
    val array: CArrayPointer<GDExtensionPropertyInfo> =
        nativeHeap.allocArray<GDExtensionPropertyInfo>(properties.size.coerceAtLeast(1))

    fun release() = nativeHeap.free(array)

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
 * Scene-lifetime Godot `String` storage, for `hint_string` and anything else the engine only ever reads
 * through a pointer. `emptyString()` already covers the empty case.
 *
 * Locked for the same reason and with the same single exception as `cachedStringName`: the table is shared by
 * every script class, `PropertyInfoTable` builds it lazily so the first write can land on whichever thread
 * asked for a property list, and 4.8 gives us no `string_destroy` proc to hand the loser of a race back. The
 * engine call inside the region runs once per distinct hint string.
 */
private val internedStrings = HashMap<String, GDExtensionStringPtr>()

internal fun releaseInternedStrings(): Int {
    val strings = withBindingLock { internedStrings.values.toList().also { internedStrings.clear() } }
    val destroy = Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_STRING)
    for (string in strings) {
        destroy?.invoke(string)
        nativeHeap.free(string)
    }
    return strings.size
}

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


/**
 * Matrix 2.4 — [properties] as the engine lists them: a `PROPERTY_USAGE_CATEGORY` entry before each declaring
 * script's group, leaf first, as GDScript's instance and placeholder lists do (`GDScriptInstance::get_property_list`,
 * modules/gdscript/gdscript.cpp:1855; `Script::get_class_category`, core/object/script_language.cpp:140-158: the file
 * name as the title, the path as `hint_string`). The entries name no property, so get/set never see them.
 *
 * [includeLeaf] is false for the *instance* list: on a tools build `ScriptInstanceExtension::get_property_list`
 * already pushes the attached script's own category before ours (core/object/script_language_extension.h:820-833),
 * so a header of our own for the leaf would print it twice. The placeholder and script property lists carry it.
 */
internal fun withScriptCategories(properties: List<ScriptProperty>, includeLeaf: Boolean = true): List<ScriptProperty> {
    if (properties.none { it.ownerPath.isNotEmpty() }) return properties
    val out = ArrayList<ScriptProperty>(properties.size + 4)
    // The leaf is the first declaring file in table order (its own exports are listed before inherited ones).
    val leaf = properties.firstOrNull { it.ownerPath.isNotEmpty() }?.ownerPath
    for ((path, group) in properties.groupBy { it.ownerPath }) {
        if (path.isNotEmpty() && (includeLeaf || path != leaf)) {
            out.add(
                ScriptProperty(
                    name = path.substringAfterLast('/'),
                    type = GDEXTENSION_VARIANT_TYPE_NIL,
                    hintString = path,
                    usage = PROPERTY_USAGE_CATEGORY,
                    read = { null },
                    write = { _, _ -> false },
                    default = StringValue(""),
                ),
            )
        }
        out.addAll(group)
    }
    return out
}

/** Whether [property] is one of [withScriptCategories]'s section headers. */
internal fun isScriptCategory(property: ScriptProperty): Boolean = property.usage == PROPERTY_USAGE_CATEGORY


/** Matrix 1.4 (P5-85) — a dictionary's text-keyed math values, or null when a key is not text or a value not [kind]. */
internal fun mathEntries(pairs: List<Pair<CValue, CValue>>, kind: MathKind): Map<String, MathPropValue>? {
    val out = LinkedHashMap<String, MathPropValue>()
    for ((key, value) in pairs) {
        val text = (key as? CValue.Text)?.value ?: (key as? CValue.Name)?.value ?: return null
        out[text] = ((value as? CValue.Prop)?.value as? MathPropValue)?.takeIf { it.kind == kind } ?: return null
    }
    return out
}

/** Matrix 1.4 (P5-80) — the Variant type numbers of every math struct, as an exported list's element builtin. */
internal val mathElementBuiltins: Set<Long> by lazy { MathKind.entries.map { it.variantType.toLong() }.toSet() }

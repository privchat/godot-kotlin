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

/** One exported property as the language declares it: metadata plus the accessor pair into the instance. */
internal class ScriptProperty(
    val name: String,
    val type: GDExtensionVariantType,
    val hint: UInt = PROPERTY_HINT_NONE,
    val hintString: String = "",
    val usage: UInt = PROPERTY_USAGE_DEFAULT,
    val read: (ScriptObject) -> PropValue?,
    val write: (ScriptObject, PropValue) -> Boolean,
    val default: PropValue,
)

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
 * `class_name` is an empty StringName and `hint_string` either an empty String or the property's own range
 * text; both are allocated here and live as long as the table.
 */
internal class PropertyInfoTable(private val properties: List<ScriptProperty>) {
    private val nameRefs = properties.map { makeStringName(it.name) }
    private val emptyName: StringNameRef = makeStringName("")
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
            slot.class_name = emptyName.address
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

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
 *  * **The value slot is uninitialised, not live.** `Object::get` declares `Variant ret;` and passes it as
 *    `Variant &r_ret`, and `Variant()` is `{}` — it leaves `type` uninitialised
 *    ([core/variant/variant.h:879](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L879)) —
 *    while the proc we use, `get_variant_from_type_constructor`, is
 *    `memnew_placement(r_variant, Variant(*((T *)p_value)))` with the comment "r_variant is provided by
 *    caller as uninitialized memory"
 *    ([core/variant/variant_internal.h:995-999](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_internal.h#L995)).
 *    So writing means constructing into it, exactly as `call_func` already does. The "destroy then construct"
 *    helper the previous batch sketched must **not** be used here: `~Variant()` clears but does not reset
 *    `type` (variant.h:881-884), so a slot whose type bytes were never written is garbage, and reading it to
 *    decide whether to destroy is UB. Per-slot freshness is a call-site contract, not something the value
 *    itself can reveal.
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

/**
 * Reads an incoming Variant as the property's declared type. Another type answers null and the write fails:
 * `Object::set` has already converted what the caller could, and coercing here would turn
 * `node.set("speed", "fast")` into a silent success.
 */
internal fun readPropValue(slot: GDExtensionConstVariantPtr?, want: GDExtensionVariantType): PropValue? {
    val actual = variantTypeOf(slot) ?: return null
    if (actual != want) return null
    return when (want) {
        GDEXTENSION_VARIANT_TYPE_FLOAT -> variantReadFloat(slot)?.let { FloatValue(it) }
        GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(slot)?.let { IntValue(it) }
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
 */
private val internedStrings = HashMap<String, GDExtensionStringPtr>()

internal fun internedString(value: String): GDExtensionStringPtr {
    if (value.isEmpty()) return emptyString()
    return internedStrings.getOrPut(value) {
        val variable = nativeHeap.alloc<COpaquePointerVar>()
        stringConstructUtf8(variable.ptr, value.encodeToByteArray())
        variable.ptr
    }
}

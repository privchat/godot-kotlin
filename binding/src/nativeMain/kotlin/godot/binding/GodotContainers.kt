@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.scripting.RefCounted
import godot.scripting.AudioStreamParameters
import godot.scripting.AudioStreamParameters.Default
import godot.scripting.CameraFeedFormats
import godot.scripting.GltfNodeJson
import godot.scripting.PREVIEW_METADATA_MAX_FIELDS
import godot.scripting.PREVIEW_METADATA_MAX_NAME_POINTS
import godot.scripting.PREVIEW_METADATA_MAX_VALUE_BYTES
import godot.scripting.validPreviewMetadata
import godot.scripting.GltfNodeJson.Value as GltfJsonValue
import godot.gdext.*
import godot.scripting.Color
import godot.scripting.NavigationProjectedObstruction2D
import godot.scripting.NavigationProjectedObstruction3D
import godot.scripting.MAX_PROJECTED_OBSTRUCTIONS
import godot.scripting.MAX_PROJECTED_POINTS
import godot.scripting.validProjectedObstruction
import godot.scripting.validForProjection
import godot.scripting.PackedVector2Array
import godot.scripting.MultiplayerRpcPayload
import godot.scripting.MultiplayerRpcPayload.Value as RpcValue
import godot.scripting.PackedInt32Array
import godot.scripting.PackedInt64Array
import godot.scripting.NodePath
import godot.scripting.PackedByteArray
import godot.scripting.PackedFloat64Array
import godot.scripting.PackedFloat32Array
import godot.scripting.PackedStringArray
import godot.scripting.PackedColorArray
import godot.scripting.PackedVector3Array
import godot.scripting.PackedVector4Array
import godot.scripting.StringName
import godot.scripting.Vector2
import godot.scripting.Vector2i
import godot.scripting.Vector3
import godot.scripting.Vector4
import kotlinx.cinterop.*

/**
 * M2-B 收尾 — building `Array` and `Dictionary` Variants from a GDExtension, which is what
 * `ScriptExtension._get_script_signal_list` needs.
 *
 * Why this file exists at all, and why it is smaller than it looks: 4.8-beta2 exports **no** container
 * building procs. The complete registered set is `array_operator_index{,_const}`, the deprecated
 * `array_ref`, `array_set_typed`, `dictionary_operator_index{,_const}`, `dictionary_set_typed`
 * ([core/extension/gdextension_interface.cpp:1833-1841](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1833))
 * — no append, no size, no `array_new`. And `array_set_typed`/`dictionary_set_typed` set the element
 * *type*, not elements
 * (:1305/:1324). `gdextension_array_operator_index` even refuses to grow:
 * `if (unlikely(p_index < 0 || p_index >= self->size())) return nullptr;`
 * ([same file:1281-1287](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1281)).
 *
 * So the three procs that do the work are ordinary Variant ones, and the chain is fully official:
 *
 *  * **create** — `variant_construct(ARRAY|DICTIONARY, slot, nullptr, 0, &error)` picks the zero-argument
 *    constructor, writes the Variant type, and never dereferences `p_args`
 *    ([core/variant/variant_construct.cpp:264-289](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_construct.cpp#L264)).
 *    `variant_get_ptr_constructor` is the *wrong* tool here: `PtrConstruct<Dictionary>::construct` is
 *    `memnew_placement(p_ptr, Dictionary(p_value))`
 *    ([core/variant/variant_construct.h:41-47](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_construct.h#L41)),
 *    i.e. it constructs the raw payload and does not set a Variant's type field.
 *  * **grow** — `variant_call(array, "append", …)` (Array has no other writer) and
 *    `variant_set_keyed(dict, key, value)` → `Variant::set_keyed` → the keyed setter registered for
 *    Dictionary, whose `operator[]` inserts a missing key
 *    ([core/variant/variant_setget.cpp:1159-1165](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_setget.cpp#L1159)).
 *  * **reach the engine's slot** — a `TypedArray<Dictionary>` virtual return is *not* a Variant:
 *    `PtrToArg<TypedArray<T>>::EncodeT` is **`Array`**
 *    ([core/variant/method_ptrcall.h:401-410](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L401)),
 *    and the codegen emits `PtrToArg<m_ret>::EncodeT ret;` + `call_virtual_with_data(..., &ret)` +
 *    `r_ret = (m_ret)ret;`
 *    ([core/object/make_virtuals.py:19-40](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L19)),
 *    so `r_ret` points at a live, default-constructed, **untyped** `Array`. `get_variant_from_type_constructor(ARRAY)`
 *    over it gives a Variant that shares that array, because `Array` is "ref semantics on top of
 *    copy-on-write" with one `ArrayPrivate *_p`
 *    ([core/variant/array.h:47-56](file:///Users/brian/projects/MMORPG/godot/core/variant/array.h#L47))
 *    and `push_back` writes through the shared `_p->array` with no detach
 *    ([core/variant/array.cpp:280-286](file:///Users/brian/projects/MMORPG/godot/core/variant/array.cpp#L280)).
 *    Appending through the copy is therefore visible in the engine's slot, and the engine's own
 *    `TypedArray(const Array &)` then `assign()`s the elements into a typed array
 *    ([core/variant/typed_array.h:43-50](file:///Users/brian/projects/MMORPG/godot/core/variant/typed_array.h#L43))
 *    — which is why every element we write must really be a Dictionary.
 *
 * The shapes are the engine's own: `MethodInfo::from_dict` reads `name`, `args`, `default_args`, `return`,
 * `flags` ([core/object/method_info.cpp:55-84](file:///Users/brian/projects/MMORPG/godot/core/object/method_info.cpp#L55))
 * and `PropertyInfo::from_dict` reads `type`, `name`, `class_name`, `hint`, `hint_string`, `usage`
 * ([core/object/property_info.cpp:47-73](file:///Users/brian/projects/MMORPG/godot/core/object/property_info.cpp#L47)),
 * with **String** keys because `MethodInfo::operator Dictionary` writes `d["name"] = name` from a
 * `const char *` literal (method_info.cpp:38-50).
 */

internal data class DictionaryClasses(
    val key: String, val value: String, val keyScriptId: Long = 0L, val valueScriptId: Long = 0L,
) {
    companion object {
        val EMPTY = DictionaryClasses("", "")
    }
}

/**
 * A value this binding can put inside a container.
 *
 * The scalar and text members are what the two engine dicts above need; [Instance] is what a `List<Node2D>`
 * or a `Map<String, RefCounted>` needs, and it is the only member that can fail to build for a *semantic*
 * reason: an id whose object is already gone has no pointer to write, so the whole container is refused.
 */
internal sealed class CValue {
    class Text(val value: String, val isDebuggerPlaceholder: Boolean = false) : CValue()

    /** `name` and `class_name` are StringNames in the engine's own dicts, not Strings. */
    class Name(val value: String) : CValue()

    class Number(val value: Long) : CValue()
    class Decimal(val value: Double) : CValue()
    class Flag(val value: Boolean) : CValue()

    /**
     * An engine Variant this binding can see but does not own, copied.
     *
     * B7b's `_debug_get_stack_level_locals` reports the *caller's* argument Variants, which live in the engine's
     * own argument array for the duration of one call. [variantCopyInto] takes an independent reference, so the
     * dictionary this ends up in can be handed to the engine and destroyed without touching that array.
     */
    class Copy(val source: GDExtensionConstVariantPtr?) : CValue()

    /**
     * The current value of an `@Export` property, written by the property channel's own [PropValue.writeInto].
     *
     * Going through that one writer is the point: `_debug_get_stack_level_members` and the Inspector then cannot
     * disagree about what a property's value *is*, which is the same single-implementation rule the element
     * scalars below follow.
     */
    class Prop(val value: PropValue) : CValue()

    /**
     * An engine object, carried as its instance id.
     *
     * The id is the value on both sides of this class: reading an element answers the id without dereferencing
     * anything ([liveObjectId]), and writing one looks the id up in `ObjectDB` first, so a container can refuse
     * a dead element rather than hand GDScript an OBJECT Variant whose pointer dangles.
     */
    class Instance(val value: Long) : CValue()

    /**
     * A NIL Variant, needed as the `script` argument of the typed container constructors below: those arguments
     * are declared `Variant::NIL`, so the call has to hand over a *constructed NIL*, not a missing pointer.
     */
    object Nil : CValue()

    class Items(
        val items: List<CValue>,
        val elementBuiltin: Long = 0,
        val elementClass: String = "",
        val packedType: GDExtensionVariantType? = null,
        val engineKeyHash: Long? = null,
        val elementScriptId: Long = 0L,
    ) : CValue()

    /**
     * P5-187 — one `PackedStringArray`, the element of the nested string-array shape
     * (`List<List<String>>` ↔ typed `Array[PackedStringArray]`, [readPackedStringRows]). Built through [buildPacked].
     */
    class PackedTexts(val values: List<String>) : CValue()

    class Packed(val type: GDExtensionVariantType, val items: List<CValue>) : CValue()

    class LineColors(val colors: Map<Int, godot.scripting.Color>) : CValue()

    class FileDictionary(
        val entries: List<Pair<CValue, CValue>>,
        val keyBuiltin: Long = 0,
        val valueBuiltin: Long = 0,
        val engineKeyHash: Long? = null,
        val classes: DictionaryClasses = DictionaryClasses.EMPTY,
    ) : CValue()

    /**
     * Dictionary entries: the key is a String because that is what the engine's own literals are.
     *
     * A non-zero [valueBuiltin] asks for a *typed* dictionary. That is not cosmetic: the scene loader only turns a
     * saved `NodePath` back into a node when the dictionary it gets reports an OBJECT value class
     * (`dict.get_typed_value_builtin() == OBJECT && ClassDB::is_parent_class(class, "Node")`,
     * [scene/resources/packed_scene.cpp:693-716](file:///Users/brian/projects/MMORPG/godot/scene/resources/packed_scene.cpp#L693)),
     * so an untyped answer would leave the loaded property holding paths.
     */
    class Entries(
        val entries: List<Pair<String, CValue>>,
        val valueBuiltin: Long = 0,
        val valueClass: String = "",
        val typedStringKeys: Boolean = false,
    ) : CValue()
}

/**
 * The instance id an OBJECT Variant carries, or null when the Variant is not an object, the proc is missing, or
 * the object it names is gone — [godot.binding.Gd.variantGetObjectInstanceId]'s note says why that read is the
 * safe one, and why the pointer form is not.
 *
 * "Gone" is counted as `obj_gone`: a driver has to be able to tell a refusal that came from a freed object from
 * one that came from a wrong Variant type, and `container_fail` alone cannot say which. A **null** object is not
 * counted, because that is a different question. `variant_get_object_instance_id` answers `ObjData::id`
 * ([core/variant/variant.cpp:1549-1557](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L1549)),
 * and that field survives the object's death — so a non-zero id that `ObjectDB` no longer resolves is a lifetime
 * event, while 0 is an answer that never named an object. The second is what a `Node?`-shaped engine answer looks
 * like, and `api_probe` case E pins that it reaches Kotlin as `null` without moving the cell: eight other scenes
 * read `obj_gone` as their dead-object signal, and a routine "not found" would drown them.
 */
internal fun liveObjectId(slot: GDExtensionConstVariantPtr?): Long? =
    checkedObjectId(slot)?.takeUnless { it == 0L }

/** Preserve an explicitly empty OBJECT as zero. Missing ABI support and stale handles still fail. */
internal fun checkedObjectId(slot: GDExtensionConstVariantPtr?): Long? {
    if (slot == null) return null
    val read = Gd.variantGetObjectInstanceId ?: return null
    val id = read.invoke(slot).toLong()
    if (id == 0L) return 0L
    if (!NodeAccess.isAlive(id)) {
        KotlinScriptType.count("obj_gone")
        return null
    }
    return id
}

/**
 * Builds [this] into a fresh, *initialised* slot of [mem] and returns it, or returns null when nothing was
 * constructed. Every container rolls back its own construction if an element fails, so "null" always means
 * "there is nothing to destroy" — the distinction that matters when a slot is uninitialised rather than empty.
 */
internal fun CValue.build(mem: MemScope): VariantSlot? = when (this) {
    is CValue.Packed -> buildPacked(mem, type, items)
    is CValue.PackedTexts -> buildPacked(mem, GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY, values.map { CValue.Text(it) })
    is CValue.Text -> {
        val slot = VariantSlot.uninitialized(mem)
        if (variantWriteString(slot.pointer, value)) slot else null
    }
    is CValue.Name -> {
        val slot = VariantSlot.uninitialized(mem)
        if (variantWriteStringName(slot, value)) slot else {
            slot.destroy()
            null
        }
    }
    is CValue.Number -> {
        val slot = VariantSlot.uninitialized(mem)
        if (variantWriteInt(slot.pointer, value)) slot else null
    }
    is CValue.Decimal -> {
        val slot = VariantSlot.uninitialized(mem)
        if (variantWriteFloat(slot.pointer, value)) slot else null
    }
    is CValue.Flag -> {
        val slot = VariantSlot.uninitialized(mem)
        if (variantWriteBool(slot.pointer, value)) slot else null
    }
    is CValue.Copy -> {
        val slot = VariantSlot.uninitialized(mem)
        if (variantCopyInto(slot, source)) slot else null
    }
    is CValue.Prop -> {
        val slot = VariantSlot.uninitialized(mem)
        if (value.writeInto(slot.pointer)) slot else null
    }
    is CValue.Instance -> {
        val pointer = NodeAccess.pointerOrNull(value)
        val toVariant = if (pointer == null) null else Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_OBJECT)
        if (pointer == null || toVariant == null) {
            KotlinScriptType.count("obj_gone")
            null
        } else {
            // `PtrFromVariant<Object *>::variant_from_type` is `memnew_placement(r_ret, Variant(*(Object **)p_from))`
            // — p_from is the *address of* the object pointer, which is why this allocates a holder rather than
            // passing the pointer itself. The constructed Variant then takes its own reference for a RefCounted
            // (`ObjData::ref_pointer` → `init_ref()`), and the caller's `destroy()` drops it once the element copy
            // inside the array has been made, so the net handover is one reference held by the engine's container.
            val slot = VariantSlot.uninitialized(mem)
            val holder = mem.alloc<COpaquePointerVar>()
            holder.value = pointer
            toVariant.invoke(slot.pointer, holder.ptr)
            slot
        }
    }
    is CValue.Nil -> {
        val slot = VariantSlot.uninitialized(mem)
        if (variantWriteNil(slot.pointer)) slot else null
    }
    is CValue.Items -> {
        val slot = if (elementBuiltin == 0L) {
            constructBasic(mem, GDEXTENSION_VARIANT_TYPE_ARRAY)
        } else {
            typedArraySlot(mem, elementBuiltin, elementClass, elementScriptId)
        } ?: return null
        for (item in items) {
            val child = item.build(mem)
            if (child == null || !arrayAppend(slot, child)) {
                child?.destroy()
                slot.destroy()
                KotlinScriptType.count("container_fail")
                return null
            }
            child.destroy()
        }
        slot
    }
    is CValue.LineColors -> {
        val slot = constructBasic(mem, GDEXTENSION_VARIANT_TYPE_DICTIONARY) ?: return null
        for ((column, color) in colors) {
            val child = CValue.Entries(listOf("color" to CValue.Prop(ColorValue(color)))).build(mem)
            if (child == null || !dictAssign(slot, column.toLong(), child)) {
                child?.destroy()
                slot.destroy()
                KotlinScriptType.count("container_fail")
                return null
            }
            child.destroy()
        }
        slot
    }
    is CValue.FileDictionary -> buildDictionaryEntries(mem, entries, keyBuiltin, valueBuiltin, rejectDuplicateKeys = true, classes = classes)
    is CValue.Entries -> {
        val slot = if (valueBuiltin == 0L && !typedStringKeys) {
            constructBasic(mem, GDEXTENSION_VARIANT_TYPE_DICTIONARY)
        } else {
            typedDictionarySlot(mem, valueBuiltin, valueClass)
        } ?: return null
        for ((key, entry) in entries) {
            val child = entry.build(mem)
            if (child == null || !dictAssign(slot, key, child)) {
                child?.destroy()
                slot.destroy()
                KotlinScriptType.count("container_fail")
                return null
            }
            child.destroy()
        }
        slot
    }
}

/** `variant_construct` with zero arguments — the only documented way to make an empty container Variant. */
internal fun constructBasic(mem: MemScope, type: GDExtensionVariantType): VariantSlot? {
    val construct = Gd.variantConstruct ?: return null
    val slot = VariantSlot.uninitialized(mem)
    val error = mem.alloc<GDExtensionCallError>()
    error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
    construct.invoke(type, slot.pointer, null, 0, error.ptr)
    if (error.error != GDEXTENSION_CALL_OK) {
        // A failed match still leaves the `Variant` the proc placement-constructed, so NIL is alive here and
        // must be released like any other slot.
        KotlinScriptType.count("container_fail")
        slot.destroy()
        return null
    }
    return slot
}

/**
 * An empty `Array` whose elements are typed as [elementBuiltin] — the engine's own `Variant::Type` number — with
 * the engine class [elementClass] when that type is OBJECT, built through the constructor the engine itself
 * registers as `Array(base, type, class_name, script)`
 * ([core/variant/variant_construct.cpp:205](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_construct.cpp#L205),
 * argument types at [core/variant/variant_construct.h:552-571](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_construct.h#L552)).
 *
 * This is the only typing route a GDExtension has, and it is worth stating why the two alternatives are closed:
 *  * `array_set_typed` takes `GDExtensionTypePtr p_self` and casts it straight to `Array *`
 *    ([core/extension/gdextension_interface.cpp:1305-1309](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1305)),
 *    i.e. the *payload*, and the payload of a Variant is not the Variant address — `Variant::operator Array()`
 *    reads `reinterpret_cast<const Array *>(_data._mem)`
 *    ([core/variant/variant.cpp:2161-2166](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L2161))
 *    and `Type type` precedes `_data` ([core/variant/variant.h:168](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L168)).
 *    Deriving that offset is an ABI assumption this binding has no reason to make when a documented constructor exists.
 *  * `Array::set_typed` is a C++ method, not a script-visible builtin one: `doc/classes/Array.xml` lists
 *    `is_typed`/`get_typed_builtin`/`get_typed_class_name` and no `set_typed`, so `variant_call` cannot reach it.
 *
 * Typing is not cosmetic on either side of the scene file. `SceneState::pack` only rewrites a container's node
 * references into `NodePath`s when the container reports `PROPERTY_HINT_TYPE_STRING` with an OBJECT/NODE_TYPE
 * element, and the loader only turns those paths back into nodes for a *typed* container
 * ([scene/resources/packed_scene.cpp:693-716](file:///Users/brian/projects/MMORPG/godot/scene/resources/packed_scene.cpp#L693)),
 * so an untyped answer would save pointers that cannot be saved and load back paths that cannot be resolved.
 *
 * The fourth argument takes the Script for a serialized object-typed key, or NIL for native classes.
 */
internal fun typedArraySlot(mem: MemScope, elementBuiltin: Long, elementClass: String, scriptId: Long = 0L): VariantSlot? =
    typedContainer(
        mem = mem,
        type = GDEXTENSION_VARIANT_TYPE_ARRAY,
        arguments = listOf(
            CValue.Number(elementBuiltin),
            CValue.Name(elementClass),
            if (scriptId == 0L) CValue.Nil else CValue.Instance(scriptId),
        ),
        cell = "typed_array_fail",
    )

/**
 * The same for a `Dictionary`: `Dictionary(base, key_type, key_class, key_script, value_type, value_class, value_script)`.
 *
 * Existing script exports use STRING keys. Generated typed Dictionary accessors supply the dump's key type.
 */
internal fun typedDictionarySlot(
    mem: MemScope, valueBuiltin: Long, valueClass: String,
    keyBuiltin: Long = GDEXTENSION_VARIANT_TYPE_STRING.toLong(), keyClass: String = "",
    keyScriptId: Long = 0L, valueScriptId: Long = 0L,
): VariantSlot? =
    typedContainer(
        mem = mem,
        type = GDEXTENSION_VARIANT_TYPE_DICTIONARY,
        arguments = listOf(
            CValue.Number(keyBuiltin),
            CValue.Name(keyClass),
            if (keyScriptId == 0L) CValue.Nil else CValue.Instance(keyScriptId),
            CValue.Number(valueBuiltin),
            CValue.Name(valueClass),
            if (valueScriptId == 0L) CValue.Nil else CValue.Instance(valueScriptId),
        ),
        cell = "typed_dict_fail",
    )

/** [type] of an empty container, reconstructed from an empty base with [arguments] appended after it. */
private fun typedContainer(
    mem: MemScope,
    type: GDExtensionVariantType,
    arguments: List<CValue>,
    cell: String,
): VariantSlot? {
    val construct = Gd.variantConstruct ?: return null
    val base = constructBasic(mem, type) ?: return null
    val built = ArrayList<VariantSlot>(arguments.size)
    for (argument in arguments) {
        val slot = argument.build(mem)
        if (slot == null) {
            built.forEach { it.destroy() }
            base.destroy()
            KotlinScriptType.count(cell)
            return null
        }
        built.add(slot)
    }
    val typed = VariantSlot.uninitialized(mem)
    val error = mem.alloc<GDExtensionCallError>()
    error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
    mem.allocArray<GDExtensionConstVariantPtrVar>(arguments.size + 1).also { args ->
        args[0] = base.pointer
        for (index in arguments.indices) args[index + 1] = built[index].pointer
        construct.invoke(type, typed.pointer, args, arguments.size + 1, error.ptr)
    }
    base.destroy()
    built.forEach { it.destroy() }
    if (error.error != GDEXTENSION_CALL_OK) {
        // The proc placement-constructs whatever it answers, so a refused match still owns a Variant to release.
        typed.destroy()
        KotlinScriptType.count(cell)
        return null
    }
    return typed
}

/** Populate the engine-owned placeholder with copied metadata and default values. */
internal fun updatePlaceholder(placeholder: GDExtensionScriptInstancePtr, properties: List<ScriptProperty>) = memScoped {
    val update = requireNotNull(Gd.placeholderUpdate)
    val toArray = requireNotNull(Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_ARRAY))
    val toDict = requireNotNull(Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_DICTIONARY))
    // Matrix 2.4 — the placeholder's list carries the per-script section headers too (the editor's Inspector reads
    // this one for a non-tool script); its defaults below stay keyed by the real properties only.
    val metadata = CValue.Items(
        withScriptCategories(properties).map { propertyDict(it.name, it.type, it.hint.toLong(), it.hintString, it.usage.toLong(), it.className) }
    ).build(this) ?: error("Could not construct placeholder property list")
    try {
        val defaults = CValue.Entries(
            properties.mapNotNull { property ->
                val value = when (val default = property.default) {
                    is IntValue -> CValue.Number(default.value)
                    is FloatValue -> CValue.Decimal(default.value)
                    is StringValue -> CValue.Text(default.value)
                    is BoolValue -> CValue.Flag(default.value)
                    // P2-1: a math struct is written by its own value class, through the shared codec.
                    is MathPropValue -> CValue.Prop(default)
                    is NodePathValue -> CValue.Prop(default)
                    is RidPropValue -> CValue.Prop(default)
                    // P5-114 — a debugger-only value is never a property default.
                    is DynamicDebugValue, is EncodedDebugObjectId, is CompoundSignalValue,
                    EmptyCompoundCallableValue -> return@mapNotNull null
                    is StringNameValue -> CValue.Name(default.value.text)
                    // P5-92 — the empty `Callable()` / `Signal()` an unset export holds, written by its own value class.
                    is CallableValue, is SignalValue -> CValue.Prop(default)
                    // A tool button has no stored value; the placeholder needs no default for it.
                    is MethodCallableValue -> return@mapNotNull null
                    // A null object gets no entry at all: `PlaceHolderScriptInstance::get` answers NIL for a name
                    // the map does not hold, which is the value the property has, and there is no pointer to write.
                    is ObjectValue -> if (default.instanceId == 0L) return@mapNotNull null else CValue.Instance(default.instanceId)
                    /**
                     * The default value as the metadata entry the placeholder needs.
                     *
                     * A container keeps its own element typing rather than being re-derived here: the placeholder
                     * shows the Inspector the *shape* of the property, and an empty `Array[float]` default has to
                     * arrive as a typed empty array or the Inspector would offer the untyped widget and the saved
                     * scene would lose the element rule. Bounded nested exports write through their own value codec.
                     */
                    is BooleanRowsValue, is PackedStringRowsValue, is PackedVector2RowsValue, is PackedByteRowsValue, is PackedBytePagesValue,
                    is PackedFloat32MapValue,
                    is PackedFloat64MapValue,
                    is NamedPackedByteMapValue, is NamedPackedInt32MapValue, is NamedPackedInt64MapValue,
                    is NamedPackedFloat32MapValue, is NamedPackedFloat64MapValue,
                    is NamedPackedStringMapValue,
                    is PathResourceMapValue, is NamedResourceMapValue, is ResourceGroupsValue<*, *>, is ResourceRowsValue<*>,
                    is PathPackedVector3MapValue, is PathPackedInt32GroupsValue,
                    is PathPackedVector2MapValue, is PathPackedColorMapValue,
                    is NamedPackedVector2MapValue, is NamedPackedVector3MapValue,
                    is NamedPackedVector4MapValue, is NamedPackedColorMapValue,
                    is PackedVector2GroupsValue, is PackedVector3GroupsValue, is NamedPackedVector3GroupsValue,
                    is PackedVector4GroupsValue, is PackedColorGroupsValue,
                    is NamedPackedByteGroupsValue, is NamedPackedInt32GroupsValue, is NamedPackedInt64GroupsValue,
                    is NamedPackedFloat32GroupsValue, is NamedPackedFloat64GroupsValue, is NamedPackedColorGroupsValue,
                    is NamedPackedVector2GroupsValue, is NamedPackedVector4GroupsValue, is NamedPackedStringGroupsValue,
                    is PackedFloat32GroupsValue, is PackedFloat64GroupsValue,
                    is PackedInt32GroupsValue, is PackedInt64GroupsValue, is PackedStringGroupsValue, is PackedByteGroupsValue,
                    is PackedByteMapValue, is PackedStringMapValue, is PackedInt32MapValue, is PackedInt64MapValue, is PackedVector2MapValue, is PackedVector3MapValue, is PackedVector4MapValue, is PackedColorMapValue,
                    is LongRowsValue, is NullableLongRowsValue, is NullableStringRowsValue, is NullableBooleanRowsValue,
                    is DoubleRowsValue, is NullableDoubleRowsValue,
                    is IntRowsValue, is NullableIntRowsValue,
                    is IntRowMapValue,
                    is NullableIntRowMapValue,
                    is IntKeyIntRowMapValue,
                    is UIntRowMapValue,
                    is NullableUIntRowMapValue,
                    is IntKeyUIntRowMapValue,
                    is ShortRowMapValue,
                    is NullableShortRowMapValue,
                    is IntKeyShortRowMapValue,
                    is IntKeyNullableShortRowMapValue,
                    is UShortRowMapValue,
                    is NullableUShortRowMapValue,
                    is IntKeyUShortRowMapValue,
                    is IntKeyNullableUShortRowMapValue,
                    is ByteRowMapValue,
                    is NullableByteRowMapValue,
                    is IntKeyByteRowMapValue,
                    is IntKeyNullableByteRowMapValue,
                    is UByteRowMapValue,
                    is NullableUByteRowMapValue,
                    is IntKeyUByteRowMapValue,
                    is IntKeyNullableUByteRowMapValue,
                    is IntKeyNullableUIntRowMapValue,
                    is IntKeyNullableIntRowMapValue,
                    is DoubleRowMapValue, is NullableDoubleRowMapValue,
                    is IntKeyDoubleRowMapValue, is IntKeyNullableDoubleRowMapValue,
                    is StringRowMapValue, is NullableStringRowMapValue,
                    is IntKeyStringRowMapValue, is IntKeyNullableStringRowMapValue,
                    is BooleanRowMapValue, is NullableBooleanRowMapValue,
                    is IntKeyBooleanRowMapValue, is IntKeyNullableBooleanRowMapValue, is LongRowMapValue,
                    is NullableLongRowMapValue, is IntKeyLongRowMapValue, is IntKeyNullableLongRowMapValue,
                    is NestedInt64MapValue,
                    is IntKeyNestedNullableInt64MapValue,
                    is IntKeyNestedInt64MapValue, is NameKeyNestedInt64MapValue, is NameKeyNestedNullableInt64MapValue,
                    is NestedNullableInt64MapValue, is NameKeyNestedDoubleMapValue,
                    is NameKeyNestedNullableDoubleMapValue, is IntKeyNestedDoubleMapValue,
                    is IntKeyNestedNullableDoubleMapValue, is NestedDoubleMapValue,
                    is NestedNullableDoubleMapValue -> CValue.Prop(default)
                    is ArrayValue -> CValue.Items(
                        default.items.map { it.toContainerElement() ?: return@mapNotNull null },
                        default.elementBuiltin,
                        default.elementClass,
                    )
                    is IntKeyIntegerDictionaryValue, is IntKeyDoubleDictionaryValue,
                    is IntKeyBooleanDictionaryValue, is IntKeyStringDictionaryValue,
                    is IntKeyStringNameDictionaryValue, is IntKeyNodePathDictionaryValue,
                    is IntKeyVector2DictionaryValue, is IntKeyVector2iDictionaryValue -> CValue.Prop(default)
                    is DictionaryValue -> CValue.Entries(
                        default.entries.map { (key, value) ->
                            key to (value.toContainerElement() ?: return@mapNotNull null)
                        },
                        default.valueBuiltin,
                        default.valueClass,
                        default.typedStringKeys,
                    )
                }
                property.name to value
            }
        ).build(this) ?: error("Could not construct placeholder defaults")
        try {
            val array = alloc<COpaquePointerVar>()
            val dictionary = alloc<COpaquePointerVar>()
            toArray.invoke(array.ptr, metadata.pointer)
            toDict.invoke(dictionary.ptr, defaults.pointer)
            try { update.invoke(placeholder, array.ptr, dictionary.ptr) }
            finally {
                Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_DICTIONARY)?.invoke(dictionary.ptr)
                Gd.variantGetPtrDestructor?.invoke(GDEXTENSION_VARIANT_TYPE_ARRAY)?.invoke(array.ptr)
            }
        } finally { defaults.destroy() }
    } finally { metadata.destroy() }
}

/** `array.append(value)` through `variant_call`; the return slot is a fresh Variant the engine constructs. */
internal fun arrayAppend(array: VariantSlot, value: VariantSlot): Boolean {
    val call = Gd.variantCall ?: return false
    val method = cachedStringName("append")
    memScoped {
        val arguments = allocArray<GDExtensionConstVariantPtrVar>(1)
        arguments[0] = value.pointer
        val result = VariantSlot.uninitialized(this)
        val error = alloc<GDExtensionCallError>()
        error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
        call.invoke(array.pointer, method.address, arguments, 1, result.pointer, error.ptr)
        result.destroy()
        if (error.error != GDEXTENSION_CALL_OK) {
            KotlinScriptType.count("container_fail")
            return false
        }
        return true
    }
}

/** `dict[key] = value` through `variant_set_keyed`; for a Dictionary this inserts a missing key. */
internal fun dictAssign(dict: VariantSlot, key: String, value: VariantSlot): Boolean =
    dictAssign(dict, value) { variantWriteString(it.pointer, key) }

private fun dictAssign(dict: VariantSlot, key: StringName, value: VariantSlot): Boolean =
    dictAssign(dict, value) { variantWriteStringName(it.pointer, key.text) }

private fun dictAssign(dict: VariantSlot, key: Long, value: VariantSlot): Boolean =
    dictAssign(dict, value) { variantWriteInt(it.pointer, key) }

private inline fun dictAssign(dict: VariantSlot, value: VariantSlot, writeKey: (VariantSlot) -> Boolean): Boolean {
    memScoped {
        val keySlot = VariantSlot.uninitialized(this)
        if (!writeKey(keySlot)) return false
        try {
            return dictAssign(this, dict, keySlot, value)
        } finally {
            keySlot.destroy()
        }
    }
}

private fun dictAssign(mem: MemScope, dict: VariantSlot, key: VariantSlot, value: VariantSlot): Boolean {
    val assign = Gd.variantSetKeyed ?: return false
    val valid = mem.alloc<UByteVar>().also { it.value = 0.toUByte() }
    assign.invoke(dict.pointer, key.pointer, value.pointer, valid.ptr)
    if (valid.value != 0.toUByte()) return true
    KotlinScriptType.count("container_fail")
    return false
}

/** Builds a snapshot, discarding the whole dictionary if an entry cannot be written. */
internal fun buildDictionaryEntries(
    mem: MemScope, entries: List<Pair<CValue, CValue>>, keyBuiltin: Long, valueBuiltin: Long,
    rejectDuplicateKeys: Boolean = false, classes: DictionaryClasses = DictionaryClasses.EMPTY,
): VariantSlot? {
    val dictionary = if (keyBuiltin == 0L && valueBuiltin == 0L) {
        constructBasic(mem, GDEXTENSION_VARIANT_TYPE_DICTIONARY)
    } else {
        typedDictionarySlot(mem, valueBuiltin, classes.value, keyBuiltin, classes.key, classes.keyScriptId, classes.valueScriptId)
    } ?: return null
    for ((key, value) in entries) {
        val written = memScoped {
            val keySlot = key.build(this) ?: return@memScoped false
            try {
                val valueSlot = value.build(this) ?: return@memScoped false
                try {
                    dictAssign(this, dictionary, keySlot, valueSlot)
                } finally {
                    valueSlot.destroy()
                }
            } finally {
                keySlot.destroy()
            }
        }
        if (!written) {
            dictionary.destroy()
            KotlinScriptType.count("container_fail")
            return null
        }
    }
    if (rejectDuplicateKeys) {
        // Compare the staged dictionary using Godot's key equality, including StringName/String and normalized NodePath.
        val size = callNoArgs(mem, dictionary.pointer, "size")
        val distinct = size != null && variantReadInt(size.pointer) == entries.size.toLong()
        size?.destroy()
        if (!distinct) {
            dictionary.destroy()
            KotlinScriptType.count("container_fail")
            return null
        }
    }
    return dictionary
}

/** The shared method/property writer for integer-keyed enum dictionaries. */
internal fun buildIntKeyLongDictionary(
    mem: MemScope, value: Map<Long, Long?>, valueType: GDExtensionVariantType,
): VariantSlot? = buildIntKeyScalarDictionary(mem, value, valueType) { CValue.Number(it) }

internal fun buildIntKeyNullableDoubleDictionary(mem: MemScope, value: Map<Long, Double?>): VariantSlot? =
    buildIntKeyScalarDictionary(mem, value, GDEXTENSION_VARIANT_TYPE_NIL) { CValue.Decimal(it) }

internal fun buildIntKeyNullableBooleanDictionary(mem: MemScope, value: Map<Long, Boolean?>): VariantSlot? =
    buildIntKeyScalarDictionary(mem, value, GDEXTENSION_VARIANT_TYPE_NIL) { CValue.Flag(it) }

internal fun buildIntKeyNullableStringDictionary(mem: MemScope, value: Map<Long, String?>): VariantSlot? =
    buildIntKeyScalarDictionary(mem, value, GDEXTENSION_VARIANT_TYPE_NIL) { CValue.Text(it) }

internal fun buildIntKeyNullableStringNameDictionary(
    mem: MemScope, value: Map<Long, godot.scripting.StringName?>,
): VariantSlot? =
    buildIntKeyScalarDictionary(mem, value, GDEXTENSION_VARIANT_TYPE_NIL) { CValue.Name(it.text) }

internal fun buildIntKeyNullableNodePathDictionary(mem: MemScope, value: Map<Long, NodePath?>): VariantSlot? =
    buildIntKeyScalarDictionary(mem, value, GDEXTENSION_VARIANT_TYPE_NIL) { CValue.Prop(NodePathValue(it)) }

internal fun buildIntKeyNullableVector2Dictionary(mem: MemScope, value: Map<Long, Vector2?>): VariantSlot? =
    buildIntKeyScalarDictionary(mem, value, GDEXTENSION_VARIANT_TYPE_NIL) { CValue.Prop(Vector2Value(it)) }

internal fun buildIntKeyNullableVector2iDictionary(mem: MemScope, value: Map<Long, Vector2i?>): VariantSlot? =
    buildIntKeyScalarDictionary(mem, value, GDEXTENSION_VARIANT_TYPE_NIL) { CValue.Prop(Vector2iValue(it)) }

private inline fun <T : Any> buildIntKeyScalarDictionary(
    mem: MemScope, value: Map<Long, T?>, valueType: GDExtensionVariantType, encode: (T) -> CValue,
): VariantSlot? {
    val entries = value.entries.map { (key, item) ->
        CValue.Number(key) to (item?.let(encode) ?: CValue.Nil)
    }
    return buildDictionaryEntries(mem, entries, GDEXTENSION_VARIANT_TYPE_INT.toLong(), valueType.toLong())
}

/**
 * Fills the `Array` behind a `TypedArray<T>` virtual return slot with [values] and reports how many
 * landed. Returns `-1` when the slot could not even be wrapped.
 *
 * Nothing here owns [arraySlot]: it is the engine's own `Array`, we take a Variant copy of it (which only
 * bumps `ArrayPrivate`'s refcount), mutate through that copy, and destroy the copy.
 */
internal fun fillDictionaryArray(arraySlot: GDExtensionTypePtr?, values: List<CValue>): Int =
    fillVirtualArray(arraySlot, values)

internal fun fillVirtualArray(arraySlot: GDExtensionTypePtr?, values: List<CValue>): Int {
    if (arraySlot == null) return -1
    val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_ARRAY) ?: return -1
    memScoped {
        val array = VariantSlot.uninitialized(this)
        toVariant.invoke(array.pointer, arraySlot)
        var appended = 0
        for (value in values) {
            val child = value.build(this)
            if (child == null) break
            if (arrayAppend(array, child)) appended++
            child.destroy()
        }
        array.destroy()
        return appended
    }
}

/**
 * Writes [entries] into the engine's own `Dictionary` return slot — the same in-place handle [fillVariableDictionary]
 * documents: `PtrToArg<Dictionary>::EncodeT` is the dictionary itself, and a Variant built over it shares it.
 * Answers how many keys landed, or -1 when the slot could not be wrapped.
 */
internal fun fillDictionary(slot: GDExtensionTypePtr?, entries: List<Pair<String, CValue>>): Int {
    if (slot == null) return -1
    val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_DICTIONARY) ?: return -1
    memScoped {
        val dict = VariantSlot.uninitialized(this)
        toVariant.invoke(dict.pointer, slot)
        var assigned = 0
        for ((key, value) in entries) {
            val child = value.build(this) ?: break
            if (dictAssign(dict, key, child)) assigned++
            child.destroy()
        }
        dict.destroy()
        return assigned
    }
}

/**
 * Writes the `{namesKey: [...], "values": [...]}` shape the three variable virtuals of
 * `ScriptLanguageExtension` answer with, into the engine's own `Dictionary` return slot.
 *
 * The shape is the consumer's, not ours: `debug_get_stack_level_locals` reads `ret["locals"]` as a
 * `PackedStringArray` and `ret["values"]` as an `Array`
 * ([core/object/script_language_extension.h:596-614](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L596)),
 * `_members` reads `"members"` (:616-634) and `_globals` reads `"globals"` (:643-661). An `Array` of Strings
 * converts elementwise into the `PackedStringArray` the engine assigns it to
 * ([core/variant/variant.cpp:2209-2215](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L2209)),
 * so no packed-array writer is needed — 4.8 exports none.
 *
 * Two invariants the engine enforces on the result, both of which the caller has to hold:
 *  * the name list and the value list are the same length. `RemoteDebugger`'s `get_stack_frame_vars` handler
 *    asserts it ([core/debugger/remote_debugger.cpp:507-518](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L507))
 *    with `ERR_FAIL_COND`, i.e. a mismatch drops the whole variable list mid-stop. Taking one list of *pairs*
 *    is what makes a mismatch unrepresentable here rather than merely checked;
 *  * a dictionary with *no* keys means "no information" (`if (ret.is_empty()) return;`), which is why an
 *    answer of zero variables still writes both keys — the engine then reads two empty arrays rather than
 *    concluding the virtual never ran.
 *
 * Reaching the slot is the same trick [fillDictionaryArray] documents for `Array`: `PtrToArg<Dictionary>::EncodeT`
 * **is** `Dictionary` ([core/variant/method_ptrcall.h:217](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L217))
 * and the codegen hands over the address of a live, default-constructed one
 * ([core/object/gdvirtual.gen.h:424](file:///Users/brian/projects/MMORPG/godot-kotlin/tools/godot-simulator-source/core/object/gdvirtual.gen.h#L424)),
 * so `get_variant_from_type_constructor(DICTIONARY)` over it yields a Variant sharing that dictionary — and in
 * Godot 4 a `Dictionary` write through one handle is visible through the other, because it is a reference, not
 * a copy-on-write value.
 */
internal fun fillVariableDictionary(
    slot: GDExtensionTypePtr?,
    namesKey: String,
    variables: List<Pair<String, CValue>>,
): Boolean {
    if (slot == null) return false
    val toVariant = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_DICTIONARY) ?: return false
    memScoped {
        val dictionary = VariantSlot.uninitialized(this)
        toVariant.invoke(dictionary.pointer, slot)
        val namesSlot = CValue.Items(variables.map { CValue.Text(it.first) }).build(this)
        val valuesSlot = CValue.Items(variables.map { it.second }).build(this)
        val written = namesSlot != null && valuesSlot != null &&
            dictAssign(dictionary, namesKey, namesSlot) && dictAssign(dictionary, "values", valuesSlot)
        namesSlot?.destroy()
        valuesSlot?.destroy()
        dictionary.destroy()
        return written
    }
}

/** One `GDExtensionPropertyInfo`-shaped dictionary, matching `PropertyInfo::operator Dictionary`. */
internal fun propertyDict(
    name: String,
    type: GDExtensionVariantType,
    hint: Long = 0,
    hintString: String = "",
    usage: Long = PROPERTY_USAGE_DEFAULT.toLong(),
    className: String = "",
): CValue.Entries = CValue.Entries(
    listOf(
        "name" to CValue.Name(name),
        "class_name" to CValue.Name(className),
        "type" to CValue.Number(type.toLong()),
        "hint" to CValue.Number(hint),
        "hint_string" to CValue.Text(hintString),
        "usage" to CValue.Number(usage),
    )
)

/** One `MethodInfo`-shaped dictionary, matching `MethodInfo::operator Dictionary` minus `hash`/`id`. */
internal fun methodDict(
    name: String,
    arguments: List<CValue>,
    returnType: GDExtensionVariantType,
    flags: Long = METHOD_FLAGS_DEFAULT,
    defaultArgs: List<CValue> = emptyList(),
    returnEnumClass: String = "",
    returnUsage: UInt = PROPERTY_USAGE_DEFAULT,
): CValue.Entries = CValue.Entries(
    listOf(
        "name" to CValue.Name(name),
        "args" to CValue.Items(arguments),
        // `MethodInfo::operator Dictionary` (core/object/method_info.cpp:42-46) writes the trailing defaults here,
        // in the same order the parameters appear, and GDScript's editor completion reads this key.
        "default_args" to CValue.Items(defaultArgs),
        "flags" to CValue.Number(flags),
        "return" to propertyDict("result", returnType, usage = returnUsage.toLong(), className = returnEnumClass),
    )
)

/**
 * The element rules, written once.
 *
 * The documented rule is that a container's element rule *is* the scalar parameter rule applied elementwise —
 * `List<Double>` widens an INT exactly as `doubleArg` does, `List<Boolean>` refuses one exactly as `boolArg` does,
 * an object element is class-tested exactly as a scalar object parameter is. That sentence is only true if one
 * implementation backs both channels, so these functions are what [godot.scripting.ScriptCallFrame]'s container
 * parameters and [godot.scripting.SignalArgs]'s container getters both call. A second copy would be free to drift,
 * and a drift between two "identical" rules is the kind of bug no driver catches, because each channel is tested
 * against its own copy.
 *
 * Every rule is all-or-nothing: the first element that is not of the declared shape refuses the whole container,
 * which is what `[1, "two"]` handed to a `List<Long>` measures. Nothing here counts — a refusal is attributed where
 * it is *asked for* (`err_invalid_argument` at a parameter, `sig_arg_refused` at a getter), because one event should
 * raise one cell.
 */
internal object ContainerRules {
    /** A `List<Long>` rule: engine INT only — a FLOAT truncates and a BOOL is not a number to this boundary. */
    fun longs(items: List<CValue>): List<Long>? = scalars(items) { (it as? CValue.Number)?.value }

    /** Nullable engine enum elements cross as INT or NIL in a Variant container. */
    fun nullableLongs(items: List<CValue>): List<Long?>? = nullableScalars(items) { (it as? CValue.Number)?.value }

    /** FLOAT only for present elements. Widening INT would lose values beyond Double's integer precision. */
    fun nullableDoubles(items: List<CValue>): List<Double?>? = nullableScalars(items) { (it as? CValue.Decimal)?.value }

    /** A `List<Double>` rule — [godot.scripting.ScriptCallFrame]'s `doubleArg`: FLOAT, or INT widened. */
    fun doubles(items: List<CValue>): List<Double>? = scalars(items) { value ->
        when (value) {
            is CValue.Decimal -> value.value
            is CValue.Number -> value.value.toDouble()
            else -> null
        }
    }

    /** A `List<Boolean>` rule: BOOL only. GDScript's truthiness is not a conversion this boundary performs. */
    fun booleans(items: List<CValue>): List<Boolean>? = scalars(items) { (it as? CValue.Flag)?.value }

    fun nullableBooleans(items: List<CValue>): List<Boolean?>? = nullableScalars(items) { (it as? CValue.Flag)?.value }

    /** A `List<String>` rule. A STRING_NAME element is text already — [containerElement] normalised it on the read. */
    fun texts(items: List<CValue>): List<String>? = scalars(items) { (it as? CValue.Text)?.value }

    fun nullableStrings(items: List<CValue>): List<String?>? = nullableScalars(items) { (it as? CValue.Text)?.value }

    /** Preserve the native NODE_PATH tag and distinguish empty paths from NIL. */
    fun nullableNodePaths(items: List<CValue>): List<NodePath?>? = nullableScalars(items, ::nodePath)

    private fun nodePath(value: CValue): NodePath? = ((value as? CValue.Prop)?.value as? NodePathValue)?.value

    /** Preserve the native VECTOR2 tag and distinguish a zero vector from NIL. */
    fun nullableVector2s(items: List<CValue>): List<Vector2?>? = nullableScalars(items, ::vector2)

    private fun vector2(value: CValue): Vector2? = ((value as? CValue.Prop)?.value as? Vector2Value)?.value

    fun nullableVector2is(items: List<CValue>): List<Vector2i?>? = nullableScalars(items, ::vector2i)

    private fun vector2i(value: CValue): Vector2i? = ((value as? CValue.Prop)?.value as? Vector2iValue)?.value

    /**
     * The instance ids of a container whose every element is an engine object.
     *
     * Two refusals can already have happened before this runs, both at the walk rather than here: a scalar element
     * is a `Number`/`Text`/`Flag` and so is not an `Instance`, and an element whose object died was refused by
     * [liveObjectId], which counted `obj_gone` and ended the walk as `container_fail`. The caller therefore sees
     * null in both cases and attributes nothing new — the ledger already says which of the two it was.
     */
    fun ids(items: List<CValue>): List<Long>? = scalars(items) { (it as? CValue.Instance)?.value }

    /** A `Map<String, Long>` rule. Keys are text because [readDictionary] refuses a dictionary that is not. */
    fun longMap(pairs: List<Pair<CValue, CValue>>): Map<String, Long>? = values(pairs, ::longs)

    fun nullableLongMap(pairs: List<Pair<CValue, CValue>>): Map<String, Long?>? = values(pairs, ::nullableLongs)

    fun nullableDoubleMap(pairs: List<Pair<CValue, CValue>>): Map<String, Double?>? = values(pairs, ::nullableDoubles)

    fun nullableBooleanMap(pairs: List<Pair<CValue, CValue>>): Map<String, Boolean?>? = values(pairs, ::nullableBooleans)

    fun nullableStringMap(pairs: List<Pair<CValue, CValue>>): Map<String, String?>? = values(pairs, ::nullableStrings)

    fun nullableNodePathMap(pairs: List<Pair<CValue, CValue>>): Map<String, NodePath?>? = values(pairs, ::nullableNodePaths)

    fun nullableVector2Map(pairs: List<Pair<CValue, CValue>>): Map<String, Vector2?>? = values(pairs, ::nullableVector2s)

    fun nullableVector2iMap(pairs: List<Pair<CValue, CValue>>): Map<String, Vector2i?>? = values(pairs, ::nullableVector2is)

    inline fun <T> intKeyValues(pairs: List<Pair<CValue, CValue>>, readValue: (CValue) -> T): Map<Long, T>? {
        val result = LinkedHashMap<Long, T>(pairs.size)
        for ((key, item) in pairs) {
            val id = (key as? CValue.Number)?.value ?: return null
            result[id] = readValue(item)
        }
        return result
    }

    fun intKeyLongMap(pairs: List<Pair<CValue, CValue>>): Map<Long, Long>? {
        return intKeyValues(pairs) { (it as? CValue.Number)?.value ?: return null }
    }

    fun intKeyNullableLongMap(pairs: List<Pair<CValue, CValue>>): Map<Long, Long?>? =
        intKeyNullableScalars(pairs) { (it as? CValue.Number)?.value }

    fun intKeyNullableDoubleMap(pairs: List<Pair<CValue, CValue>>): Map<Long, Double?>? =
        intKeyNullableScalars(pairs) { (it as? CValue.Decimal)?.value }

    fun intKeyNullableBooleanMap(pairs: List<Pair<CValue, CValue>>): Map<Long, Boolean?>? =
        intKeyNullableScalars(pairs) { (it as? CValue.Flag)?.value }

    fun intKeyNullableStringMap(pairs: List<Pair<CValue, CValue>>): Map<Long, String?>? =
        intKeyNullableScalars(pairs) { (it as? CValue.Text)?.value }

    fun intKeyNullableNodePathMap(pairs: List<Pair<CValue, CValue>>): Map<Long, NodePath?>? =
        intKeyNullableScalars(pairs, ::nodePath)

    fun intKeyNullableVector2Map(pairs: List<Pair<CValue, CValue>>): Map<Long, Vector2?>? =
        intKeyNullableScalars(pairs, ::vector2)

    fun intKeyNullableVector2iMap(pairs: List<Pair<CValue, CValue>>): Map<Long, Vector2i?>? =
        intKeyNullableScalars(pairs, ::vector2i)

    private inline fun <T : Any> nullableScalars(items: List<CValue>, read: (CValue) -> T?): List<T?>? {
        return items.map { if (it === CValue.Nil) null else read(it) ?: return null }
    }

    private inline fun <T : Any> intKeyNullableScalars(
        pairs: List<Pair<CValue, CValue>>, read: (CValue) -> T?,
    ): Map<Long, T?>? {
        return intKeyValues(pairs) { if (it === CValue.Nil) null else read(it) ?: return null }
    }

    /** A `Map<String, Double>` rule — the same value rule as [doubles]. */
    fun doubleMap(pairs: List<Pair<CValue, CValue>>): Map<String, Double>? = values(pairs, ::doubles)

    /** A `Map<String, Boolean>` rule — the same value rule as [booleans]. */
    fun booleanMap(pairs: List<Pair<CValue, CValue>>): Map<String, Boolean>? = values(pairs, ::booleans)

    /** A `Map<String, String>` rule — the same value rule as [texts]. */
    fun textMap(pairs: List<Pair<CValue, CValue>>): Map<String, String>? = values(pairs, ::texts)

    /** A `Map<String, ·object·>` rule — the same element rule as [ids], on the values. */
    fun idMap(pairs: List<Pair<CValue, CValue>>): Map<String, Long>? = values(pairs, ::ids)

    /**
     * The ids of a container whose elements are objects *and* members of the class [isMember] names, or null for
     * the first element that is not. Keeping the class test out of the rules above is what lets one walk serve all
     * six object spellings; [godot.binding.NodeAccess] supplies the test, which is the engine's own `is_class`.
     */
    fun memberIds(items: List<CValue>, isMember: (Long) -> Boolean): List<Long>? {
        val found = ids(items) ?: return null
        for (id in found) if (!isMember(id)) return null
        return found
    }

    /**
     * P5-23 — [memberIds] for a container declared with nullable node elements: an empty slot answers 0, every live
     * element must still be a member. A dead element is still a refusal (`obj_gone`), never a null.
     */
    fun nullableMemberIds(items: List<CValue>, isMember: (Long) -> Boolean): List<Long>? {
        val out = ArrayList<Long>(items.size)
        for (item in items) {
            out.add(
                when (item) {
                    is CValue.Nil -> 0L
                    is CValue.Instance -> if (isMember(item.value)) item.value else return null
                    else -> return null
                },
            )
        }
        return out
    }

    /** [nullableMemberIds] for a dictionary's values, keyed by the text key [readDictionary] insisted on. */
    fun nullableMemberValues(pairs: List<Pair<CValue, CValue>>, isMember: (Long) -> Boolean): Map<String, Long>? {
        val out = LinkedHashMap<String, Long>(pairs.size)
        for ((key, value) in pairs) {
            val name = (key as? CValue.Text)?.value ?: return null
            out[name] = nullableMemberIds(listOf(value), isMember)?.get(0) ?: return null
        }
        return out
    }

    /** [memberIds] for a dictionary's values. */
    fun memberValues(pairs: List<Pair<CValue, CValue>>, isMember: (Long) -> Boolean): Map<String, Long>? {
        val found = idMap(pairs) ?: return null
        for (id in found.values) if (!isMember(id)) return null
        return found
    }

    /** One element at a time through [rule]; null for the first element the rule does not accept. */
    private fun <T> scalars(items: List<CValue>, rule: (CValue) -> T?): List<T>? {
        val out = ArrayList<T>(items.size)
        for (item in items) {
            val value = rule(item) ?: return null
            out.add(value)
        }
        return out
    }

    /** The same rule over a dictionary's values, keyed by the text key [readDictionary] already insisted on. */
    private fun <T> values(pairs: List<Pair<CValue, CValue>>, rule: (List<CValue>) -> List<T>?): Map<String, T>? {
        val keyed = ArrayList<Pair<String, T>>(pairs.size)
        for ((key, value) in pairs) {
            val name = (key as? CValue.Text)?.value ?: return null
            val found = rule(listOf(value)) ?: return null
            keyed.add(name to found[0])
        }
        val out = LinkedHashMap<String, T>(keyed.size)
        for ((name, found) in keyed) out[name] = found
        return out
    }
}

// --- reading containers back ---------------------------------------------------------------

/**
 * One container element, read out of the Variant `variant_get_indexed`/`variant_get_keyed` handed back.
 *
 * The four scalars are the set the engine's own method and property dictionaries need; [CValue.Instance] is what
 * a `List<Node>`-shaped parameter declares. Anything else — a nested container, a NIL hole, an OBJECT whose id no
 * longer resolves in `ObjectDB` — answers null rather than being stringified, because a script parameter declares
 * its element type and silently coercing `[Node2D]` into `List<String>` is the kind of lie the object boundary
 * already refuses at [ScriptCallFrame.nodeArg]. STRING_NAME is accepted beside STRING for the same reason
 * `stringArg` accepts it: GDScript writes both, and text is lossless between them.
 *
 * The OBJECT branch is the one that reads no pointer: [liveObjectId] asks the Variant for its id, so a freed
 * object is a refusal (`obj_gone`) rather than a dereference of the dangling `ObjData::obj` the pointer form would
 * have returned. The class test is *not* here — an element that is alive is turned into an id, and the declared
 * parameter's class (`Node` / `Node2D` / `RefCounted`) is what refuses a wrong one, so one walk serves all six
 * spellings.
 */
internal fun containerElement(slot: VariantSlot): CValue? = when (val type = variantTypeOf(slot.pointer)) {
    GDEXTENSION_VARIANT_TYPE_INT -> {
        val fromVariant = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_INT) ?: return null
        memScoped {
            val out = alloc<LongVar>()
            fromVariant.invoke(out.ptr, slot.pointer)
            CValue.Number(out.value)
        }
    }
    GDEXTENSION_VARIANT_TYPE_FLOAT -> {
        val fromVariant = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_FLOAT) ?: return null
        memScoped {
            val out = alloc<DoubleVar>()
            fromVariant.invoke(out.ptr, slot.pointer)
            CValue.Decimal(out.value)
        }
    }
    GDEXTENSION_VARIANT_TYPE_BOOL -> variantReadBoolean(slot.pointer)?.let { CValue.Flag(it) }
    GDEXTENSION_VARIANT_TYPE_STRING -> variantText(slot.pointer)?.let { CValue.Text(it) }
    GDEXTENSION_VARIANT_TYPE_STRING_NAME -> variantText(slot.pointer)?.let {
        if (ContainerNesting.fileDictionaryKeys) CValue.Name(it) else CValue.Text(it)
    }
    // P5-23 — an empty slot (a NIL, or an OBJECT Variant holding no object) reads as [CValue.Nil]. Every existing
    // rule refuses it exactly as it refused the failed walk before; only the nullable-element rules accept it.
    GDEXTENSION_VARIANT_TYPE_NIL -> CValue.Nil
    // P5-26 — an RID or NodePath element (a physics query's `rid`, a typed path array) keeps its own type.
    GDEXTENSION_VARIANT_TYPE_RID -> readRid(slot.pointer)?.let { CValue.Prop(RidPropValue(it)) }
    GDEXTENSION_VARIANT_TYPE_NODE_PATH -> variantText(slot.pointer)?.let { CValue.Prop(NodePathValue(godot.scripting.NodePath(it))) }
    GDEXTENSION_VARIANT_TYPE_OBJECT ->
        if (Gd.variantGetObjectInstanceId?.invoke(slot.pointer)?.toLong() == 0L) CValue.Nil
        else liveObjectId(slot.pointer)?.let { CValue.Instance(it) }
    // Matrix 1.6 — a nested container (a physics query's `Array[Dictionary]`, an array of arrays) in a *generated
    // engine-API answer* is read as one more level of the same values ([ContainerNesting.allowing]). Script
    // parameters and signal arguments keep refusing it at the walk, as their drivers pin. Bounded: a Godot Array may
    // hold itself, and the walk must not follow it forever.
    GDEXTENSION_VARIANT_TYPE_ARRAY -> nested { readVariantArray(slot.pointer) }
    in packedTypes -> nested {
        memScoped { walkIndexed(this, slot.pointer) }?.let { CValue.Items(it, packedType = type) }
    }
    GDEXTENSION_VARIANT_TYPE_DICTIONARY -> nested {
        if (ContainerNesting.fileDictionaryKeys) readFileDictionary(slot.pointer)
        else readDictionary(slot.pointer)?.let { pairs ->
            val entries = pairs.map { (key, value) -> ((key as? CValue.Text)?.value ?: return@let null) to value }
            CValue.Entries(entries)
        }
    }
    // P2-7 — the element of a Packed vector/colour array is a math struct; read it through the P2-1 codec.
    else -> type?.let { MathKind.of(it) }?.let { kind -> readMathPropValue(slot.pointer, kind) }
        ?.let { CValue.Prop(it) }
}

internal const val MAX_CONTAINER_NESTING = 8

@kotlin.native.concurrent.ThreadLocal
private var nestingDepth = 0

/** Matrix 1.6 — the one read that may carry nested containers: a generated engine-API call's answer. */
@kotlin.native.concurrent.ThreadLocal
internal object ContainerNesting {
    var allowed = false
    var fileDictionaryKeys = false
    var arrayTypes = false

    inline fun <R> allowing(fileKeys: Boolean = false, arrayTypes: Boolean = false, read: () -> R): R {
        val before = allowed
        val previousFileKeys = fileDictionaryKeys
        val previousArrayTypes = this.arrayTypes
        allowed = true
        fileDictionaryKeys = fileKeys
        this.arrayTypes = arrayTypes
        try {
            return read()
        } finally {
            allowed = before
            fileDictionaryKeys = previousFileKeys
            this.arrayTypes = previousArrayTypes
        }
    }
}

internal fun readVariantArray(value: GDExtensionConstVariantPtr?): CValue.Items? = memScoped {
    val builtin = if (ContainerNesting.arrayTypes) {
        val typeSlot = callNoArgs(this, value, "get_typed_builtin") ?: return@memScoped null
        val type = try { variantReadInt(typeSlot.pointer) } finally { typeSlot.destroy() }
        type ?: return@memScoped null
    } else 0L
    val (elementClass, elementScriptId) = if (builtin == GDEXTENSION_VARIANT_TYPE_OBJECT.toLong()) {
        val (name, scriptId) = objectClassMetadata(value, builtin) ?: return@memScoped null
        if (name.isEmpty() || scriptId != 0L && !NodeAccess.isClassOf(scriptId, "GDScript")) return@memScoped null
        name to scriptId
    } else "" to 0L
    walkIndexed(this, value)?.let {
        CValue.Items(it, elementBuiltin = builtin, elementClass = elementClass, elementScriptId = elementScriptId)
    }
}

/** One level deeper into a nested container, or null (a refused element) outside an API answer or past [MAX_CONTAINER_NESTING]. */
private inline fun nested(read: () -> CValue?): CValue? {
    if (!ContainerNesting.allowed || nestingDepth >= MAX_CONTAINER_NESTING) return null
    nestingDepth++
    try {
        return read()
    } finally {
        nestingDepth--
    }
}

/**
 * Every element of an ARRAY (or of the Array that `Dictionary.keys()` answers), read with
 * `variant_get_indexed` until the engine flags the index out of range.
 *
 * The walk reuses **one** element slot: `Variant::get_indexed` placement-constructs a fresh Variant into it on
 * every call ([core/extension/gdextension_interface.cpp:440-448](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L440)),
 * including the out-of-range one, where it answers a constructed **NIL**
 * ([core/variant/variant_setget.cpp:1160-1175](file:///Users/brian/projects/MMORPG/godot/core/variant/variant_setget.cpp#L1160)),
 * so each reading has to be destroyed before the next is written, and the slot re-armed for it — [VariantSlot.raw]
 * plus one [VariantSlot.markConstructed] per iteration is the accounting that says so, and reading N elements this
 * way owes N releases, not one. `valid` and `oob` are both consulted
 * because a type without an indexed getter sets `valid=false, oob=false` — an ARRAY argument that turned out
 * to be something else must end the walk instead of running to the allocation limit.
 *
 * Answers null for an unsupported element, and the whole walk is all-or-nothing: a `[1, "two"]` array handed to
 * a `List<Long>` parameter is refused, not truncated.
 */
internal fun walkIndexed(mem: MemScope, self: GDExtensionConstVariantPtr?): List<CValue>? {
    // Only the default decoder can bypass per-element validation. Custom readers
    // below retain their budget, depth and type checks on each element.
    if (self != null && variantTypeOf(self) == GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY) {
        val snapshot = readEditorExportBytes(self, Int.MAX_VALUE)
        if (snapshot != null) return snapshot.map { CValue.Number(it.toLong() and 255L) }
    }
    return walkIndexed(mem, self, ::containerElement)
}

internal fun walkIndexed(
    mem: MemScope,
    self: GDExtensionConstVariantPtr?,
    readElement: (VariantSlot) -> CValue?,
): List<CValue>? {
    val getIndexed = Gd.variantGetIndexed ?: return null
    val element = VariantSlot.raw(mem)
    val valid = mem.alloc<UByteVar>()
    val oob = mem.alloc<UByteVar>()
    val out = ArrayList<CValue>()
    while (true) {
        valid.value = 0.toUByte()
        oob.value = 0.toUByte()
        getIndexed.invoke(self, out.size.toLong(), element.pointer, valid.ptr, oob.ptr)
        element.markConstructed()
        val ended = oob.value != 0.toUByte() || valid.value == 0.toUByte()
        val value = if (ended) null else readElement(element)
        element.destroy()
        if (ended) return out
        if (value == null) {
            KotlinScriptType.count("container_fail")
            return null
        }
        out.add(value)
    }
}

internal const val MAX_VALUE_ROW_SIZE = 256

internal fun longRowValue(row: List<Long>): CValue.Items =
    CValue.Items(row.map { CValue.Number(it) }, elementBuiltin = GDEXTENSION_VARIANT_TYPE_INT.toLong())

internal fun boundedValueRows(rows: Collection<List<*>>): Boolean {
    val bounded = rows.size <= MAX_VALUE_ROW_SIZE && rows.all { it.size <= MAX_VALUE_ROW_SIZE }
    if (!bounded) KotlinScriptType.count("container_fail")
    return bounded
}

private fun booleanRowValue(row: List<Boolean>): CValue.Items =
    CValue.Items(row.map { CValue.Flag(it) }, elementBuiltin = GDEXTENSION_VARIANT_TYPE_BOOL.toLong())

internal fun buildBooleanRows(mem: MemScope, rows: List<List<Boolean>>): VariantSlot? {
    if (!boundedValueRows(rows)) return null
    return CValue.Items(rows.map(::booleanRowValue), elementBuiltin = GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()).build(mem)
}

/** Storage uses the existing Array[PackedStringArray] method ABI, with the bounded property contract. */
internal fun buildPackedStringRows(mem: MemScope, rows: List<List<String>>): VariantSlot? {
    if (!boundedValueRows(rows)) return null
    return CValue.Items(rows.map { CValue.PackedTexts(it) },
        elementBuiltin = GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY.toLong()).build(mem)
}

internal fun buildPackedVector2Rows(mem: MemScope, rows: List<List<Vector2>>): VariantSlot? {
    if (!boundedValueRows(rows)) return null
    val packedType = GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY
    val packedRows = rows.map { row -> CValue.Packed(packedType, row.map { CValue.Prop(Vector2Value(it)) }) }
    return CValue.Items(packedRows, elementBuiltin = packedType.toLong()).build(mem)
}

private const val MAX_PACKED_CONTAINER_BYTES = MAX_VALUE_ROW_SIZE * MAX_VALUE_ROW_SIZE
private const val MAX_PACKED_MAP_KEY_POINTS = 256
private const val MAX_PACKED_MATH_MAP_VALUES = 4096

private fun validPackedMapKey(key: String): Boolean =
    '\u0000' !in key && key.count { !it.isLowSurrogate() } <= MAX_PACKED_MAP_KEY_POINTS

private fun validPackedMapKeys(keys: Set<String>): Boolean = keys.all(::validPackedMapKey)

private fun packedByteValue(value: PackedByteArray): CValue.Packed =
    CValue.Packed(GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY, value.values.map { CValue.Number(it.toLong()) })

private fun boundedPackedByteValues(values: Collection<PackedByteArray>): Boolean {
    val valid = values.size <= MAX_VALUE_ROW_SIZE &&
        values.sumOf { it.values.size.toLong() } <= MAX_PACKED_CONTAINER_BYTES
    if (!valid) KotlinScriptType.count("container_fail")
    return valid
}

internal fun buildPackedByteRows(mem: MemScope, rows: List<PackedByteArray>): VariantSlot? {
    if (!boundedPackedByteValues(rows)) return null
    return CValue.Items(rows.map(::packedByteValue),
        elementBuiltin = GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY.toLong()).build(mem)
}

private const val MAX_PACKET_COUNT = 4096

private fun packedBytePagesValue(pages: List<List<PackedByteArray>>): CValue.Items? {
    if (pages.size > MAX_VALUE_ROW_SIZE || pages.any { it.size > MAX_VALUE_ROW_SIZE } ||
        pages.sumOf { it.size.toLong() } > MAX_PACKET_COUNT ||
        pages.sumOf { page -> page.sumOf { it.values.size.toLong() } } > MAX_PACKED_CONTAINER_BYTES
    ) {
        KotlinScriptType.count("container_fail")
        return null
    }
    return CValue.Items(pages.map { page ->
        CValue.Items(page.map(::packedByteValue), elementBuiltin = GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY.toLong())
    }, elementBuiltin = GDEXTENSION_VARIANT_TYPE_ARRAY.toLong())
}

internal fun buildPackedBytePages(mem: MemScope, pages: List<List<PackedByteArray>>): VariantSlot? =
    packedBytePagesValue(pages)?.build(mem)

internal fun packedBytePagesSArg(pages: List<List<PackedByteArray>>): SArg {
    val value = requireNotNull(packedBytePagesValue(pages)) { "Ogg packet pages exceed the snapshot budget" }
    return SArg.Items(value.items, elementBuiltin = value.elementBuiltin)
}

internal fun buildPackedByteMap(mem: MemScope, values: Map<String, PackedByteArray>): VariantSlot? {
    if (!boundedPackedByteValues(values.values)) return null
    if (!validPackedMapKeys(values.keys)) {
        KotlinScriptType.count("container_fail")
        return null
    }
    return CValue.Entries(values.map { (key, bytes) -> key to packedByteValue(bytes) },
        valueBuiltin = GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY.toLong()).build(mem)
}

private fun <Key, Packed, Element> packedIntegerEntries(
    values: Map<Key, Packed>,
    type: GDExtensionVariantType,
    elementBytes: Int,
    keyText: (Key) -> String,
    elements: (Packed) -> List<Element>,
    asLong: (Element) -> Long,
): List<Pair<String, CValue>>? {
    if (values.size > MAX_VALUE_ROW_SIZE || values.keys.any { !validPackedMapKey(keyText(it)) } ||
        values.values.sumOf { elements(it).size.toLong() } > MAX_PACKED_CONTAINER_BYTES / elementBytes
    ) {
        KotlinScriptType.count("container_fail")
        return null
    }
    return values.map { (key, packed) ->
        keyText(key) to CValue.Packed(type, elements(packed).map { CValue.Number(asLong(it)) })
    }
}

private fun <Packed, Element> buildPackedIntegerMap(
    mem: MemScope, values: Map<String, Packed>, type: GDExtensionVariantType,
    elementBytes: Int, elements: (Packed) -> List<Element>, asLong: (Element) -> Long,
): VariantSlot? {
    val entries = packedIntegerEntries(values, type, elementBytes, { it }, elements, asLong) ?: return null
    return CValue.Entries(entries, valueBuiltin = type.toLong()).build(mem)
}

private fun <Packed, Element> buildNamedPackedIntegerMap(
    mem: MemScope, values: Map<StringName, Packed>, type: GDExtensionVariantType,
    elementBytes: Int, elements: (Packed) -> List<Element>, asLong: (Element) -> Long,
): VariantSlot? {
    val entries = packedIntegerEntries(values, type, elementBytes, StringName::text, elements, asLong) ?: return null
    return buildNamedPackedEntries(mem, type, entries)
}

internal fun buildNamedPackedByteMap(mem: MemScope, values: Map<StringName, PackedByteArray>): VariantSlot? =
    buildNamedPackedIntegerMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY,
        Byte.SIZE_BYTES, PackedByteArray::values, UByte::toLong)

internal fun buildNamedPackedInt32Map(mem: MemScope, values: Map<StringName, PackedInt32Array>): VariantSlot? =
    buildNamedPackedIntegerMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY,
        Int.SIZE_BYTES, PackedInt32Array::values, Int::toLong)

internal fun buildNamedPackedInt64Map(mem: MemScope, values: Map<StringName, PackedInt64Array>): VariantSlot? =
    buildNamedPackedIntegerMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY,
        Long.SIZE_BYTES, PackedInt64Array::values) { it }

internal fun buildPackedInt32Map(mem: MemScope, values: Map<String, PackedInt32Array>): VariantSlot? =
    buildPackedIntegerMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY,
        Int.SIZE_BYTES, PackedInt32Array::values, Int::toLong)

internal fun buildPackedInt64Map(mem: MemScope, values: Map<String, PackedInt64Array>): VariantSlot? =
    buildPackedIntegerMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY,
        Long.SIZE_BYTES, PackedInt64Array::values) { it }

private const val MAX_PACKED_STRING_MAP_VALUES = 4096
private const val MAX_PACKED_STRING_MAP_CELL_POINTS = 1024
private const val MAX_PACKED_STRING_MAP_TOTAL_POINTS = 65_536

private class PackedStringMapBudget {
    private var strings = MAX_PACKED_STRING_MAP_VALUES
    private var points = MAX_PACKED_STRING_MAP_TOTAL_POINTS

    fun accept(text: String): Boolean {
        if (--strings < 0 || '\u0000' in text) return false
        val size = text.count { !it.isLowSurrogate() }
        points -= size
        return size <= MAX_PACKED_STRING_MAP_CELL_POINTS && points >= 0
    }
}

private fun <Key> packedStringEntries(
    values: Map<Key, PackedStringArray>, keyText: (Key) -> String,
): List<Pair<String, CValue>>? {
    val budget = PackedStringMapBudget()
    if (values.size > MAX_VALUE_ROW_SIZE || values.keys.any { !validPackedMapKey(keyText(it)) } ||
        values.values.any { row -> row.values.any { !budget.accept(it) } }
    ) {
        KotlinScriptType.count("container_fail")
        return null
    }
    return values.map { (key, row) -> keyText(key) to CValue.PackedTexts(row.values) }
}

internal fun buildPackedStringMap(mem: MemScope, values: Map<String, PackedStringArray>): VariantSlot? {
    val entries = packedStringEntries(values) { it } ?: return null
    return CValue.Entries(entries, valueBuiltin = GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY.toLong()).build(mem)
}

internal fun buildNamedPackedStringMap(mem: MemScope, values: Map<StringName, PackedStringArray>): VariantSlot? {
    val entries = packedStringEntries(values, StringName::text) ?: return null
    return buildNamedPackedEntries(mem, GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY, entries)
}

private const val PACKED_FLOAT32_CELL_BYTES = 4
private const val PACKED_FLOAT64_CELL_BYTES = 8

private fun <Key, Packed, Element> packedFloatEntries(
    values: Map<Key, Packed>,
    type: GDExtensionVariantType,
    elementBytes: Int,
    keyText: (Key) -> String,
    elements: (Packed) -> List<Element>,
    asDouble: (Element) -> Double,
): List<Pair<String, CValue>>? {
    if (values.size > MAX_VALUE_ROW_SIZE || values.keys.any { !validPackedMapKey(keyText(it)) } ||
        values.values.sumOf { elements(it).size.toLong() } > MAX_PACKED_CONTAINER_BYTES / elementBytes ||
        values.values.any { row -> elements(row).any { !asDouble(it).isFinite() } }
    ) {
        KotlinScriptType.count("container_fail")
        return null
    }
    return values.map { (key, row) ->
        keyText(key) to CValue.Packed(type, elements(row).map { CValue.Decimal(asDouble(it)) })
    }
}

private fun <Packed, Element> buildPackedFloatMap(
    mem: MemScope, values: Map<String, Packed>, type: GDExtensionVariantType,
    elementBytes: Int, elements: (Packed) -> List<Element>, asDouble: (Element) -> Double,
): VariantSlot? {
    val entries = packedFloatEntries(values, type, elementBytes, { it }, elements, asDouble) ?: return null
    return CValue.Entries(entries, valueBuiltin = type.toLong()).build(mem)
}

private fun <Packed, Element> buildNamedPackedFloatMap(
    mem: MemScope, values: Map<StringName, Packed>, type: GDExtensionVariantType,
    elementBytes: Int, elements: (Packed) -> List<Element>, asDouble: (Element) -> Double,
): VariantSlot? {
    val entries = packedFloatEntries(values, type, elementBytes, StringName::text, elements, asDouble) ?: return null
    return buildNamedPackedEntries(mem, type, entries)
}

internal fun buildNamedPackedFloat32Map(mem: MemScope, values: Map<StringName, PackedFloat32Array>): VariantSlot? =
    buildNamedPackedFloatMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY,
        PACKED_FLOAT32_CELL_BYTES, PackedFloat32Array::values, Float::toDouble)

internal fun buildNamedPackedFloat64Map(mem: MemScope, values: Map<StringName, PackedFloat64Array>): VariantSlot? =
    buildNamedPackedFloatMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY,
        PACKED_FLOAT64_CELL_BYTES, PackedFloat64Array::values, Double::toDouble)

internal fun buildPackedFloat32Map(mem: MemScope, values: Map<String, PackedFloat32Array>): VariantSlot? =
    buildPackedFloatMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY,
        PACKED_FLOAT32_CELL_BYTES, PackedFloat32Array::values, Float::toDouble)

internal fun buildPackedFloat64Map(mem: MemScope, values: Map<String, PackedFloat64Array>): VariantSlot? =
    buildPackedFloatMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY,
        PACKED_FLOAT64_CELL_BYTES, PackedFloat64Array::values, Double::toDouble)

private fun Vector2.isFinitePackedPoint(): Boolean =
    x.toFloat().isFinite() && y.toFloat().isFinite()

private fun Vector3.isFinitePackedPoint(): Boolean =
    x.toFloat().isFinite() && y.toFloat().isFinite() && z.toFloat().isFinite()

private fun Vector4.isFinitePackedPoint(): Boolean =
    x.toFloat().isFinite() && y.toFloat().isFinite() && z.toFloat().isFinite() && w.toFloat().isFinite()

private fun Color.isFinitePackedColor(): Boolean =
    r.toFloat().isFinite() && g.toFloat().isFinite() && b.toFloat().isFinite() && a.toFloat().isFinite()

private fun <Key, Packed, Value> packedMathEntries(
    values: Map<Key, Packed>,
    type: GDExtensionVariantType,
    keyText: (Key) -> String,
    elements: (Packed) -> List<Value>,
    valid: (Value) -> Boolean,
    encode: (Value) -> PropValue,
): List<Pair<String, CValue>>? {
    if (values.size > MAX_VALUE_ROW_SIZE || values.keys.any { !validPackedMapKey(keyText(it)) } ||
        values.values.sumOf { elements(it).size.toLong() } > MAX_PACKED_MATH_MAP_VALUES ||
        values.values.any { packed -> elements(packed).any { !valid(it) } }
    ) {
        KotlinScriptType.count("container_fail")
        return null
    }
    return values.map { (key, packed) ->
        keyText(key) to CValue.Packed(type, elements(packed).map { CValue.Prop(encode(it)) })
    }
}

private fun <Packed, Value> buildPackedMathMap(
    mem: MemScope, values: Map<String, Packed>, type: GDExtensionVariantType,
    elements: (Packed) -> List<Value>, valid: (Value) -> Boolean, encode: (Value) -> PropValue,
): VariantSlot? {
    val entries = packedMathEntries(values, type, { it }, elements, valid, encode) ?: return null
    return CValue.Entries(entries, valueBuiltin = type.toLong()).build(mem)
}

private fun <Packed, Value> buildNamedPackedMathMap(
    mem: MemScope, values: Map<StringName, Packed>, type: GDExtensionVariantType,
    elements: (Packed) -> List<Value>, valid: (Value) -> Boolean, encode: (Value) -> PropValue,
): VariantSlot? {
    val entries = packedMathEntries(values, type, StringName::text, elements, valid, encode) ?: return null
    return buildNamedPackedEntries(mem, type, entries)
}

private fun buildNamedPackedEntries(
    mem: MemScope, type: GDExtensionVariantType, entries: List<Pair<String, CValue>>,
): VariantSlot? =
    CValue.FileDictionary(entries.map { (name, value) -> CValue.Name(name) to value },
        GDEXTENSION_VARIANT_TYPE_STRING_NAME.toLong(), type.toLong()).build(mem)

internal fun buildPathResourceMap(
    mem: MemScope, values: Map<NodePath, Long>, className: String, nullable: Boolean,
): VariantSlot? =
    buildResourceMap(mem, values, className, nullable, GDEXTENSION_VARIANT_TYPE_NODE_PATH,
        NodePath::path, { CValue.Prop(NodePathValue(it)) })

internal fun buildNamedResourceMap(
    mem: MemScope, values: Map<StringName, Long>, className: String, nullable: Boolean,
): VariantSlot? =
    buildResourceMap(mem, values, className, nullable, GDEXTENSION_VARIANT_TYPE_STRING_NAME,
        StringName::text, { CValue.Name(it.text) })

internal fun buildTextResourceMap(
    mem: MemScope, values: Map<String, Long>, className: String, nullable: Boolean,
): VariantSlot? =
    buildResourceMap(mem, values, className, nullable, RESOURCE_TEXT_KEY.builtin,
        RESOURCE_TEXT_KEY.text, RESOURCE_TEXT_KEY.encode)

private fun <Key> buildResourceMap(
    mem: MemScope, values: Map<Key, Long>, className: String, nullable: Boolean, keyType: GDExtensionVariantType,
    keyText: (Key) -> String, encodeKey: (Key) -> CValue,
): VariantSlot? {
    if (values.size > MAX_VALUE_ROW_SIZE || values.keys.any { !validPackedMapKey(keyText(it)) } ||
        values.values.any { id -> if (id == 0L) !nullable else !NodeAccess.isClassOf(id, className) }
    ) {
        KotlinScriptType.count("container_fail")
        return null
    }
    val entries = values.map { (key, id) ->
        encodeKey(key) to if (id == 0L) CValue.Nil else CValue.Instance(id)
    }
    return CValue.FileDictionary(entries, keyType.toLong(),
        GDEXTENSION_VARIANT_TYPE_OBJECT.toLong(), classes = DictionaryClasses("", className)).build(mem)
}

private const val MAX_RESOURCE_GROUP_LEAVES = 4096

internal class ResourceGroupKey<K : Any>(
    val builtin: GDExtensionVariantType,
    val text: (K) -> String,
    val encode: (K) -> CValue,
    val decode: (CValue) -> K?,
) {
    fun distinctKeys(keys: Set<K>): Boolean {
        val seen = HashSet<String>()
        for (key in keys) {
            val text = text(key)
            if (!validPackedMapKey(text)) return false
            val canonical = if (builtin == GDEXTENSION_VARIANT_TYPE_NODE_PATH) {
                if ("::" in text) return false
                if ("//" in text || text.endsWith('/') || text.endsWith(':')) {
                    memScoped {
                        val slot = buildNodePath(this, text) ?: return@memScoped null
                        try {
                            readBoundedGroupName(slot.pointer ?: return@memScoped null)
                        } finally {
                            slot.destroy()
                        }
                    } ?: return false
                } else text
            } else text
            if (!seen.add(canonical)) return false
        }
        return true
    }
}

internal val RESOURCE_TEXT_KEY = ResourceGroupKey(
    GDEXTENSION_VARIANT_TYPE_STRING, { it: String -> it }, { CValue.Text(it) }, ::readStringGroupKey,
)

internal val RESOURCE_NAME_KEY = ResourceGroupKey(
    GDEXTENSION_VARIANT_TYPE_STRING_NAME, StringName::text, { CValue.Name(it.text) }, ::readNameGroupKey,
)

internal val RESOURCE_PATH_KEY = ResourceGroupKey(
    GDEXTENSION_VARIANT_TYPE_NODE_PATH, NodePath::path, { CValue.Prop(NodePathValue(it)) }, ::readPathGroupKey,
)

internal val RESOURCE_INT_KEY = ResourceGroupKey(
    GDEXTENSION_VARIANT_TYPE_INT, Int::toString, { CValue.Number(it.toLong()) },
    { key -> readIntGroupKey(key)?.takeIf { it in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong() }?.toInt() },
)

internal val RESOURCE_LONG_KEY = ResourceGroupKey(
    GDEXTENSION_VARIANT_TYPE_INT, Long::toString, { CValue.Number(it) }, ::readIntGroupKey,
)

internal class ResourceGroupShape<K : Any, L : Any>(
    val outer: ResourceGroupKey<K>, val inner: ResourceGroupKey<L>, val className: String, val nullable: Boolean,
) {
    fun read(slot: GDExtensionConstVariantPtr?): Map<K, Map<L, Long>>? {
        if (!matchesPackedMapType(slot, outer.builtin, GDEXTENSION_VARIANT_TYPE_DICTIONARY) || !boundedRowMap(slot))
            return null
        var remaining = MAX_RESOURCE_GROUP_LEAVES
        return readDictionaryValues(slot, outer.builtin, outer.decode, ::readBoundedGroupName) { group ->
            val entries = readResourceMap(group, className, nullable, inner.builtin, inner.decode)
                ?: return@readDictionaryValues null
            remaining -= entries.size
            entries.takeIf { remaining >= 0 }
        }
    }

    fun <V> bounded(groups: Map<K, Map<L, V>>): Boolean =
        groups.size <= MAX_VALUE_ROW_SIZE &&
            groups.values.sumOf { it.size.toLong() } <= MAX_RESOURCE_GROUP_LEAVES &&
            outer.distinctKeys(groups.keys) &&
            groups.values.all { it.size <= MAX_VALUE_ROW_SIZE && inner.distinctKeys(it.keys) }

    fun build(mem: MemScope, groups: Map<K, Map<L, Long>>): VariantSlot? {
        if (!bounded(groups) || groups.values.any { row ->
                row.values.any { id -> if (id == 0L) !nullable else !NodeAccess.isClassOf(id, className) }
            }) {
            KotlinScriptType.count("container_fail")
            return null
        }
        val rows = groups.map { (key, row) ->
            outer.encode(key) to CValue.FileDictionary(row.map { (innerKey, id) ->
                inner.encode(innerKey) to if (id == 0L) CValue.Nil else CValue.Instance(id)
            }, inner.builtin.toLong(), GDEXTENSION_VARIANT_TYPE_OBJECT.toLong(), classes = DictionaryClasses("", className))
        }
        return CValue.FileDictionary(rows, outer.builtin.toLong(), GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong()).build(mem)
    }
}

internal class ResourceRowShape<K : Any>(
    val outer: ResourceGroupKey<K>, val className: String, val nullable: Boolean,
) {
    fun read(slot: GDExtensionConstVariantPtr?): Map<K, List<Long>>? {
        if (!matchesPackedMapType(slot, outer.builtin, GDEXTENSION_VARIANT_TYPE_ARRAY) || !boundedRowMap(slot))
            return null
        var remaining = MAX_RESOURCE_GROUP_LEAVES
        return readDictionaryValues(slot, outer.builtin, outer.decode, ::readBoundedGroupName) { row ->
            if (!resourceArrayTypeMatches(row, className)) return@readDictionaryValues null
            var rowRemaining = MAX_VALUE_ROW_SIZE
            walkIndexedWith(row) { item ->
                if (rowRemaining-- <= 0 || remaining-- <= 0) null else readResourceReference(item, className, nullable)
            }
        }
    }

    fun <V> bounded(rows: Map<K, List<V>>): Boolean =
        rows.size <= MAX_VALUE_ROW_SIZE && rows.values.sumOf { it.size.toLong() } <= MAX_RESOURCE_GROUP_LEAVES &&
            outer.distinctKeys(rows.keys) && rows.values.all { it.size <= MAX_VALUE_ROW_SIZE }

    fun build(mem: MemScope, rows: Map<K, List<Long>>): VariantSlot? {
        if (!bounded(rows) || rows.values.any { row ->
                row.any { id -> if (id == 0L) !nullable else !NodeAccess.isClassOf(id, className) }
            }) {
            KotlinScriptType.count("container_fail")
            return null
        }
        val entries = rows.map { (key, row) ->
            outer.encode(key) to CValue.Items(row.map { id -> if (id == 0L) CValue.Nil else CValue.Instance(id) },
                GDEXTENSION_VARIANT_TYPE_OBJECT.toLong(), className)
        }
        return CValue.FileDictionary(entries, outer.builtin.toLong(), GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()).build(mem)
    }
}

private fun resourceArrayTypeMatches(row: GDExtensionConstVariantPtr, className: String): Boolean {
    if (variantTypeOf(row) != GDEXTENSION_VARIANT_TYPE_ARRAY) return false
    val builtin = typedArrayElementBuiltin(row) ?: return false
    if (builtin == GDEXTENSION_VARIANT_TYPE_NIL.toLong()) return true
    if (builtin != GDEXTENSION_VARIANT_TYPE_OBJECT.toLong()) return false
    val (declared, script) = objectClassMetadata(row, builtin) ?: return false
    return script == 0L && (declared == className || classIsParent(declared, className))
}

private fun <Packed, Value> buildPathPackedMathMap(
    mem: MemScope, values: Map<NodePath, Packed>, type: GDExtensionVariantType,
    elements: (Packed) -> List<Value>, valid: (Value) -> Boolean, encode: (Value) -> PropValue,
): VariantSlot? {
    val entries = packedMathEntries(values, type, NodePath::path, elements, valid, encode) ?: return null
    return CValue.FileDictionary(entries.map { (path, value) -> CValue.Prop(NodePathValue(NodePath(path))) to value },
        GDEXTENSION_VARIANT_TYPE_NODE_PATH.toLong(), type.toLong()).build(mem)
}

internal fun buildPathPackedVector3Map(mem: MemScope, values: Map<NodePath, PackedVector3Array>): VariantSlot? =
    buildPathPackedMathMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY,
        PackedVector3Array::values, Vector3::isFinitePackedPoint, ::Vector3Value)

internal fun buildPathPackedVector2Map(mem: MemScope, values: Map<NodePath, PackedVector2Array>): VariantSlot? =
    buildPathPackedMathMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY,
        PackedVector2Array::values, Vector2::isFinitePackedPoint, ::Vector2Value)

internal fun buildPathPackedColorMap(mem: MemScope, values: Map<NodePath, PackedColorArray>): VariantSlot? =
    buildPathPackedMathMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY,
        PackedColorArray::values, Color::isFinitePackedColor, ::ColorValue)

internal fun buildNamedPackedVector2Map(mem: MemScope, values: Map<StringName, PackedVector2Array>): VariantSlot? =
    buildNamedPackedMathMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY,
        PackedVector2Array::values, Vector2::isFinitePackedPoint, ::Vector2Value)


internal fun buildNamedPackedVector3Map(mem: MemScope, values: Map<StringName, PackedVector3Array>): VariantSlot? =
    buildNamedPackedMathMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY,
        PackedVector3Array::values, Vector3::isFinitePackedPoint, ::Vector3Value)


internal fun buildNamedPackedVector4Map(mem: MemScope, values: Map<StringName, PackedVector4Array>): VariantSlot? =
    buildNamedPackedMathMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY,
        PackedVector4Array::values, Vector4::isFinitePackedPoint, ::Vector4Value)


internal fun buildNamedPackedColorMap(mem: MemScope, values: Map<StringName, PackedColorArray>): VariantSlot? =
    buildNamedPackedMathMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY,
        PackedColorArray::values, Color::isFinitePackedColor, ::ColorValue)

internal fun buildPackedVector2Map(mem: MemScope, values: Map<String, PackedVector2Array>): VariantSlot? =
    buildPackedMathMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY,
        PackedVector2Array::values, Vector2::isFinitePackedPoint, ::Vector2Value)

internal fun buildPackedVector3Map(mem: MemScope, values: Map<String, PackedVector3Array>): VariantSlot? =
    buildPackedMathMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY,
        PackedVector3Array::values, Vector3::isFinitePackedPoint, ::Vector3Value)

private fun <Packed, Value> buildPackedGroups(
    mem: MemScope,
    values: Map<String, List<Packed>>,
    type: GDExtensionVariantType,
    elements: (Packed) -> List<Value>,
    valid: (Value) -> Boolean,
    encode: (Value) -> CValue,
    valueLimit: Int = MAX_PACKED_MATH_MAP_VALUES,
): VariantSlot? {
    if (!validPackedGroups(values, { it }, elements, valid, valueLimit)) {
        KotlinScriptType.count("container_fail")
        return null
    }
    return CValue.Entries(values.map { (name, segments) ->
        name to packGroup(type, segments, elements, encode)
    }, valueBuiltin = GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()).build(mem)
}

private fun <Packed, Value> packGroup(
    type: GDExtensionVariantType, segments: List<Packed>, elements: (Packed) -> List<Value>, encode: (Value) -> CValue,
): CValue.Items = CValue.Items(segments.map { CValue.Packed(type, elements(it).map(encode)) }, elementBuiltin = type.toLong())

private fun <Key, Packed, Value> validPackedGroups(
    values: Map<Key, List<Packed>>, keyText: (Key) -> String, elements: (Packed) -> List<Value>,
    valid: (Value) -> Boolean, valueLimit: Int,
): Boolean {
    if (values.size > MAX_VALUE_ROW_SIZE || values.keys.any { !validPackedMapKey(keyText(it)) } ||
        values.values.sumOf { it.size.toLong() } > MAX_VALUE_ROW_SIZE
    ) return false
    val rows = values.values.asSequence().flatten()
    return rows.sumOf { elements(it).size.toLong() } <= valueLimit && rows.all { row -> elements(row).all(valid) }
}

private fun <Packed, Value> buildNamedPackedGroups(
    mem: MemScope, values: Map<StringName, List<Packed>>, type: GDExtensionVariantType,
    elements: (Packed) -> List<Value>, valid: (Value) -> Boolean, encode: (Value) -> CValue,
    valueLimit: Int = MAX_PACKED_MATH_MAP_VALUES,
): VariantSlot? {
    if (!validPackedGroups(values, StringName::text, elements, valid, valueLimit)) {
        KotlinScriptType.count("container_fail")
        return null
    }
    val entries = values.map { (name, segments) ->
        CValue.Name(name.text) to packGroup(type, segments, elements, encode)
    }
    return CValue.FileDictionary(entries, GDEXTENSION_VARIANT_TYPE_STRING_NAME.toLong(),
        GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()).build(mem)
}

internal fun buildNamedPackedVector3Groups(mem: MemScope, values: Map<StringName, List<PackedVector3Array>>): VariantSlot? =
    buildNamedPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY,
        PackedVector3Array::values, Vector3::isFinitePackedPoint, { CValue.Prop(Vector3Value(it)) })

internal fun buildNamedPackedByteGroups(mem: MemScope, values: Map<StringName, List<PackedByteArray>>): VariantSlot? =
    buildNamedPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY,
        PackedByteArray::values, { true }, { CValue.Number(it.toLong()) }, MAX_PACKED_CONTAINER_BYTES)

internal fun buildPathPackedInt32Groups(mem: MemScope, values: Map<NodePath, List<PackedInt32Array>>): VariantSlot? {
    if (!validPackedGroups(values, NodePath::path, PackedInt32Array::values, { true }, MAX_PACKED_MATH_MAP_VALUES)) {
        KotlinScriptType.count("container_fail")
        return null
    }
    val entries = values.map { (path, rows) ->
        CValue.Prop(NodePathValue(path)) to packGroup(GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY,
            rows, PackedInt32Array::values) { CValue.Number(it.toLong()) }
    }
    return CValue.FileDictionary(entries, GDEXTENSION_VARIANT_TYPE_NODE_PATH.toLong(),
        GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()).build(mem)
}

internal fun buildNamedPackedInt32Groups(mem: MemScope, values: Map<StringName, List<PackedInt32Array>>): VariantSlot? =
    buildNamedPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY,
        PackedInt32Array::values, { true }, { CValue.Number(it.toLong()) }, MAX_PACKED_MATH_MAP_VALUES)

internal fun buildNamedPackedInt64Groups(mem: MemScope, values: Map<StringName, List<PackedInt64Array>>): VariantSlot? =
    buildNamedPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY,
        PackedInt64Array::values, { true }, { CValue.Number(it.toLong()) }, MAX_PACKED_MATH_MAP_VALUES)

internal fun buildNamedPackedFloat32Groups(mem: MemScope, values: Map<StringName, List<PackedFloat32Array>>): VariantSlot? =
    buildNamedPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY,
        PackedFloat32Array::values, Float::isFinite, { CValue.Decimal(it.toDouble()) })

internal fun buildNamedPackedFloat64Groups(mem: MemScope, values: Map<StringName, List<PackedFloat64Array>>): VariantSlot? =
    buildNamedPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY,
        PackedFloat64Array::values, Double::isFinite, { CValue.Decimal(it) })

internal fun buildNamedPackedVector2Groups(mem: MemScope, values: Map<StringName, List<PackedVector2Array>>): VariantSlot? =
    buildNamedPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY,
        PackedVector2Array::values, Vector2::isFinitePackedPoint, { CValue.Prop(Vector2Value(it)) })

internal fun buildNamedPackedVector4Groups(mem: MemScope, values: Map<StringName, List<PackedVector4Array>>): VariantSlot? =
    buildNamedPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY,
        PackedVector4Array::values, Vector4::isFinitePackedPoint, { CValue.Prop(Vector4Value(it)) })

internal fun buildNamedPackedColorGroups(mem: MemScope, values: Map<StringName, List<PackedColorArray>>): VariantSlot? =
    buildNamedPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY,
        PackedColorArray::values, Color::isFinitePackedColor, { CValue.Prop(ColorValue(it)) })

internal fun buildNamedPackedStringGroups(mem: MemScope, values: Map<StringName, List<PackedStringArray>>): VariantSlot? {
    val budget = PackedStringMapBudget()
    return buildNamedPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY,
        PackedStringArray::values, budget::accept, { CValue.Text(it) })
}

internal fun buildPackedVector3Groups(mem: MemScope, values: Map<String, List<PackedVector3Array>>): VariantSlot? =
    buildPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY,
        PackedVector3Array::values, Vector3::isFinitePackedPoint, { CValue.Prop(Vector3Value(it)) })

internal fun buildPackedVector2Groups(mem: MemScope, values: Map<String, List<PackedVector2Array>>): VariantSlot? =
    buildPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY,
        PackedVector2Array::values, Vector2::isFinitePackedPoint, { CValue.Prop(Vector2Value(it)) })

internal fun buildPackedVector4Groups(mem: MemScope, values: Map<String, List<PackedVector4Array>>): VariantSlot? =
    buildPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY,
        PackedVector4Array::values, Vector4::isFinitePackedPoint, { CValue.Prop(Vector4Value(it)) })

internal fun buildPackedColorGroups(mem: MemScope, values: Map<String, List<PackedColorArray>>): VariantSlot? =
    buildPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY,
        PackedColorArray::values, Color::isFinitePackedColor, { CValue.Prop(ColorValue(it)) })

internal fun buildPackedFloat32Groups(mem: MemScope, values: Map<String, List<PackedFloat32Array>>): VariantSlot? =
    buildPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY,
        PackedFloat32Array::values, Float::isFinite, { CValue.Decimal(it.toDouble()) })

internal fun buildPackedFloat64Groups(mem: MemScope, values: Map<String, List<PackedFloat64Array>>): VariantSlot? =
    buildPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY,
        PackedFloat64Array::values, Double::isFinite, { CValue.Decimal(it) })

internal fun buildPackedInt32Groups(mem: MemScope, values: Map<String, List<PackedInt32Array>>): VariantSlot? =
    buildPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY,
        PackedInt32Array::values, { true }, { CValue.Number(it.toLong()) })

internal fun buildPackedInt64Groups(mem: MemScope, values: Map<String, List<PackedInt64Array>>): VariantSlot? =
    buildPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY,
        PackedInt64Array::values, { true }, { CValue.Number(it) })

internal fun buildPackedStringGroups(mem: MemScope, values: Map<String, List<PackedStringArray>>): VariantSlot? {
    val budget = PackedStringMapBudget()
    return buildPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY,
        PackedStringArray::values, budget::accept, { CValue.Text(it) })
}

internal fun buildPackedByteGroups(mem: MemScope, values: Map<String, List<PackedByteArray>>): VariantSlot? =
    buildPackedGroups(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY,
        PackedByteArray::values, { true }, { CValue.Number(it.toLong()) }, valueLimit = MAX_PACKED_CONTAINER_BYTES)

internal fun buildPackedVector4Map(mem: MemScope, values: Map<String, PackedVector4Array>): VariantSlot? =
    buildPackedMathMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY,
        PackedVector4Array::values, Vector4::isFinitePackedPoint, ::Vector4Value)

internal fun buildPackedColorMap(mem: MemScope, values: Map<String, PackedColorArray>): VariantSlot? =
    buildPackedMathMap(mem, values, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY,
        PackedColorArray::values, Color::isFinitePackedColor, ::ColorValue)

internal fun buildLongRows(mem: MemScope, rows: List<List<Long>>): VariantSlot? {
    if (!boundedValueRows(rows)) return null
    return CValue.Items(rows.map(::longRowValue), elementBuiltin = GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()).build(mem)
}

// Godot's typed INT array cannot carry NIL.
private fun nullableLongRowValue(row: List<Long?>): CValue.Items =
    CValue.Items(row.map { cell -> cell?.let { CValue.Number(it) } ?: CValue.Nil })

internal fun buildNullableLongRows(mem: MemScope, rows: List<List<Long?>>): VariantSlot? {
    if (!boundedValueRows(rows)) return null
    return CValue.Items(rows.map(::nullableLongRowValue), elementBuiltin = GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()).build(mem)
}

internal fun buildNullableStringRows(mem: MemScope, rows: List<List<String?>>): VariantSlot? {
    if (!boundedValueRows(rows)) return null
    return CValue.Items(rows.map(::nullableStringRowValue), elementBuiltin = GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()).build(mem)
}

private fun nullableBooleanRowValue(row: List<Boolean?>): CValue.Items =
    CValue.Items(row.map { cell -> cell?.let { CValue.Flag(it) } ?: CValue.Nil })

internal fun buildNullableBooleanRows(mem: MemScope, rows: List<List<Boolean?>>): VariantSlot? {
    if (!boundedValueRows(rows)) return null
    return CValue.Items(rows.map(::nullableBooleanRowValue), elementBuiltin = GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()).build(mem)
}

// Anchor the map ABI to Array rows for both cell nullabilities. Nullable rows remain untyped so they can carry NIL.
private fun stringRowValue(row: List<String>): CValue.Items =
    CValue.Items(row.map { CValue.Text(it) }, elementBuiltin = GDEXTENSION_VARIANT_TYPE_STRING.toLong())

private fun nullableStringRowValue(row: List<String?>): CValue.Items =
    CValue.Items(row.map { cell -> cell?.let { CValue.Text(it) } ?: CValue.Nil })

private fun validStringRowMap(rows: Map<*, List<String?>>): Boolean {
    if (!boundedValueRows(rows.values)) return false
    if (rows.keys.none { it is String && '\u0000' in it } &&
        rows.values.none { row -> row.any { it?.contains('\u0000') == true } }) return true
    KotlinScriptType.count("container_fail")
    return false
}

private fun intRowValue(row: List<Int>): CValue.Items =
    CValue.Items(row.map { CValue.Number(it.toLong()) }, elementBuiltin = GDEXTENSION_VARIANT_TYPE_INT.toLong())

private fun nullableIntRowValue(row: List<Int?>): CValue.Items =
    CValue.Items(row.map { cell -> cell?.let { CValue.Number(it.toLong()) } ?: CValue.Nil })

private fun validIntRowMapKeys(keys: Set<String>): Boolean {
    if (keys.size <= MAX_VALUE_ROW_SIZE && keys.none { '\u0000' in it }) return true
    KotlinScriptType.count("container_fail")
    return false
}

private fun uintRowValue(row: List<UInt>): CValue.Items =
    CValue.Items(row.map { CValue.Number(it.toLong()) }, elementBuiltin = GDEXTENSION_VARIANT_TYPE_INT.toLong())

private fun nullableUIntRowValue(row: List<UInt?>): CValue.Items =
    CValue.Items(row.map { cell -> cell?.let { CValue.Number(it.toLong()) } ?: CValue.Nil })

private fun <T> integerRowValue(
    row: List<T>, nullable: Boolean, number: (T) -> Long?,
): CValue.Items =
    CValue.Items(row.map { cell -> number(cell)?.let { CValue.Number(it) } ?: CValue.Nil },
        elementBuiltin = if (nullable) 0L else GDEXTENSION_VARIANT_TYPE_INT.toLong())

internal fun buildShortRowMap(mem: MemScope, rows: Map<String, List<Short>>): VariantSlot? {
    if (!validIntRowMapKeys(rows.keys)) return null
    return buildStringKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = false) { it.toLong() }
    }
}

internal fun buildNullableShortRowMap(mem: MemScope, rows: Map<String, List<Short?>>): VariantSlot? {
    if (!validIntRowMapKeys(rows.keys)) return null
    return buildStringKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = true) { it?.toLong() }
    }
}

internal fun buildIntKeyShortRowMap(mem: MemScope, rows: Map<Long, List<Short>>): VariantSlot? {
    return buildIntKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = false) { it.toLong() }
    }
}

internal fun buildIntKeyNullableShortRowMap(mem: MemScope, rows: Map<Long, List<Short?>>): VariantSlot? {
    return buildIntKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = true) { it?.toLong() }
    }
}

internal fun buildUShortRowMap(mem: MemScope, rows: Map<String, List<UShort>>): VariantSlot? {
    if (!validIntRowMapKeys(rows.keys)) return null
    return buildStringKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = false) { it.toLong() }
    }
}

internal fun buildNullableUShortRowMap(mem: MemScope, rows: Map<String, List<UShort?>>): VariantSlot? {
    if (!validIntRowMapKeys(rows.keys)) return null
    return buildStringKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = true) { it?.toLong() }
    }
}

internal fun buildIntKeyUShortRowMap(mem: MemScope, rows: Map<Long, List<UShort>>): VariantSlot? {
    return buildIntKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = false) { it.toLong() }
    }
}

internal fun buildIntKeyNullableUShortRowMap(mem: MemScope, rows: Map<Long, List<UShort?>>): VariantSlot? {
    return buildIntKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = true) { it?.toLong() }
    }
}

internal fun buildByteRowMap(mem: MemScope, rows: Map<String, List<Byte>>): VariantSlot? {
    if (!validIntRowMapKeys(rows.keys)) return null
    return buildStringKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = false) { it.toLong() }
    }
}

internal fun buildNullableByteRowMap(mem: MemScope, rows: Map<String, List<Byte?>>): VariantSlot? {
    if (!validIntRowMapKeys(rows.keys)) return null
    return buildStringKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = true) { it?.toLong() }
    }
}

internal fun buildIntKeyByteRowMap(mem: MemScope, rows: Map<Long, List<Byte>>): VariantSlot? {
    return buildIntKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = false) { it.toLong() }
    }
}

internal fun buildIntKeyNullableByteRowMap(mem: MemScope, rows: Map<Long, List<Byte?>>): VariantSlot? {
    return buildIntKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = true) { it?.toLong() }
    }
}

internal fun buildUByteRowMap(mem: MemScope, rows: Map<String, List<UByte>>): VariantSlot? {
    if (!validIntRowMapKeys(rows.keys)) return null
    return buildStringKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = false) { it.toLong() }
    }
}

internal fun buildNullableUByteRowMap(mem: MemScope, rows: Map<String, List<UByte?>>): VariantSlot? {
    if (!validIntRowMapKeys(rows.keys)) return null
    return buildStringKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = true) { it?.toLong() }
    }
}

internal fun buildIntKeyUByteRowMap(mem: MemScope, rows: Map<Long, List<UByte>>): VariantSlot? {
    return buildIntKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = false) { it.toLong() }
    }
}

internal fun buildIntKeyNullableUByteRowMap(mem: MemScope, rows: Map<Long, List<UByte?>>): VariantSlot? {
    return buildIntKeyRowMap(mem, rows) { row ->
        integerRowValue(row, nullable = true) { it?.toLong() }
    }
}

internal fun buildUIntRowMap(mem: MemScope, rows: Map<String, List<UInt>>): VariantSlot? =
    if (validIntRowMapKeys(rows.keys)) buildStringKeyRowMap(mem, rows, ::uintRowValue) else null

internal fun buildNullableUIntRowMap(mem: MemScope, rows: Map<String, List<UInt?>>): VariantSlot? =
    if (validIntRowMapKeys(rows.keys)) buildStringKeyRowMap(mem, rows, ::nullableUIntRowValue) else null

internal fun buildIntKeyUIntRowMap(mem: MemScope, rows: Map<Long, List<UInt>>): VariantSlot? =
    buildIntKeyRowMap(mem, rows, ::uintRowValue)

internal fun buildIntKeyNullableUIntRowMap(mem: MemScope, rows: Map<Long, List<UInt?>>): VariantSlot? =
    buildIntKeyRowMap(mem, rows, ::nullableUIntRowValue)

internal fun buildIntRows(mem: MemScope, rows: List<List<Int>>): VariantSlot? =
    buildInt32Rows(mem, rows, ::intRowValue)

internal fun buildNullableIntRows(mem: MemScope, rows: List<List<Int?>>): VariantSlot? =
    buildInt32Rows(mem, rows, ::nullableIntRowValue)

private fun <T> buildInt32Rows(mem: MemScope, rows: List<List<T>>, rowValue: (List<T>) -> CValue.Items): VariantSlot? {
    if (!boundedValueRows(rows)) return null
    return CValue.Items(rows.map(rowValue), elementBuiltin = GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()).build(mem)
}

internal fun buildIntRowMap(mem: MemScope, rows: Map<String, List<Int>>): VariantSlot? =
    if (validIntRowMapKeys(rows.keys)) buildStringKeyRowMap(mem, rows, ::intRowValue) else null

internal fun buildNullableIntRowMap(mem: MemScope, rows: Map<String, List<Int?>>): VariantSlot? =
    if (validIntRowMapKeys(rows.keys)) buildStringKeyRowMap(mem, rows, ::nullableIntRowValue) else null

internal fun buildIntKeyIntRowMap(mem: MemScope, rows: Map<Long, List<Int>>): VariantSlot? =
    buildIntKeyRowMap(mem, rows, ::intRowValue)

internal fun buildIntKeyNullableIntRowMap(mem: MemScope, rows: Map<Long, List<Int?>>): VariantSlot? =
    buildIntKeyRowMap(mem, rows, ::nullableIntRowValue)

private fun doubleRowValue(row: List<Double?>, nullable: Boolean): CValue.Items =
    CValue.Items(row.map { cell -> cell?.let { CValue.Decimal(it) } ?: CValue.Nil },
        elementBuiltin = if (nullable) 0L else GDEXTENSION_VARIANT_TYPE_FLOAT.toLong())

private fun finiteDoubleRows(rows: Collection<List<Double?>>): Boolean {
    if (!boundedValueRows(rows)) return false
    if (rows.none { row -> row.any { it != null && !it.isFinite() } }) return true
    KotlinScriptType.count("container_fail")
    return false
}

internal fun buildDoubleRows(mem: MemScope, rows: List<List<Double>>): VariantSlot? =
    buildDoubleRows(mem, rows, nullable = false)

internal fun buildNullableDoubleRows(mem: MemScope, rows: List<List<Double?>>): VariantSlot? =
    buildDoubleRows(mem, rows, nullable = true)

private fun buildDoubleRows(mem: MemScope, rows: List<List<Double?>>, nullable: Boolean): VariantSlot? {
    if (!finiteDoubleRows(rows)) return null
    return CValue.Items(rows.map { doubleRowValue(it, nullable) },
        elementBuiltin = GDEXTENSION_VARIANT_TYPE_ARRAY.toLong()).build(mem)
}

/** Narrow the detached Double row snapshots before assigning a property or invoking user code. */
internal fun narrowFloatRows(rows: List<List<Double>>): List<List<Float>>? =
    rows.map { narrowFloatRow(it) ?: return null }

internal fun narrowNullableFloatRows(rows: List<List<Double?>>): List<List<Float?>>? =
    rows.map { narrowNullableFloatRow(it) ?: return null }

internal fun <K> narrowFloatRowMap(rows: Map<K, List<Double>>): Map<K, List<Float>>? =
    rows.mapValues { (_, row) -> narrowFloatRow(row) ?: return null }

internal fun <K> narrowNullableFloatRowMap(rows: Map<K, List<Double?>>): Map<K, List<Float?>>? =
    rows.mapValues { (_, row) -> narrowNullableFloatRow(row) ?: return null }

private fun narrowFloatRow(row: List<Double>): List<Float>? =
    row.map { narrowFloatCell(it) ?: return null }

private fun narrowNullableFloatRow(row: List<Double?>): List<Float?>? =
    row.map { cell -> if (cell == null) null else narrowFloatCell(cell) ?: return null }

private fun narrowFloatCell(value: Double): Float? {
    val narrowed = value.toFloat()
    // Keep Float rounding and signed zero, refusing values that overflow or vanish.
    if (value.isFinite() && narrowed.isFinite() && (value == 0.0 || narrowed != 0.0f)) return narrowed
    KotlinScriptType.count("container_fail")
    return null
}

private fun validDoubleRowMap(rows: Map<*, List<Double?>>): Boolean {
    if (!finiteDoubleRows(rows.values)) return false
    if (rows.keys.none { it is String && '\u0000' in it }) return true
    KotlinScriptType.count("container_fail")
    return false
}

internal fun buildDoubleRowMap(mem: MemScope, rows: Map<String, List<Double>>): VariantSlot? =
    if (validDoubleRowMap(rows)) buildStringKeyRowMap(mem, rows) { doubleRowValue(it, nullable = false) } else null

internal fun buildNullableDoubleRowMap(mem: MemScope, rows: Map<String, List<Double?>>): VariantSlot? =
    if (validDoubleRowMap(rows)) buildStringKeyRowMap(mem, rows) { doubleRowValue(it, nullable = true) } else null

internal fun buildIntKeyDoubleRowMap(mem: MemScope, rows: Map<Long, List<Double>>): VariantSlot? =
    if (validDoubleRowMap(rows)) buildIntKeyRowMap(mem, rows) { doubleRowValue(it, nullable = false) } else null

internal fun buildIntKeyNullableDoubleRowMap(mem: MemScope, rows: Map<Long, List<Double?>>): VariantSlot? =
    if (validDoubleRowMap(rows)) buildIntKeyRowMap(mem, rows) { doubleRowValue(it, nullable = true) } else null

internal fun buildStringRowMap(mem: MemScope, rows: Map<String, List<String>>): VariantSlot? =
    if (validStringRowMap(rows)) buildStringKeyRowMap(mem, rows, ::stringRowValue) else null

internal fun buildNullableStringRowMap(mem: MemScope, rows: Map<String, List<String?>>): VariantSlot? =
    if (validStringRowMap(rows)) buildStringKeyRowMap(mem, rows, ::nullableStringRowValue) else null

internal fun buildIntKeyStringRowMap(mem: MemScope, rows: Map<Long, List<String>>): VariantSlot? =
    if (validStringRowMap(rows)) buildIntKeyRowMap(mem, rows, ::stringRowValue) else null

internal fun buildIntKeyNullableStringRowMap(mem: MemScope, rows: Map<Long, List<String?>>): VariantSlot? =
    if (validStringRowMap(rows)) buildIntKeyRowMap(mem, rows, ::nullableStringRowValue) else null

internal fun buildBooleanRowMap(mem: MemScope, rows: Map<String, List<Boolean>>): VariantSlot? =
    buildStringKeyRowMap(mem, rows, ::booleanRowValue)

internal fun buildNullableBooleanRowMap(mem: MemScope, rows: Map<String, List<Boolean?>>): VariantSlot? =
    buildStringKeyRowMap(mem, rows, ::nullableBooleanRowValue)

internal fun buildIntKeyBooleanRowMap(mem: MemScope, rows: Map<Long, List<Boolean>>): VariantSlot? =
    buildIntKeyRowMap(mem, rows, ::booleanRowValue)

internal fun buildIntKeyNullableBooleanRowMap(mem: MemScope, rows: Map<Long, List<Boolean?>>): VariantSlot? =
    buildIntKeyRowMap(mem, rows, ::nullableBooleanRowValue)

internal fun buildLongRowMap(mem: MemScope, rows: Map<String, List<Long>>): VariantSlot? =
    buildStringKeyRowMap(mem, rows, ::longRowValue)

internal fun buildNullableLongRowMap(mem: MemScope, rows: Map<String, List<Long?>>): VariantSlot? =
    buildStringKeyRowMap(mem, rows, ::nullableLongRowValue)

private fun <T> buildStringKeyRowMap(
    mem: MemScope,
    rows: Map<String, List<T>>,
    encodeRow: (List<T>) -> CValue.Items,
): VariantSlot? {
    if (!boundedValueRows(rows.values)) return null
    return CValue.Entries(
        rows.entries.map { (key, row) -> key to encodeRow(row) },
        valueBuiltin = GDEXTENSION_VARIANT_TYPE_ARRAY.toLong(),
    ).build(mem)
}

internal fun buildIntKeyLongRowMap(mem: MemScope, rows: Map<Long, List<Long>>): VariantSlot? =
    buildIntKeyRowMap(mem, rows, ::longRowValue)

internal fun buildIntKeyNullableLongRowMap(mem: MemScope, rows: Map<Long, List<Long?>>): VariantSlot? =
    buildIntKeyRowMap(mem, rows, ::nullableLongRowValue)

private fun <T> buildIntKeyRowMap(
    mem: MemScope,
    rows: Map<Long, List<T>>,
    encodeRow: (List<T>) -> CValue.Items,
): VariantSlot? {
    if (!boundedValueRows(rows.values)) return null
    return buildDictionaryEntries(
        mem,
        rows.entries.map { (key, row) -> CValue.Number(key) to encodeRow(row) },
        keyBuiltin = GDEXTENSION_VARIANT_TYPE_INT.toLong(),
        valueBuiltin = GDEXTENSION_VARIANT_TYPE_ARRAY.toLong(),
    )
}

/** Check detached raw keys before invocation or property assignment so overflow cannot alias another key. */
private inline fun <K, V> narrowRowKeys(values: Map<Long, V>, range: LongRange, convert: (Long) -> K): Map<K, V>? =
    values.entries.associate { (key, row) ->
        if (key !in range) return null
        convert(key) to row
    }

internal fun <V> narrowInt32RowKeys(values: Map<Long, V>): Map<Int, V>? =
    narrowRowKeys(values, Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong(), Long::toInt)

internal fun <V> narrowUInt32RowKeys(values: Map<Long, V>): Map<UInt, V>? =
    narrowRowKeys(values, 0L..UInt.MAX_VALUE.toLong(), Long::toUInt)

internal fun <V> narrowInt8RowKeys(values: Map<Long, V>): Map<Byte, V>? =
    narrowRowKeys(values, Byte.MIN_VALUE.toLong()..Byte.MAX_VALUE.toLong(), Long::toByte)

internal fun <V> narrowUInt8RowKeys(values: Map<Long, V>): Map<UByte, V>? =
    narrowRowKeys(values, 0L..UByte.MAX_VALUE.toLong(), Long::toUByte)

internal fun <V> narrowInt16RowKeys(values: Map<Long, V>): Map<Short, V>? =
    narrowRowKeys(values, Short.MIN_VALUE.toLong()..Short.MAX_VALUE.toLong(), Long::toShort)

internal fun <V> narrowUInt16RowKeys(values: Map<Long, V>): Map<UShort, V>? =
    narrowRowKeys(values, 0L..UShort.MAX_VALUE.toLong(), Long::toUShort)

internal fun readDebugUnsignedRows(value: GDExtensionConstVariantPtr?, nullableCells: Boolean): CValue =
    readDebugRows(value, nullableCells, readCell = ::readDebugUnsignedCell)

internal fun readDebugUnsignedKeyRows(value: GDExtensionConstVariantPtr?, nullableCells: Boolean): CValue =
    readDebugRows(value, nullableCells, unsignedKeys = true, readCell = ::readDebugUnsignedCell)

private fun readDebugUnsignedCell(cell: GDExtensionConstVariantPtr, budget: DebugCollectionBudget): CValue? {
    if (variantTypeOf(cell) != GDEXTENSION_VARIANT_TYPE_INT) return null
    return variantReadInt(cell)?.let { debugUnsignedInteger(it.toULong(), budget) }
}

internal fun readDebugFloat32Rows(value: GDExtensionConstVariantPtr?, nullableCells: Boolean): CValue =
    readDebugRows(value, nullableCells) { cell, _ ->
        readDoubleRowCell(cell)?.let(::narrowFloatCell)?.let { CValue.Decimal(it.toDouble()) }
    }

/** Inspect Kotlin row parameters before dispatch without copying the full wire payload. */
private fun readDebugRows(
    value: GDExtensionConstVariantPtr?,
    nullableCells: Boolean,
    unsignedKeys: Boolean = false,
    readCell: (GDExtensionConstVariantPtr, DebugCollectionBudget) -> CValue?,
): CValue =
    snapshotCollection(DEBUG_COLLECTION_UNAVAILABLE, DEBUG_COLLECTION_TOO_LARGE) { budget ->
        if (value == null) return@snapshotCollection null

        fun enter(slot: GDExtensionConstVariantPtr, depth: Int): Int? {
            val count = memScoped {
                val size = callNoArgs(this, slot, "size") ?: return@memScoped null
                try { variantReadInt(size.pointer) } finally { size.destroy() }
            } ?: return null
            if (count < 0L || !budget.canEnter(depth, count)) return null
            return count.toInt().takeIf { budget.enter(depth, it) }
        }

        fun readRow(row: GDExtensionConstVariantPtr): CValue.Items? {
            if (variantTypeOf(row) != GDEXTENSION_VARIANT_TYPE_ARRAY) return null
            val count = enter(row, depth = 1) ?: return null
            var scanned = 0
            val cells = walkIndexedWith(row) { cell ->
                if (++scanned > count) return@walkIndexedWith null
                if (variantTypeOf(cell) == GDEXTENSION_VARIANT_TYPE_NIL) {
                    if (nullableCells) CValue.Nil else null
                } else readCell(cell, budget)
            } ?: return null
            return if (cells.size == count) CValue.Items(cells) else null
        }

        when (variantTypeOf(value)) {
            GDEXTENSION_VARIANT_TYPE_ARRAY -> {
                val count = enter(value, depth = 0) ?: return@snapshotCollection null
                var scanned = 0
                val rows = walkIndexedWith(value) { row -> if (++scanned > count) null else readRow(row) }
                if (rows != null && rows.size == count) CValue.Items(rows) else null
            }
            GDEXTENSION_VARIANT_TYPE_DICTIONARY -> {
                val count = enter(value, depth = 0) ?: return@snapshotCollection null
                var scanned = 0
                if (unsignedKeys) {
                    val rows = readDictionaryValues(value, GDEXTENSION_VARIANT_TYPE_INT, ::readIntGroupKey) { row ->
                        if (++scanned > count) null else readRow(row)
                    } ?: return@snapshotCollection null
                    if (rows.size != count) return@snapshotCollection null
                    // Index the engine dictionary with its original INT bits; convert only the preview keys.
                    return@snapshotCollection CValue.FileDictionary(rows.map { (key, row) ->
                        (debugUnsignedInteger(key.toULong(), budget) ?: return@snapshotCollection null) to row
                    })
                }
                val rows = readDictionaryValues(value, GDEXTENSION_VARIANT_TYPE_STRING, ::readStringGroupKey,
                    readKeyText = { key ->
                        if (++scanned > count) null
                        else variantText(key, MAX_DEBUG_COLLECTION_TEXT * 4)?.takeIf { budget.text(it.length) }
                    }, read = ::readRow)
                if (rows != null && rows.size == count) CValue.Entries(rows.toList()) else null
            }
            else -> null
        }
    }

/** Copy an Array of Array rows with exact INT cells, bounded in both dimensions. */
internal fun readLongRows(self: GDExtensionConstVariantPtr?): List<List<Long>>? =
    readBoundedRowArray(self, ::readLongRow)

/** Copy bounded Array rows with exact BOOL cells, rejecting NIL. */
internal fun readBooleanRows(self: GDExtensionConstVariantPtr?): List<List<Boolean>>? =
    readBoundedRowArray(self, ::readBooleanRow)

private fun readBooleanRow(row: GDExtensionConstVariantPtr): List<Boolean>? =
    readBoundedRowArray(row) { cell ->
        if (variantTypeOf(cell) == GDEXTENSION_VARIANT_TYPE_BOOL) variantReadBoolean(cell) else null
    }

/** Preserve explicit NIL cells while keeping the same strict Array-only and size requirements. */
internal fun readNullableLongRows(self: GDExtensionConstVariantPtr?): List<List<Long?>>? =
    readBoundedRowArray(self, ::readNullableLongRow)

private fun readNullableLongRow(row: GDExtensionConstVariantPtr): List<Long?>? {
    val cells = readBoundedRowArray(row) { cell ->
        when (variantTypeOf(cell)) {
            GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(cell)?.let { CValue.Number(it) }
            GDEXTENSION_VARIANT_TYPE_NIL -> CValue.Nil
            else -> null
        }
    } ?: return null
    return ContainerRules.nullableLongs(cells)
}

internal fun readNullableStringRows(self: GDExtensionConstVariantPtr?): List<List<String?>>? =
    readBoundedRowArray(self, ::readNullableStringRow)

private fun readNullableStringRow(row: GDExtensionConstVariantPtr): List<String?>? {
    val cells = readBoundedRowArray(row) { cell ->
        when (variantTypeOf(cell)) {
            GDEXTENSION_VARIANT_TYPE_STRING -> variantText(cell)?.let { CValue.Text(it) }
            GDEXTENSION_VARIANT_TYPE_NIL -> CValue.Nil
            else -> null
        }
    } ?: return null
    return ContainerRules.nullableStrings(cells)
}

internal fun readNullableBooleanRows(self: GDExtensionConstVariantPtr?): List<List<Boolean?>>? =
    readBoundedRowArray(self, ::readNullableBooleanRow)

private fun readNullableBooleanRow(row: GDExtensionConstVariantPtr): List<Boolean?>? {
    val cells = readBoundedRowArray(row) { cell ->
        when (variantTypeOf(cell)) {
            GDEXTENSION_VARIANT_TYPE_BOOL -> variantReadBoolean(cell)?.let { CValue.Flag(it) }
            GDEXTENSION_VARIANT_TYPE_NIL -> CValue.Nil
            else -> null
        }
    } ?: return null
    return ContainerRules.nullableBooleans(cells)
}

private fun readBoundedIntegerCell(cell: GDExtensionConstVariantPtr, bounds: LongRange): Long? {
    if (variantTypeOf(cell) != GDEXTENSION_VARIANT_TYPE_INT) return null
    return variantReadInt(cell)?.takeIf { it in bounds }
}

private val signed16BitRange = Short.MIN_VALUE.toLong()..Short.MAX_VALUE.toLong()
private val unsigned16BitRange = 0L..UShort.MAX_VALUE.toLong()
private val signed8BitRange = Byte.MIN_VALUE.toLong()..Byte.MAX_VALUE.toLong()
private val unsigned8BitRange = 0L..UByte.MAX_VALUE.toLong()

private fun readBoundedIntegerRow(row: GDExtensionConstVariantPtr, bounds: LongRange): List<Long>? =
    readBoundedRowArray(row) { readBoundedIntegerCell(it, bounds) }

private fun readNullableBoundedIntegerRow(row: GDExtensionConstVariantPtr, bounds: LongRange): List<Long?>? {
    val cells = readBoundedRowArray(row) { cell ->
        if (variantTypeOf(cell) == GDEXTENSION_VARIANT_TYPE_NIL) CValue.Nil
        else readBoundedIntegerCell(cell, bounds)?.let { CValue.Number(it) }
    } ?: return null
    return cells.map { (it as? CValue.Number)?.value }
}

internal fun readShortRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<Short>>? =
    readExactStringKeyRowMap(self) { row ->
        readBoundedIntegerRow(row, signed16BitRange)?.map { it.toShort() }
    }

internal fun readNullableShortRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<Short?>>? =
    readExactStringKeyRowMap(self) { row ->
        readNullableBoundedIntegerRow(row, signed16BitRange)?.map { it?.toShort() }
    }

internal fun readIntKeyShortRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<Short>>? =
    readIntKeyRowMap(self) { row ->
        readBoundedIntegerRow(row, signed16BitRange)?.map { it.toShort() }
    }

internal fun readIntKeyNullableShortRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<Short?>>? =
    readIntKeyRowMap(self) { row ->
        readNullableBoundedIntegerRow(row, signed16BitRange)?.map { it?.toShort() }
    }

internal fun readUShortRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<UShort>>? =
    readExactStringKeyRowMap(self) { row ->
        readBoundedIntegerRow(row, unsigned16BitRange)?.map { it.toUShort() }
    }

internal fun readNullableUShortRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<UShort?>>? =
    readExactStringKeyRowMap(self) { row ->
        readNullableBoundedIntegerRow(row, unsigned16BitRange)?.map { it?.toUShort() }
    }

internal fun readIntKeyUShortRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<UShort>>? =
    readIntKeyRowMap(self) { row ->
        readBoundedIntegerRow(row, unsigned16BitRange)?.map { it.toUShort() }
    }

internal fun readIntKeyNullableUShortRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<UShort?>>? =
    readIntKeyRowMap(self) { row ->
        readNullableBoundedIntegerRow(row, unsigned16BitRange)?.map { it?.toUShort() }
    }

internal fun readByteRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<Byte>>? =
    readExactStringKeyRowMap(self) { row ->
        readBoundedIntegerRow(row, signed8BitRange)?.map { it.toByte() }
    }

internal fun readNullableByteRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<Byte?>>? =
    readExactStringKeyRowMap(self) { row ->
        readNullableBoundedIntegerRow(row, signed8BitRange)?.map { it?.toByte() }
    }

internal fun readIntKeyByteRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<Byte>>? =
    readIntKeyRowMap(self) { row ->
        readBoundedIntegerRow(row, signed8BitRange)?.map { it.toByte() }
    }

internal fun readIntKeyNullableByteRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<Byte?>>? =
    readIntKeyRowMap(self) { row ->
        readNullableBoundedIntegerRow(row, signed8BitRange)?.map { it?.toByte() }
    }

internal fun readUByteRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<UByte>>? =
    readExactStringKeyRowMap(self) { row ->
        readBoundedIntegerRow(row, unsigned8BitRange)?.map { it.toUByte() }
    }

internal fun readNullableUByteRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<UByte?>>? =
    readExactStringKeyRowMap(self) { row ->
        readNullableBoundedIntegerRow(row, unsigned8BitRange)?.map { it?.toUByte() }
    }

internal fun readIntKeyUByteRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<UByte>>? =
    readIntKeyRowMap(self) { row ->
        readBoundedIntegerRow(row, unsigned8BitRange)?.map { it.toUByte() }
    }

internal fun readIntKeyNullableUByteRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<UByte?>>? =
    readIntKeyRowMap(self) { row ->
        readNullableBoundedIntegerRow(row, unsigned8BitRange)?.map { it?.toUByte() }
    }

private fun readUInt32Cell(cell: GDExtensionConstVariantPtr): UInt? {
    if (variantTypeOf(cell) != GDEXTENSION_VARIANT_TYPE_INT) return null
    val number = variantReadInt(cell) ?: return null
    return if (number in 0L..UInt.MAX_VALUE.toLong()) number.toUInt() else null
}

private fun readUIntRow(row: GDExtensionConstVariantPtr): List<UInt>? = readBoundedRowArray(row, ::readUInt32Cell)

private fun readNullableUIntRow(row: GDExtensionConstVariantPtr): List<UInt?>? {
    val cells = readBoundedRowArray(row) { cell ->
        if (variantTypeOf(cell) == GDEXTENSION_VARIANT_TYPE_NIL) CValue.Nil
        else readUInt32Cell(cell)?.let { CValue.Number(it.toLong()) }
    } ?: return null
    return cells.map { (it as? CValue.Number)?.value?.toUInt() }
}

internal fun readUIntRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<UInt>>? =
    readExactStringKeyRowMap(self, ::readUIntRow)

internal fun readNullableUIntRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<UInt?>>? =
    readExactStringKeyRowMap(self, ::readNullableUIntRow)

internal fun readIntKeyUIntRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<UInt>>? =
    readIntKeyRowMap(self, ::readUIntRow)

internal fun readIntKeyNullableUIntRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<UInt?>>? =
    readIntKeyRowMap(self, ::readNullableUIntRow)

private fun readInt32Cell(cell: GDExtensionConstVariantPtr): Int? {
    if (variantTypeOf(cell) != GDEXTENSION_VARIANT_TYPE_INT) return null
    val number = variantReadInt(cell) ?: return null
    return number.toInt().takeIf { it.toLong() == number }
}

private fun readIntRow(row: GDExtensionConstVariantPtr): List<Int>? = readBoundedRowArray(row, ::readInt32Cell)

private fun readNullableIntRow(row: GDExtensionConstVariantPtr): List<Int?>? {
    val cells = readBoundedRowArray(row) { cell ->
        if (variantTypeOf(cell) == GDEXTENSION_VARIANT_TYPE_NIL) CValue.Nil
        else readInt32Cell(cell)?.let { CValue.Number(it.toLong()) }
    } ?: return null
    return cells.map { (it as? CValue.Number)?.value?.toInt() }
}

internal fun readIntRows(self: GDExtensionConstVariantPtr?): List<List<Int>>? =
    readBoundedRowArray(self, ::readIntRow)

internal fun readNullableIntRows(self: GDExtensionConstVariantPtr?): List<List<Int?>>? =
    readBoundedRowArray(self, ::readNullableIntRow)

internal fun readIntRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<Int>>? =
    readExactStringKeyRowMap(self, ::readIntRow)

internal fun readNullableIntRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<Int?>>? =
    readExactStringKeyRowMap(self, ::readNullableIntRow)

internal fun readIntKeyIntRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<Int>>? =
    readIntKeyRowMap(self, ::readIntRow)

internal fun readIntKeyNullableIntRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<Int?>>? =
    readIntKeyRowMap(self, ::readNullableIntRow)

private fun readStringRowMapCell(cell: GDExtensionConstVariantPtr): String? =
    if (variantTypeOf(cell) == GDEXTENSION_VARIANT_TYPE_STRING) variantText(cell)?.takeUnless { '\u0000' in it } else null

private fun readStringRowMapRow(row: GDExtensionConstVariantPtr): List<String>? =
    readBoundedRowArray(row, ::readStringRowMapCell)

private fun readNullableStringRowMapRow(row: GDExtensionConstVariantPtr): List<String?>? {
    val cells = readBoundedRowArray(row) { cell ->
        if (variantTypeOf(cell) == GDEXTENSION_VARIANT_TYPE_NIL) CValue.Nil
        else readStringRowMapCell(cell)?.let { CValue.Text(it) }
    } ?: return null
    return ContainerRules.nullableStrings(cells)
}

private fun <T> readExactStringKeyRowMap(
    self: GDExtensionConstVariantPtr?,
    read: (GDExtensionConstVariantPtr) -> List<T>?,
): Map<String, List<T>>? {
    if (!boundedRowMap(self)) return null
    return readDictionaryValues(
        self, GDEXTENSION_VARIANT_TYPE_STRING, { (it as? CValue.Text)?.value?.takeUnless { key -> '\u0000' in key } }, read = read,
    )
}

private fun readDoubleRowCell(cell: GDExtensionConstVariantPtr): Double? =
    if (variantTypeOf(cell) == GDEXTENSION_VARIANT_TYPE_FLOAT) variantReadFloat(cell)?.takeIf { it.isFinite() } else null

private fun readDoubleRow(row: GDExtensionConstVariantPtr): List<Double>? =
    readBoundedRowArray(row, ::readDoubleRowCell)

private fun readNullableDoubleRow(row: GDExtensionConstVariantPtr): List<Double?>? {
    val cells = readBoundedRowArray(row) { cell ->
        if (variantTypeOf(cell) == GDEXTENSION_VARIANT_TYPE_NIL) CValue.Nil
        else readDoubleRowCell(cell)?.let { CValue.Decimal(it) }
    } ?: return null
    return ContainerRules.nullableDoubles(cells)
}

internal fun readDoubleRows(self: GDExtensionConstVariantPtr?): List<List<Double>>? =
    readBoundedRowArray(self, ::readDoubleRow)

internal fun readNullableDoubleRows(self: GDExtensionConstVariantPtr?): List<List<Double?>>? =
    readBoundedRowArray(self, ::readNullableDoubleRow)

internal fun readDoubleRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<Double>>? =
    readExactStringKeyRowMap(self, ::readDoubleRow)

internal fun readNullableDoubleRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<Double?>>? =
    readExactStringKeyRowMap(self, ::readNullableDoubleRow)

internal fun readIntKeyDoubleRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<Double>>? =
    readIntKeyRowMap(self, ::readDoubleRow)

internal fun readIntKeyNullableDoubleRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<Double?>>? =
    readIntKeyRowMap(self, ::readNullableDoubleRow)

internal fun readStringRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<String>>? =
    readExactStringKeyRowMap(self, ::readStringRowMapRow)

internal fun readNullableStringRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<String?>>? =
    readExactStringKeyRowMap(self, ::readNullableStringRowMapRow)

internal fun readIntKeyStringRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<String>>? =
    readIntKeyRowMap(self, ::readStringRowMapRow)

internal fun readIntKeyNullableStringRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<String?>>? =
    readIntKeyRowMap(self, ::readNullableStringRowMapRow)

internal fun readBooleanRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<Boolean>>? =
    readStringKeyRowMap(self, ::readBooleanRow)

internal fun readNullableBooleanRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<Boolean?>>? =
    readStringKeyRowMap(self, ::readNullableBooleanRow)

internal fun readIntKeyBooleanRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<Boolean>>? =
    readIntKeyRowMap(self, ::readBooleanRow)

internal fun readIntKeyNullableBooleanRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<Boolean?>>? =
    readIntKeyRowMap(self, ::readNullableBooleanRow)

/** Snapshot a Dictionary with real STRING keys and the same bounded Int64 rows as an Array of rows. */
internal fun readLongRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<Long>>? =
    readStringKeyRowMap(self, ::readLongRow)

internal fun readNullableLongRowMap(self: GDExtensionConstVariantPtr?): Map<String, List<Long?>>? =
    readStringKeyRowMap(self, ::readNullableLongRow)

private fun <T> readStringKeyRowMap(
    self: GDExtensionConstVariantPtr?,
    read: (GDExtensionConstVariantPtr) -> List<T>?,
): Map<String, List<T>>? {
    if (!boundedRowMap(self)) return null
    return readDictionaryValues(self, GDEXTENSION_VARIANT_TYPE_STRING, { (it as? CValue.Text)?.value }, read = read)
}

/** Read the engine INT key directly, without a text or floating-point conversion. */
internal fun readIntKeyLongRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<Long>>? =
    readIntKeyRowMap(self, ::readLongRow)

internal fun readIntKeyNullableLongRowMap(self: GDExtensionConstVariantPtr?): Map<Long, List<Long?>>? =
    readIntKeyRowMap(self, ::readNullableLongRow)

private fun <T> readIntKeyRowMap(
    self: GDExtensionConstVariantPtr?,
    read: (GDExtensionConstVariantPtr) -> List<T>?,
): Map<Long, List<T>>? {
    if (!boundedRowMap(self)) return null
    return readDictionaryValues(self, GDEXTENSION_VARIANT_TYPE_INT, { (it as? CValue.Number)?.value }, read = read)
}

/** Read two complete dictionaries before exposing any values to Kotlin. */
private fun <K : Any, V> readInt64GroupMap(
    self: GDExtensionConstVariantPtr?, keyType: GDExtensionVariantType, decodeKey: (CValue) -> K?,
    readGroup: (GDExtensionConstVariantPtr) -> Map<Long, V>?,
): Map<K, Map<Long, V>>? {
    if (!boundedRowMap(self)) return null
    return readDictionaryValues(self, keyType, decodeKey,
        readKeyText = { slot -> if (keyType == GDEXTENSION_VARIANT_TYPE_STRING_NAME) readBoundedGroupName(slot)
            else variantText(slot) }, read = readGroup)
}

private fun readStringGroupKey(value: CValue): String? =
    (value as? CValue.Text)?.value?.takeUnless { '\u0000' in it }

private fun readBoundedGroupName(slot: GDExtensionConstVariantPtr): String? =
    variantText(slot, MAX_PACKED_MAP_KEY_POINTS.toLong() * 4)?.takeIf(::validPackedMapKey)

private fun readNameGroupKey(value: CValue): StringName? = (value as? CValue.Name)?.value?.let(::StringName)

private fun readIntGroupKey(value: CValue): Long? = (value as? CValue.Number)?.value

private fun readNullableInt64Group(group: GDExtensionConstVariantPtr): Map<Long, Long?>? {
    if (!boundedRowMap(group)) return null
    val entries = readDictionaryValues(group, GDEXTENSION_VARIANT_TYPE_INT, ::readIntGroupKey) { value ->
        when (variantTypeOf(value)) {
            GDEXTENSION_VARIANT_TYPE_NIL -> CValue.Nil
            GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(value)?.let { CValue.Number(it) }
            else -> null
        }
    } ?: return null
    return entries.mapValues { (_, value) -> (value as? CValue.Number)?.value }
}

private fun readInt64Group(group: GDExtensionConstVariantPtr): Map<Long, Long>? {
    if (!boundedRowMap(group)) return null
    return readDictionaryValues(group, GDEXTENSION_VARIANT_TYPE_INT, ::readIntGroupKey) { value ->
        if (variantTypeOf(value) == GDEXTENSION_VARIANT_TYPE_INT) variantReadInt(value) else null
    }
}

internal fun readNestedNullableInt64Map(self: GDExtensionConstVariantPtr?): Map<String, Map<Long, Long?>>? =
    readInt64GroupMap(self, GDEXTENSION_VARIANT_TYPE_STRING, ::readStringGroupKey, ::readNullableInt64Group)

internal fun readNestedInt64Map(self: GDExtensionConstVariantPtr?): Map<String, Map<Long, Long>>? =
    readInt64GroupMap(self, GDEXTENSION_VARIANT_TYPE_STRING, ::readStringGroupKey, ::readInt64Group)

internal fun readNameKeyNestedNullableInt64Map(self: GDExtensionConstVariantPtr?): Map<StringName, Map<Long, Long?>>? =
    readInt64GroupMap(self, GDEXTENSION_VARIANT_TYPE_STRING_NAME, ::readNameGroupKey, ::readNullableInt64Group)

internal fun readNameKeyNestedInt64Map(self: GDExtensionConstVariantPtr?): Map<StringName, Map<Long, Long>>? =
    readInt64GroupMap(self, GDEXTENSION_VARIANT_TYPE_STRING_NAME, ::readNameGroupKey, ::readInt64Group)

internal fun readIntKeyNestedNullableInt64Map(self: GDExtensionConstVariantPtr?): Map<Long, Map<Long, Long?>>? =
    readInt64GroupMap(self, GDEXTENSION_VARIANT_TYPE_INT, ::readIntGroupKey, ::readNullableInt64Group)

internal fun readIntKeyNestedInt64Map(self: GDExtensionConstVariantPtr?): Map<Long, Map<Long, Long>>? =
    readInt64GroupMap(self, GDEXTENSION_VARIANT_TYPE_INT, ::readIntGroupKey, ::readInt64Group)

internal fun buildNestedNullableInt64Map(mem: MemScope, groups: Map<String, Map<Long, Long?>>): VariantSlot? =
    buildInt64GroupMap(mem, groups, GDEXTENSION_VARIANT_TYPE_STRING, GDEXTENSION_VARIANT_TYPE_NIL, ::dictAssign)

internal fun buildNestedInt64Map(mem: MemScope, groups: Map<String, Map<Long, Long>>): VariantSlot? =
    buildInt64GroupMap(mem, groups, GDEXTENSION_VARIANT_TYPE_STRING, GDEXTENSION_VARIANT_TYPE_INT, ::dictAssign)

internal fun buildNameKeyNestedNullableInt64Map(mem: MemScope, groups: Map<StringName, Map<Long, Long?>>): VariantSlot? =
    buildInt64GroupMap(mem, groups, GDEXTENSION_VARIANT_TYPE_STRING_NAME, GDEXTENSION_VARIANT_TYPE_NIL, ::dictAssign)

internal fun buildNameKeyNestedInt64Map(mem: MemScope, groups: Map<StringName, Map<Long, Long>>): VariantSlot? =
    buildInt64GroupMap(mem, groups, GDEXTENSION_VARIANT_TYPE_STRING_NAME, GDEXTENSION_VARIANT_TYPE_INT, ::dictAssign)

internal fun narrowInt32GroupMap(groups: Map<Long, Map<Long, Long>>): Map<Long, Map<Long, Int>>? =
    groups.mapValues { (_, group) ->
        group.mapValues { (_, cell) -> cell.toInt().takeIf { it.toLong() == cell } ?: return null }
    }

internal fun narrowNullableInt32GroupMap(groups: Map<Long, Map<Long, Long?>>): Map<Long, Map<Long, Int?>>? =
    groups.mapValues { (_, group) ->
        group.mapValues { (_, cell) ->
            if (cell == null) null else cell.toInt().takeIf { it.toLong() == cell } ?: return null
        }
    }

internal fun buildIntKeyNestedNullableInt64Map(mem: MemScope, groups: Map<Long, Map<Long, Long?>>): VariantSlot? =
    buildInt64GroupMap(mem, groups, GDEXTENSION_VARIANT_TYPE_INT, GDEXTENSION_VARIANT_TYPE_NIL, ::dictAssign)

internal fun buildIntKeyNestedInt64Map(mem: MemScope, groups: Map<Long, Map<Long, Long>>): VariantSlot? =
    buildInt64GroupMap(mem, groups, GDEXTENSION_VARIANT_TYPE_INT, GDEXTENSION_VARIANT_TYPE_INT, ::dictAssign)

private fun readDoubleGroup(group: GDExtensionConstVariantPtr): Map<Long, Double>? {
    if (!boundedRowMap(group)) return null
    return readDictionaryValues(group, GDEXTENSION_VARIANT_TYPE_INT, ::readIntGroupKey, read = ::readDoubleRowCell)
}

private fun readNullableDoubleGroup(group: GDExtensionConstVariantPtr): Map<Long, Double?>? {
    if (!boundedRowMap(group)) return null
    val cells = readDictionaryValues(group, GDEXTENSION_VARIANT_TYPE_INT, ::readIntGroupKey) { cell ->
        if (variantTypeOf(cell) == GDEXTENSION_VARIANT_TYPE_NIL) CValue.Nil
        else readDoubleRowCell(cell)?.let { CValue.Decimal(it) }
    } ?: return null
    return cells.mapValues { (_, cell) -> (cell as? CValue.Decimal)?.value }
}

internal fun readNameKeyNestedDoubleMap(self: GDExtensionConstVariantPtr?): Map<StringName, Map<Long, Double>>? =
    readInt64GroupMap(self, GDEXTENSION_VARIANT_TYPE_STRING_NAME, ::readNameGroupKey, ::readDoubleGroup)

internal fun readNameKeyNestedNullableDoubleMap(self: GDExtensionConstVariantPtr?): Map<StringName, Map<Long, Double?>>? =
    readInt64GroupMap(self, GDEXTENSION_VARIANT_TYPE_STRING_NAME, ::readNameGroupKey, ::readNullableDoubleGroup)

internal fun readNestedDoubleMap(self: GDExtensionConstVariantPtr?): Map<String, Map<Long, Double>>? =
    readInt64GroupMap(self, GDEXTENSION_VARIANT_TYPE_STRING, ::readStringGroupKey, ::readDoubleGroup)

internal fun readNestedNullableDoubleMap(self: GDExtensionConstVariantPtr?): Map<String, Map<Long, Double?>>? =
    readInt64GroupMap(self, GDEXTENSION_VARIANT_TYPE_STRING, ::readStringGroupKey, ::readNullableDoubleGroup)

internal fun readIntKeyNestedDoubleMap(self: GDExtensionConstVariantPtr?): Map<Long, Map<Long, Double>>? =
    readInt64GroupMap(self, GDEXTENSION_VARIANT_TYPE_INT, ::readIntGroupKey, ::readDoubleGroup)

internal fun readIntKeyNestedNullableDoubleMap(self: GDExtensionConstVariantPtr?): Map<Long, Map<Long, Double?>>? =
    readInt64GroupMap(self, GDEXTENSION_VARIANT_TYPE_INT, ::readIntGroupKey, ::readNullableDoubleGroup)

internal fun buildNameKeyNestedDoubleMap(mem: MemScope, groups: Map<StringName, Map<Long, Double>>): VariantSlot? =
    buildDoubleGroupMap(mem, groups, GDEXTENSION_VARIANT_TYPE_STRING_NAME, GDEXTENSION_VARIANT_TYPE_FLOAT, ::dictAssign)

internal fun buildNameKeyNestedNullableDoubleMap(mem: MemScope, groups: Map<StringName, Map<Long, Double?>>): VariantSlot? =
    buildDoubleGroupMap(mem, groups, GDEXTENSION_VARIANT_TYPE_STRING_NAME, GDEXTENSION_VARIANT_TYPE_NIL, ::dictAssign)

internal fun buildNestedDoubleMap(mem: MemScope, groups: Map<String, Map<Long, Double>>): VariantSlot? =
    buildDoubleGroupMap(mem, groups, GDEXTENSION_VARIANT_TYPE_STRING, GDEXTENSION_VARIANT_TYPE_FLOAT, ::dictAssign)

internal fun buildNestedNullableDoubleMap(mem: MemScope, groups: Map<String, Map<Long, Double?>>): VariantSlot? =
    buildDoubleGroupMap(mem, groups, GDEXTENSION_VARIANT_TYPE_STRING, GDEXTENSION_VARIANT_TYPE_NIL, ::dictAssign)

internal fun buildIntKeyNestedDoubleMap(mem: MemScope, groups: Map<Long, Map<Long, Double>>): VariantSlot? =
    buildDoubleGroupMap(mem, groups, GDEXTENSION_VARIANT_TYPE_INT, GDEXTENSION_VARIANT_TYPE_FLOAT, ::dictAssign)

internal fun buildIntKeyNestedNullableDoubleMap(mem: MemScope, groups: Map<Long, Map<Long, Double?>>): VariantSlot? =
    buildDoubleGroupMap(mem, groups, GDEXTENSION_VARIANT_TYPE_INT, GDEXTENSION_VARIANT_TYPE_NIL, ::dictAssign)

private fun <K : Any> buildDoubleGroupMap(
    mem: MemScope, groups: Map<K, Map<Long, Double?>>, keyType: GDExtensionVariantType,
    cellType: GDExtensionVariantType, assign: (VariantSlot, K, VariantSlot) -> Boolean,
): VariantSlot? {
    if (groups.size > MAX_VALUE_ROW_SIZE || groups.values.any { group ->
            group.size > MAX_VALUE_ROW_SIZE || group.values.any { it != null && !it.isFinite() }
        }) {
        KotlinScriptType.count("container_fail")
        return null
    }
    return buildNestedGroupMap(mem, groups, keyType, assign) { scope, group ->
        buildIntKeyScalarDictionary(scope, group, cellType) { CValue.Decimal(it) }
    }
}

private fun <K : Any> buildInt64GroupMap(
    mem: MemScope, groups: Map<K, Map<Long, Long?>>, keyType: GDExtensionVariantType,
    cellType: GDExtensionVariantType, assign: (VariantSlot, K, VariantSlot) -> Boolean,
): VariantSlot? = buildNestedGroupMap(mem, groups, keyType, assign) { scope, group ->
    buildIntKeyLongDictionary(scope, group, cellType)
}

private fun <K : Any, V> buildNestedGroupMap(
    mem: MemScope, groups: Map<K, Map<Long, V>>, keyType: GDExtensionVariantType,
    assign: (VariantSlot, K, VariantSlot) -> Boolean,
    buildGroup: (MemScope, Map<Long, V>) -> VariantSlot?,
): VariantSlot? {
    if (groups.size > MAX_VALUE_ROW_SIZE || groups.values.any { it.size > MAX_VALUE_ROW_SIZE } ||
        groups.keys.any { it is String && '\u0000' in it || it is StringName && !validPackedMapKey(it.text) }) {
        KotlinScriptType.count("container_fail")
        return null
    }
    val outer = typedDictionarySlot(mem, GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong(), "",
        keyBuiltin = keyType.toLong()) ?: return null
    for ((key, group) in groups) {
        val written = memScoped {
            val inner = buildGroup(this, group) ?: return@memScoped false
            try {
                assign(outer, key, inner)
            } finally {
                inner.destroy()
            }
        }
        if (!written) {
            outer.destroy()
            return null
        }
    }
    return outer
}

private fun boundedRowMap(self: GDExtensionConstVariantPtr?): Boolean {
    if (self == null || variantTypeOf(self) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return false
    val count = memScoped {
        val size = callNoArgs(this, self, "size") ?: return@memScoped null
        val found = variantReadInt(size.pointer)
        size.destroy()
        found
    } ?: return false
    val bounded = count in 0L..MAX_VALUE_ROW_SIZE.toLong()
    if (!bounded) KotlinScriptType.count("container_fail")
    return bounded
}

private fun readLongRow(row: GDExtensionConstVariantPtr): List<Long>? =
    readBoundedRowArray(row) { cell ->
        if (variantTypeOf(cell) == GDEXTENSION_VARIANT_TYPE_INT) variantReadInt(cell) else null
    }

private fun <T> readBoundedRowArray(
    row: GDExtensionConstVariantPtr?,
    read: (GDExtensionConstVariantPtr) -> T?,
): List<T>? {
    if (row == null || variantTypeOf(row) != GDEXTENSION_VARIANT_TYPE_ARRAY) return null
    var count = 0
    return walkIndexedWith(row) { cell ->
        if (++count > MAX_VALUE_ROW_SIZE) null else read(cell)
    }
}

/**
 * P5-187 — the packed text rows a script method parameter may carry: a **typed** `Array[PackedStringArray]`, the
 * argument of `EditorTranslationParserPlugin._customize_strings` (extension_api.json `typedarray::PackedStringArray`;
 * editor_translation_parser.cpp:93-101 builds it typed). Read as a snapshot — the rows are copied out, as every
 * container parameter of this boundary is (the declared `List<List<String>>` is a value, like C#'s copied `string[]`
 * elements); what the engine keeps is the returned list (`GDVIRTUAL_CALL(_customize_strings, new_strings,
 * new_strings)`), so a Kotlin implementation edits by returning, which is how the engine reads it anyway.
 *
 * Strict on purpose: an untyped Array — even one holding only PackedStringArrays — is refused, as GDScript's typed
 * `Array[PackedStringArray]` parameter refuses it. The reader also refuses every other element type.
 */
internal fun readPackedStringRows(self: GDExtensionConstVariantPtr?, bounded: Boolean = false): List<List<String>>? {
    if (self == null || variantTypeOf(self) != GDEXTENSION_VARIANT_TYPE_ARRAY) return null
    if (typedArrayElementBuiltin(self) != GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY.toLong()) {
        KotlinScriptType.count("container_fail")
        return null
    }
    if (!bounded) return walkIndexedWith(self) { element -> packedStringRow(element) }
    return readBoundedRowArray(self) { row ->
        if (variantTypeOf(row) != GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY) return@readBoundedRowArray null
        var count = 0
        walkIndexedWith(row) { cell ->
            if (++count > MAX_VALUE_ROW_SIZE || variantTypeOf(cell) != GDEXTENSION_VARIANT_TYPE_STRING) null
            else variantText(cell)
        }
    }
}

/** Reads the engine Array[String] type tag before copying its elements. */
internal fun readTypedStringArray(self: GDExtensionConstVariantPtr?): List<String>? {
    if (self == null || typedArrayElementBuiltin(self) != GDEXTENSION_VARIANT_TYPE_STRING.toLong()) {
        KotlinScriptType.count("container_fail")
        return null
    }
    return walkIndexedWith(self) { cell ->
        if (variantTypeOf(cell) == GDEXTENSION_VARIANT_TYPE_STRING) variantText(cell) else null
    }
}

private fun typedArrayElementBuiltin(self: GDExtensionConstVariantPtr): Long? = memScoped {
    val slot = callNoArgs(this, self, "get_typed_builtin") ?: return@memScoped null
    try { variantReadInt(slot.pointer) } finally { slot.destroy() }
}

/** glTF import passes TypedArray<NodePath> as a borrowed argument. Return an exact, detached path snapshot. */
internal fun readTypedStringNames(self: GDExtensionConstVariantPtr?): List<StringName>? {
    val nameType = GDEXTENSION_VARIANT_TYPE_STRING_NAME
    if (self == null || variantTypeOf(self) != GDEXTENSION_VARIANT_TYPE_ARRAY ||
        typedArrayElementBuiltin(self) != nameType.toLong()
    ) return null
    return walkIndexedWith(self) { element ->
        if (variantTypeOf(element) == nameType) variantText(element)?.let(::StringName) else null
    }
}

internal fun readGltfPointerPaths(self: GDExtensionConstVariantPtr?): List<NodePath>? {
    if (self == null || variantTypeOf(self) != GDEXTENSION_VARIANT_TYPE_ARRAY) return null
    if (typedArrayElementBuiltin(self) != GDEXTENSION_VARIANT_TYPE_NODE_PATH.toLong()) {
        KotlinScriptType.count("container_fail")
        return null
    }
    return readBoundedRowArray(self) { slot ->
        if (variantTypeOf(slot) == GDEXTENSION_VARIANT_TYPE_NODE_PATH) variantText(slot)?.let(::NodePath) else null
    }
}

internal fun readPackedVector2Rows(self: GDExtensionConstVariantPtr?): List<List<Vector2>>? {
    if (self == null || variantTypeOf(self) != GDEXTENSION_VARIANT_TYPE_ARRAY) return null
    val packedType = GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY
    if (typedArrayElementBuiltin(self) != packedType.toLong()) {
        KotlinScriptType.count("container_fail")
        return null
    }
    return readBoundedRowArray(self) { row ->
        if (variantTypeOf(row) != packedType) return@readBoundedRowArray null
        var count = 0
        walkIndexedWith(row) { cell ->
            if (++count > MAX_VALUE_ROW_SIZE) null
            else readMath(cell, MathKind.VECTOR2)?.let { Vector2(it[0], it[1]) }
        }
    }
}

internal fun readPackedByteRows(self: GDExtensionConstVariantPtr?): List<PackedByteArray>? {
    if (self == null || variantTypeOf(self) != GDEXTENSION_VARIANT_TYPE_ARRAY) return null
    val packedType = GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY
    if (typedArrayElementBuiltin(self) != packedType.toLong()) {
        KotlinScriptType.count("container_fail")
        return null
    }
    val budget = PackedByteSnapshot()
    return readBoundedRowArray(self, budget::read)
}

/** OggPacketSequence returns ordinary inner Arrays of PackedByteArray. A typed inner row must agree. */
internal fun readPackedBytePages(self: GDExtensionConstVariantPtr?): List<List<PackedByteArray>>? {
    if (self == null || !matchesArrayBuiltin(self, GDEXTENSION_VARIANT_TYPE_ARRAY)) return null
    var packetsRemaining = MAX_PACKET_COUNT
    val bytes = PackedByteSnapshot()
    return readBoundedRowArray(self) { page ->
        if (!matchesArrayBuiltin(page, GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY)) return@readBoundedRowArray null
        readBoundedRowArray(page) { packet ->
            if (packetsRemaining-- <= 0) null else bytes.read(packet)
        }
    }
}

private fun matchesArrayBuiltin(array: GDExtensionConstVariantPtr, element: GDExtensionVariantType): Boolean {
    if (variantTypeOf(array) != GDEXTENSION_VARIANT_TYPE_ARRAY) return false
    val builtin = typedArrayElementBuiltin(array) ?: return false
    return builtin == GDEXTENSION_VARIANT_TYPE_NIL.toLong() || builtin == element.toLong()
}

/** A complete typed snapshot with one shared byte budget over all packed values. */
internal fun readPackedByteMap(self: GDExtensionConstVariantPtr?): Map<String, PackedByteArray>? {
    if (!boundedRowMap(self)) return null
    val budget = PackedByteSnapshot()
    return readDictionaryValues(self, GDEXTENSION_VARIANT_TYPE_STRING, ::readStringGroupKey,
        readKeyText = { readBoundedString(it, MAX_PACKED_MAP_KEY_POINTS) }, read = budget::read)
}

private fun <Packed, Element> readPackedIntegerMap(
    self: GDExtensionConstVariantPtr?, type: GDExtensionVariantType, elementBytes: Int,
    convert: (Long) -> Element?, pack: (List<Element>) -> Packed,
): Map<String, Packed>? =
    readPackedIntegerMapWithKeys(self, type, elementBytes, convert, pack, GDEXTENSION_VARIANT_TYPE_STRING,
        { readBoundedString(it, MAX_PACKED_MAP_KEY_POINTS) }, ::readStringGroupKey)

private fun <Packed, Element> readNamedPackedIntegerMap(
    self: GDExtensionConstVariantPtr?, type: GDExtensionVariantType, elementBytes: Int,
    convert: (Long) -> Element?, pack: (List<Element>) -> Packed,
): Map<StringName, Packed>? {
    if (!matchesPackedMapType(self, GDEXTENSION_VARIANT_TYPE_STRING_NAME, type)) return null
    return readPackedIntegerMapWithKeys(self, type, elementBytes, convert, pack,
        GDEXTENSION_VARIANT_TYPE_STRING_NAME, ::readBoundedGroupName, ::readNameGroupKey)
}

private fun matchesPackedMapType(
    self: GDExtensionConstVariantPtr?, keyType: GDExtensionVariantType, valueType: GDExtensionVariantType,
): Boolean {
    if (self == null || variantTypeOf(self) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return false
    val untyped = GDEXTENSION_VARIANT_TYPE_NIL.toLong()
    val keyBuiltin = dictionaryBuiltin(self, "get_typed_key_builtin")
    val valueBuiltin = dictionaryBuiltin(self, "get_typed_value_builtin")
    val matches = (keyBuiltin == untyped || keyBuiltin == keyType.toLong()) &&
        (valueBuiltin == untyped || valueBuiltin == valueType.toLong())
    if (!matches) KotlinScriptType.count("container_fail")
    return matches
}

private fun <Key : Any, Packed, Element> readPackedIntegerMapWithKeys(
    self: GDExtensionConstVariantPtr?, type: GDExtensionVariantType, elementBytes: Int,
    convert: (Long) -> Element?, pack: (List<Element>) -> Packed,
    keyType: GDExtensionVariantType, readKeyText: (GDExtensionConstVariantPtr) -> String?, decodeKey: (CValue) -> Key?,
): Map<Key, Packed>? {
    if (!boundedRowMap(self)) return null
    var remaining = MAX_PACKED_CONTAINER_BYTES / elementBytes
    return readDictionaryValues(self, keyType, decodeKey, readKeyText) { packed ->
        if (variantTypeOf(packed) != type) return@readDictionaryValues null
        walkIndexedWith(packed) { cell ->
            if (remaining-- <= 0 || variantTypeOf(cell) != GDEXTENSION_VARIANT_TYPE_INT) null
            else variantReadInt(cell)?.let(convert)
        }?.let(pack)
    }
}

private fun packedInt32Cell(value: Long): Int? =
    value.takeIf { it in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong() }?.toInt()

internal fun readPackedInt32Map(self: GDExtensionConstVariantPtr?): Map<String, PackedInt32Array>? =
    readPackedIntegerMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY, Int.SIZE_BYTES, ::packedInt32Cell, ::PackedInt32Array)

internal fun readPackedInt64Map(self: GDExtensionConstVariantPtr?): Map<String, PackedInt64Array>? =
    readPackedIntegerMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY, Long.SIZE_BYTES, { it }, ::PackedInt64Array)

internal fun readNamedPackedByteMap(self: GDExtensionConstVariantPtr?): Map<StringName, PackedByteArray>? =
    readNamedPackedIntegerMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY, Byte.SIZE_BYTES,
        { value -> value.takeIf { it in 0L..255L }?.toUByte() }, ::PackedByteArray)

internal fun readNamedPackedInt32Map(self: GDExtensionConstVariantPtr?): Map<StringName, PackedInt32Array>? =
    readNamedPackedIntegerMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY, Int.SIZE_BYTES, ::packedInt32Cell, ::PackedInt32Array)

internal fun readNamedPackedInt64Map(self: GDExtensionConstVariantPtr?): Map<StringName, PackedInt64Array>? =
    readNamedPackedIntegerMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY, Long.SIZE_BYTES, { it }, ::PackedInt64Array)

internal fun readPackedStringMap(self: GDExtensionConstVariantPtr?): Map<String, PackedStringArray>? =
    readPackedStringMapWithKeys(self, GDEXTENSION_VARIANT_TYPE_STRING,
        { readBoundedString(it, MAX_PACKED_MAP_KEY_POINTS) }, ::readStringGroupKey)

internal fun readNamedPackedStringMap(self: GDExtensionConstVariantPtr?): Map<StringName, PackedStringArray>? {
    if (!matchesPackedMapType(self, GDEXTENSION_VARIANT_TYPE_STRING_NAME, GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY)) return null
    return readPackedStringMapWithKeys(self, GDEXTENSION_VARIANT_TYPE_STRING_NAME,
        ::readBoundedGroupName, ::readNameGroupKey)
}

/** Detached packed text rows, with shared cell and code-point budgets across all entries. */
private fun <Key : Any> readPackedStringMapWithKeys(
    self: GDExtensionConstVariantPtr?, keyType: GDExtensionVariantType,
    readKeyText: (GDExtensionConstVariantPtr) -> String?, decodeKey: (CValue) -> Key?,
): Map<Key, PackedStringArray>? {
    if (!boundedRowMap(self)) return null
    val budget = PackedStringMapBudget()
    return readDictionaryValues(self, keyType, decodeKey, readKeyText) { packed ->
        if (variantTypeOf(packed) != GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY) return@readDictionaryValues null
        walkIndexedWith(packed) { cell ->
            readBoundedString(cell, MAX_PACKED_STRING_MAP_CELL_POINTS)?.takeIf(budget::accept)
        }?.let(::PackedStringArray)
    }
}

private fun <Packed, Element> readPackedFloatMap(
    self: GDExtensionConstVariantPtr?, type: GDExtensionVariantType, elementBytes: Int,
    convert: (Double) -> Element?, pack: (List<Element>) -> Packed,
): Map<String, Packed>? =
    readPackedFloatMapWithKeys(self, type, elementBytes, convert, pack, GDEXTENSION_VARIANT_TYPE_STRING,
        { readBoundedString(it, MAX_PACKED_MAP_KEY_POINTS) }, ::readStringGroupKey)

private fun <Packed, Element> readNamedPackedFloatMap(
    self: GDExtensionConstVariantPtr?, type: GDExtensionVariantType, elementBytes: Int,
    convert: (Double) -> Element?, pack: (List<Element>) -> Packed,
): Map<StringName, Packed>? {
    if (!matchesPackedMapType(self, GDEXTENSION_VARIANT_TYPE_STRING_NAME, type)) return null
    return readPackedFloatMapWithKeys(self, type, elementBytes, convert, pack, GDEXTENSION_VARIANT_TYPE_STRING_NAME,
        ::readBoundedGroupName, ::readNameGroupKey)
}

private fun <Key : Any, Packed, Element> readPackedFloatMapWithKeys(
    self: GDExtensionConstVariantPtr?, type: GDExtensionVariantType, elementBytes: Int,
    convert: (Double) -> Element?, pack: (List<Element>) -> Packed,
    keyType: GDExtensionVariantType, readKeyText: (GDExtensionConstVariantPtr) -> String?, decodeKey: (CValue) -> Key?,
): Map<Key, Packed>? {
    if (!boundedRowMap(self)) return null
    var remaining = MAX_PACKED_CONTAINER_BYTES / elementBytes
    return readDictionaryValues(self, keyType, decodeKey, readKeyText) { packed ->
        if (variantTypeOf(packed) != type) return@readDictionaryValues null
        walkIndexedWith(packed) { cell ->
            if (remaining-- <= 0 || variantTypeOf(cell) != GDEXTENSION_VARIANT_TYPE_FLOAT) null
            else variantReadFloat(cell)?.let(convert)
        }?.let(pack)
    }
}

internal fun readNamedPackedFloat32Map(self: GDExtensionConstVariantPtr?): Map<StringName, PackedFloat32Array>? =
    readNamedPackedFloatMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY, PACKED_FLOAT32_CELL_BYTES,
        { value -> value.toFloat().takeIf(Float::isFinite) }, ::PackedFloat32Array)

internal fun readNamedPackedFloat64Map(self: GDExtensionConstVariantPtr?): Map<StringName, PackedFloat64Array>? =
    readNamedPackedFloatMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY, PACKED_FLOAT64_CELL_BYTES,
        { value -> value.takeIf(Double::isFinite) }, ::PackedFloat64Array)

internal fun readPackedFloat32Map(self: GDExtensionConstVariantPtr?): Map<String, PackedFloat32Array>? =
    readPackedFloatMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY, PACKED_FLOAT32_CELL_BYTES,
        { value -> value.toFloat().takeIf(Float::isFinite) }, ::PackedFloat32Array)

internal fun readPackedFloat64Map(self: GDExtensionConstVariantPtr?): Map<String, PackedFloat64Array>? =
    readPackedFloatMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY, PACKED_FLOAT64_CELL_BYTES,
        { value -> value.takeIf(Double::isFinite) }, ::PackedFloat64Array)

private fun <Packed, Value> readPackedMathMap(
    self: GDExtensionConstVariantPtr?, type: GDExtensionVariantType, kind: MathKind,
    decode: (DoubleArray) -> Value?, pack: (List<Value>) -> Packed,
): Map<String, Packed>? =
    readPackedMathMapWithKeys(self, type, kind, decode, pack, GDEXTENSION_VARIANT_TYPE_STRING,
        { readBoundedString(it, MAX_PACKED_MAP_KEY_POINTS) }, ::readStringGroupKey)

private fun <Packed, Value> readNamedPackedMathMap(
    self: GDExtensionConstVariantPtr?, type: GDExtensionVariantType, kind: MathKind,
    decode: (DoubleArray) -> Value?, pack: (List<Value>) -> Packed,
): Map<StringName, Packed>? =
    readPackedMathMapWithKeys(self, type, kind, decode, pack, GDEXTENSION_VARIANT_TYPE_STRING_NAME,
        ::readBoundedGroupName, ::readNameGroupKey)

private fun <Key : Any, Packed, Value> readPackedMathMapWithKeys(
    self: GDExtensionConstVariantPtr?, type: GDExtensionVariantType, kind: MathKind,
    decode: (DoubleArray) -> Value?, pack: (List<Value>) -> Packed,
    keyType: GDExtensionVariantType, readKeyText: (GDExtensionConstVariantPtr) -> String?, decodeKey: (CValue) -> Key?,
): Map<Key, Packed>? {
    if (!boundedRowMap(self)) return null
    var remaining = MAX_PACKED_MATH_MAP_VALUES
    return readDictionaryValues(self, keyType, decodeKey, readKeyText) { packed ->
        if (variantTypeOf(packed) != type) return@readDictionaryValues null
        walkIndexedWith(packed) { element ->
            if (remaining-- <= 0) null else readMath(element, kind)?.let(decode)
        }?.let(pack)
    }
}

private fun <Packed, Value> readPathPackedMathMap(
    self: GDExtensionConstVariantPtr?, type: GDExtensionVariantType, kind: MathKind,
    decode: (DoubleArray) -> Value?, pack: (List<Value>) -> Packed,
): Map<NodePath, Packed>? {
    val keyType = GDEXTENSION_VARIANT_TYPE_NODE_PATH
    if (!matchesPackedMapType(self, keyType, type)) return null
    return readPackedMathMapWithKeys(self, type, kind, decode, pack, keyType, ::readBoundedGroupName, ::readPathGroupKey)
}

internal fun readPathResourceMap(
    self: GDExtensionConstVariantPtr?, className: String, nullable: Boolean,
): Map<NodePath, Long>? =
    readResourceMap(self, className, nullable, GDEXTENSION_VARIANT_TYPE_NODE_PATH, ::readPathGroupKey)

internal fun readNamedResourceMap(
    self: GDExtensionConstVariantPtr?, className: String, nullable: Boolean,
): Map<StringName, Long>? =
    readResourceMap(self, className, nullable, GDEXTENSION_VARIANT_TYPE_STRING_NAME, ::readNameGroupKey)

internal fun readTextResourceMap(
    self: GDExtensionConstVariantPtr?, className: String, nullable: Boolean,
): Map<String, Long>? =
    readResourceMap(self, className, nullable, RESOURCE_TEXT_KEY.builtin, RESOURCE_TEXT_KEY.decode)

private fun <Key : Any> readResourceMap(
    self: GDExtensionConstVariantPtr?, className: String, nullable: Boolean, keyType: GDExtensionVariantType,
    decodeKey: (CValue) -> Key?,
): Map<Key, Long>? {
    val valueType = GDEXTENSION_VARIANT_TYPE_OBJECT
    if (self == null || !matchesPackedMapType(self, keyType, valueType) || !boundedRowMap(self)) return null
    if (dictionaryBuiltin(self, "get_typed_value_builtin") == valueType.toLong()) {
        val declared = objectClassMetadata(self, valueType.toLong(), "value_")?.first ?: return null
        if (declared != className && !classIsParent(declared, className)) {
            KotlinScriptType.count("container_fail")
            return null
        }
    }
    return readDictionaryValues(self, keyType, decodeKey, ::readBoundedGroupName) { value ->
        readResourceReference(value, className, nullable)
    }
}

private fun readResourceReference(value: GDExtensionConstVariantPtr, className: String, nullable: Boolean): Long? =
    when (variantTypeOf(value)) {
        GDEXTENSION_VARIANT_TYPE_NIL -> if (nullable) 0L else null
        GDEXTENSION_VARIANT_TYPE_OBJECT -> {
            val id = Gd.variantGetObjectInstanceId?.invoke(value)?.toLong()
            if (id == null) null
            else if (nullable && id == 0L) 0L
            else liveObjectId(value)?.takeIf { NodeAccess.isClassOf(it, className) }
        }
        else -> null
    }

internal fun <Key, T : RefCounted> resourceMapReferences(
    entries: Map<Key, Long>, wrap: (Long) -> T,
): Map<Key, T>? =
    OwnedContainers.mapOfEntries(entries.mapValues { (_, id) -> if (id == 0L) return null else wrap(id) })

internal fun <Key, T : RefCounted> nullableResourceMapReferences(
    entries: Map<Key, Long>, wrap: (Long) -> T,
): Map<Key, T?> =
    OwnedContainers.mapOfEntries(entries.mapValues { (_, id) -> if (id == 0L) null else wrap(id) })

private fun readPathGroupKey(value: CValue): NodePath? = ((value as? CValue.Prop)?.value as? NodePathValue)?.value

internal fun readPathPackedVector3Map(self: GDExtensionConstVariantPtr?): Map<NodePath, PackedVector3Array>? =
    readPathPackedMathMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, MathKind.VECTOR3,
        { Vector3(it[0], it[1], it[2]).takeIf(Vector3::isFinitePackedPoint) }, ::PackedVector3Array)

internal fun readPathPackedVector2Map(self: GDExtensionConstVariantPtr?): Map<NodePath, PackedVector2Array>? =
    readPathPackedMathMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, MathKind.VECTOR2,
        { Vector2(it[0], it[1]).takeIf(Vector2::isFinitePackedPoint) }, ::PackedVector2Array)

internal fun readPathPackedColorMap(self: GDExtensionConstVariantPtr?): Map<NodePath, PackedColorArray>? =
    readPathPackedMathMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY, MathKind.COLOR,
        { it.toColor().takeIf(Color::isFinitePackedColor) }, ::PackedColorArray)

internal fun readNamedPackedVector2Map(self: GDExtensionConstVariantPtr?): Map<StringName, PackedVector2Array>? =
    readNamedPackedMathMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, MathKind.VECTOR2,
        { Vector2(it[0], it[1]).takeIf(Vector2::isFinitePackedPoint) }, ::PackedVector2Array)

internal fun readNamedPackedVector3Map(self: GDExtensionConstVariantPtr?): Map<StringName, PackedVector3Array>? =
    readNamedPackedMathMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, MathKind.VECTOR3,
        { Vector3(it[0], it[1], it[2]).takeIf(Vector3::isFinitePackedPoint) }, ::PackedVector3Array)

internal fun readNamedPackedVector4Map(self: GDExtensionConstVariantPtr?): Map<StringName, PackedVector4Array>? =
    readNamedPackedMathMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY, MathKind.VECTOR4,
        { Vector4(it[0], it[1], it[2], it[3]).takeIf(Vector4::isFinitePackedPoint) }, ::PackedVector4Array)

internal fun readNamedPackedColorMap(self: GDExtensionConstVariantPtr?): Map<StringName, PackedColorArray>? =
    readNamedPackedMathMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY, MathKind.COLOR,
        { it.toColor().takeIf(Color::isFinitePackedColor) }, ::PackedColorArray)

internal fun readPackedVector2Map(self: GDExtensionConstVariantPtr?): Map<String, PackedVector2Array>? =
    readPackedMathMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, MathKind.VECTOR2,
        { Vector2(it[0], it[1]).takeIf(Vector2::isFinitePackedPoint) }, ::PackedVector2Array)

internal fun readPackedVector3Map(self: GDExtensionConstVariantPtr?): Map<String, PackedVector3Array>? =
    readPackedMathMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, MathKind.VECTOR3,
        { Vector3(it[0], it[1], it[2]).takeIf(Vector3::isFinitePackedPoint) }, ::PackedVector3Array)

private fun <Packed, Value> readPackedGroups(
    self: GDExtensionConstVariantPtr?,
    type: GDExtensionVariantType,
    decode: (GDExtensionConstVariantPtr?) -> Value?,
    pack: (List<Value>) -> Packed,
    valueLimit: Int = MAX_PACKED_MATH_MAP_VALUES,
): Map<String, List<Packed>>? =
    readPackedGroupsWithKeys(self, type, decode, pack, valueLimit, GDEXTENSION_VARIANT_TYPE_STRING,
        { readBoundedString(it, MAX_PACKED_MAP_KEY_POINTS) }, ::readStringGroupKey)

private fun <K : Any, Packed, Value> readPackedGroupsWithKeys(
    self: GDExtensionConstVariantPtr?, type: GDExtensionVariantType,
    decode: (GDExtensionConstVariantPtr?) -> Value?, pack: (List<Value>) -> Packed, valueLimit: Int,
    keyType: GDExtensionVariantType, readKeyText: (GDExtensionConstVariantPtr) -> String?, decodeKey: (CValue) -> K?,
    checkGroupBuiltin: Boolean = false,
): Map<K, List<Packed>>? {
    if (!boundedRowMap(self)) return null
    var rowsRemaining = MAX_VALUE_ROW_SIZE
    var valuesRemaining = valueLimit
    return readDictionaryValues(self, keyType, decodeKey, readKeyText) { group ->
        if (variantTypeOf(group) != GDEXTENSION_VARIANT_TYPE_ARRAY) return@readDictionaryValues null
        if (checkGroupBuiltin) {
            val builtin = typedArrayElementBuiltin(group)
            if (builtin != GDEXTENSION_VARIANT_TYPE_NIL.toLong() && builtin != type.toLong()) return@readDictionaryValues null
        }
        walkIndexedWith(group) { row ->
            if (rowsRemaining-- <= 0 || variantTypeOf(row) != type) return@walkIndexedWith null
            walkIndexedWith(row) { cell ->
                if (valuesRemaining-- <= 0) null else decode(cell)
            }?.let(pack)
        }
    }
}

private fun <Packed, Value> readPackedMathGroups(
    self: GDExtensionConstVariantPtr?,
    type: GDExtensionVariantType,
    kind: MathKind,
    decode: (DoubleArray) -> Value?,
    pack: (List<Value>) -> Packed,
): Map<String, List<Packed>>? =
    readPackedGroups(self, type, { cell -> readMath(cell, kind)?.let(decode) }, pack)

internal fun readPackedFloat32Groups(self: GDExtensionConstVariantPtr?): Map<String, List<PackedFloat32Array>>? =
    readPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY,
        { cell -> variantReadFloat(cell)?.toFloat()?.takeIf(Float::isFinite) }, ::PackedFloat32Array)

internal fun readPackedFloat64Groups(self: GDExtensionConstVariantPtr?): Map<String, List<PackedFloat64Array>>? =
    readPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY,
        { cell -> variantReadFloat(cell)?.takeIf(Double::isFinite) }, ::PackedFloat64Array)

internal fun readPackedInt32Groups(self: GDExtensionConstVariantPtr?): Map<String, List<PackedInt32Array>>? =
    readPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY,
        { cell -> variantReadInt(cell)?.takeIf { it in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong() }?.toInt() },
        ::PackedInt32Array)

internal fun readPackedInt64Groups(self: GDExtensionConstVariantPtr?): Map<String, List<PackedInt64Array>>? =
    readPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY, ::variantReadInt, ::PackedInt64Array)

internal fun readPackedStringGroups(self: GDExtensionConstVariantPtr?): Map<String, List<PackedStringArray>>? {
    val budget = PackedStringMapBudget()
    return readPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY,
        { cell -> cell?.let { readBoundedString(it, MAX_PACKED_STRING_MAP_CELL_POINTS) }?.takeIf(budget::accept) },
        ::PackedStringArray)
}

internal fun readPackedByteGroups(self: GDExtensionConstVariantPtr?): Map<String, List<PackedByteArray>>? =
    readPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY,
        { cell -> variantReadInt(cell)?.takeIf { it in 0L..255L }?.toUByte() },
        ::PackedByteArray, valueLimit = MAX_PACKED_CONTAINER_BYTES)

private fun <Packed, Value> readNamedPackedGroups(
    self: GDExtensionConstVariantPtr?, type: GDExtensionVariantType,
    decode: (GDExtensionConstVariantPtr?) -> Value?, pack: (List<Value>) -> Packed,
    valueLimit: Int = MAX_PACKED_MATH_MAP_VALUES,
): Map<StringName, List<Packed>>? =
    readPackedGroupsWithKeys(self, type, decode, pack, valueLimit, GDEXTENSION_VARIANT_TYPE_STRING_NAME,
        ::readBoundedGroupName, ::readNameGroupKey)

internal fun readNamedPackedVector3Groups(self: GDExtensionConstVariantPtr?): Map<StringName, List<PackedVector3Array>>? =
    readNamedPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY,
        { readMath(it, MathKind.VECTOR3)?.let { point ->
            Vector3(point[0], point[1], point[2]).takeIf(Vector3::isFinitePackedPoint)
        } }, ::PackedVector3Array)

internal fun readNamedPackedByteGroups(self: GDExtensionConstVariantPtr?): Map<StringName, List<PackedByteArray>>? =
    readNamedPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY,
        { variantReadInt(it)?.takeIf { value -> value in 0L..255L }?.toUByte() }, ::PackedByteArray, MAX_PACKED_CONTAINER_BYTES)

internal fun readPathPackedInt32Groups(self: GDExtensionConstVariantPtr?): Map<NodePath, List<PackedInt32Array>>? {
    val keyType = GDEXTENSION_VARIANT_TYPE_NODE_PATH
    if (!matchesPackedMapType(self, keyType, GDEXTENSION_VARIANT_TYPE_ARRAY)) return null
    return readPackedGroupsWithKeys(self, GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY,
        { variantReadInt(it)?.let(::packedInt32Cell) }, ::PackedInt32Array, MAX_PACKED_MATH_MAP_VALUES,
        keyType, ::readBoundedGroupName, ::readPathGroupKey, checkGroupBuiltin = true)
}

internal fun readNamedPackedInt32Groups(self: GDExtensionConstVariantPtr?): Map<StringName, List<PackedInt32Array>>? =
    readNamedPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY,
        { variantReadInt(it)?.takeIf { value -> value in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong() }?.toInt() }, ::PackedInt32Array, MAX_PACKED_MATH_MAP_VALUES)

internal fun readNamedPackedInt64Groups(self: GDExtensionConstVariantPtr?): Map<StringName, List<PackedInt64Array>>? =
    readNamedPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY,
        ::variantReadInt, ::PackedInt64Array, MAX_PACKED_MATH_MAP_VALUES)

internal fun readNamedPackedFloat32Groups(self: GDExtensionConstVariantPtr?): Map<StringName, List<PackedFloat32Array>>? =
    readNamedPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY,
        { variantReadFloat(it)?.toFloat()?.takeIf(Float::isFinite) }, ::PackedFloat32Array)

internal fun readNamedPackedFloat64Groups(self: GDExtensionConstVariantPtr?): Map<StringName, List<PackedFloat64Array>>? =
    readNamedPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY,
        { variantReadFloat(it)?.takeIf(Double::isFinite) }, ::PackedFloat64Array)

internal fun readNamedPackedVector2Groups(self: GDExtensionConstVariantPtr?): Map<StringName, List<PackedVector2Array>>? =
    readNamedPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY,
        { readMath(it, MathKind.VECTOR2)?.let { v -> Vector2(v[0], v[1]).takeIf(Vector2::isFinitePackedPoint) } }, ::PackedVector2Array)

internal fun readNamedPackedVector4Groups(self: GDExtensionConstVariantPtr?): Map<StringName, List<PackedVector4Array>>? =
    readNamedPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY,
        { readMath(it, MathKind.VECTOR4)?.let { v -> Vector4(v[0], v[1], v[2], v[3]).takeIf(Vector4::isFinitePackedPoint) } }, ::PackedVector4Array)

internal fun readNamedPackedColorGroups(self: GDExtensionConstVariantPtr?): Map<StringName, List<PackedColorArray>>? =
    readNamedPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY,
        { readMath(it, MathKind.COLOR)?.toColor()?.takeIf(Color::isFinitePackedColor) }, ::PackedColorArray)

internal fun readNamedPackedStringGroups(self: GDExtensionConstVariantPtr?): Map<StringName, List<PackedStringArray>>? {
    val budget = PackedStringMapBudget()
    return readNamedPackedGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY,
        { cell -> cell?.let { readBoundedString(it, MAX_PACKED_STRING_MAP_CELL_POINTS) }?.takeIf(budget::accept) }, ::PackedStringArray)
}

internal fun readPackedVector3Groups(self: GDExtensionConstVariantPtr?): Map<String, List<PackedVector3Array>>? =
    readPackedMathGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY, MathKind.VECTOR3,
        { Vector3(it[0], it[1], it[2]).takeIf(Vector3::isFinitePackedPoint) }, ::PackedVector3Array)

internal fun readPackedVector2Groups(self: GDExtensionConstVariantPtr?): Map<String, List<PackedVector2Array>>? =
    readPackedMathGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, MathKind.VECTOR2,
        { Vector2(it[0], it[1]).takeIf(Vector2::isFinitePackedPoint) }, ::PackedVector2Array)

internal fun readPackedVector4Groups(self: GDExtensionConstVariantPtr?): Map<String, List<PackedVector4Array>>? =
    readPackedMathGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY, MathKind.VECTOR4,
        { Vector4(it[0], it[1], it[2], it[3]).takeIf(Vector4::isFinitePackedPoint) }, ::PackedVector4Array)

internal fun readPackedColorGroups(self: GDExtensionConstVariantPtr?): Map<String, List<PackedColorArray>>? =
    readPackedMathGroups(self, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY, MathKind.COLOR,
        { it.toColor().takeIf(Color::isFinitePackedColor) }, ::PackedColorArray)

internal fun readPackedVector4Map(self: GDExtensionConstVariantPtr?): Map<String, PackedVector4Array>? =
    readPackedMathMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY, MathKind.VECTOR4,
        { Vector4(it[0], it[1], it[2], it[3]).takeIf(Vector4::isFinitePackedPoint) }, ::PackedVector4Array)

internal fun readPackedColorMap(self: GDExtensionConstVariantPtr?): Map<String, PackedColorArray>? =
    readPackedMathMap(self, GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY, MathKind.COLOR,
        { it.toColor().takeIf(Color::isFinitePackedColor) }, ::PackedColorArray)

private class PackedByteSnapshot {
    private var remaining = MAX_PACKED_CONTAINER_BYTES

    fun read(value: GDExtensionConstVariantPtr): PackedByteArray? {
        if (variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY) return null
        return walkIndexedWith(value) { cell ->
            if (remaining-- <= 0 || variantTypeOf(cell) != GDEXTENSION_VARIANT_TYPE_INT) null
            else variantReadInt(cell)?.takeIf { it in 0L..255L }?.toUByte()
        }?.let(::PackedByteArray)
    }
}

internal fun readEditorWorkspaceState(value: GDExtensionConstVariantPtr?): godot.scripting.EditorWorkspaceState? {
    val root = readWorkspaceValue(value, godot.scripting.EditorWorkspaceBudget(), 0) as? godot.scripting.EditorWorkspaceValue.Table
        ?: return null
    return godot.scripting.EditorWorkspaceState.copyOf(root.values)
}

private fun readWorkspaceValue(
    value: GDExtensionConstVariantPtr?, budget: godot.scripting.EditorWorkspaceBudget, depth: Int,
): godot.scripting.EditorWorkspaceValue? {
    if (value == null || !budget.take(depth)) return null
    return when (val type = variantTypeOf(value)) {
        GDEXTENSION_VARIANT_TYPE_NIL -> godot.scripting.EditorWorkspaceValue.Nil
        GDEXTENSION_VARIANT_TYPE_BOOL -> variantReadBoolean(value)?.let { godot.scripting.EditorWorkspaceValue.Flag(it) }
        GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(value)?.let { godot.scripting.EditorWorkspaceValue.Integer(it) }
        GDEXTENSION_VARIANT_TYPE_FLOAT -> variantReadFloat(value)?.takeIf(Double::isFinite)
            ?.let { godot.scripting.EditorWorkspaceValue.Decimal(it) }
        GDEXTENSION_VARIANT_TYPE_STRING -> variantText(value)?.takeIf { godot.scripting.validWorkspaceText(it) }
            ?.let { godot.scripting.EditorWorkspaceValue.Text(it) }
        GDEXTENSION_VARIANT_TYPE_STRING_NAME -> variantText(value)?.takeIf { godot.scripting.validWorkspaceText(it) }
            ?.let { godot.scripting.EditorWorkspaceValue.Name(StringName(it)) }
        GDEXTENSION_VARIANT_TYPE_NODE_PATH -> variantText(value)?.takeIf { godot.scripting.validWorkspaceText(it) }
            ?.let { godot.scripting.EditorWorkspaceValue.Path(NodePath(it)) }
        GDEXTENSION_VARIANT_TYPE_ARRAY -> {
            if (typedArrayElementBuiltin(value) != GDEXTENSION_VARIANT_TYPE_NIL.toLong()) return null
            var index = 0
            walkIndexedWith(value) {
                if (index++ == godot.scripting.MAX_WORKSPACE_STATE_WIDTH) null else readWorkspaceValue(it, budget, depth + 1)
            }?.let { godot.scripting.EditorWorkspaceValue.Sequence(it) }
        }
        GDEXTENSION_VARIANT_TYPE_DICTIONARY -> {
            if (!boundedRowMap(value) ||
                dictionaryBuiltin(value, "get_typed_key_builtin") != GDEXTENSION_VARIANT_TYPE_STRING_NAME.toLong() ||
                dictionaryBuiltin(value, "get_typed_value_builtin") != GDEXTENSION_VARIANT_TYPE_NIL.toLong()
            ) return null
            readDictionaryValues(value, GDEXTENSION_VARIANT_TYPE_STRING_NAME, { key ->
                readNameGroupKey(key)?.takeIf { godot.scripting.validWorkspaceKey(it) }
            }) { readWorkspaceValue(it, budget, depth + 1) }?.let { godot.scripting.EditorWorkspaceValue.Table(it) }
        }
        else -> type?.let { MathKind.of(it) }?.let { kind ->
            readMath(value, kind)?.let { godot.scripting.workspaceMathValue(kind, it) }
        }
    }
}

internal fun readEditorImportValues(self: GDExtensionConstVariantPtr?): godot.scripting.EditorImportValues? {
    if (!boundedRowMap(self)) return null
    val values = readDictionaryValues(self, GDEXTENSION_VARIANT_TYPE_STRING_NAME, { key ->
        readNameGroupKey(key)?.takeIf { validImportOptionName(it.text) }
    }) { value ->
        val decoded = when (val type = variantTypeOf(value)) {
            GDEXTENSION_VARIANT_TYPE_BOOL -> variantReadBoolean(value)?.let { CValue.Flag(it) }
            GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(value)?.let { CValue.Number(it) }
            GDEXTENSION_VARIANT_TYPE_FLOAT -> variantReadFloat(value)?.let { CValue.Decimal(it) }
            GDEXTENSION_VARIANT_TYPE_STRING -> variantText(value)?.let { CValue.Text(it) }
            GDEXTENSION_VARIANT_TYPE_STRING_NAME -> variantText(value)?.let { CValue.Name(it) }
            else -> type?.let { MathKind.of(it) }?.let { readMathPropValue(value, it) }?.let { CValue.Prop(it) }
        }
        decoded?.let(::editorImportValue)
    } ?: return null
    return godot.scripting.EditorImportValues(values)
}

/**
 * P5-193 — `EditorSceneFormatImporter._import_scene`'s option Dictionary as a [godot.scripting.SceneImportOptions]
 * deep copy. The walk is the bounded nested read the generated engine-API answers already use
 * ([ContainerNesting.allowing], at most [MAX_CONTAINER_NESTING] levels), applied to this one declared parameter type; the copy then
 * keeps the measured scalar values, bounded string-keyed dictionaries and the typed editor import math values. The top-level nodes/root_script may hold a Script. Copy its Resource path without retaining
 * the Script. An Array, another object, an unsupported math value, a non-text key or a walk failure refuses the whole argument
 * (`container_fail`). No other parameter type reads nested containers: this reader is reached only through the
 * `SceneImportOptions` spelling.
 */
internal fun readSceneImportOptions(self: GDExtensionConstVariantPtr?): godot.scripting.SceneImportOptions? {
    if (self == null || variantTypeOf(self) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return null
    val pairs = ContainerNesting.allowing { readDictionary(self) }
    val entries = pairs?.map { (key, value) -> ((key as? CValue.Text)?.value ?: return refusedOptions()) to value }
        ?: return refusedOptions()
    return sceneOptionsFrom(entries, topLevel = true) ?: refusedOptions()
}

private fun refusedOptions(): godot.scripting.SceneImportOptions? {
    KotlinScriptType.count("container_fail")
    return null
}

private fun sceneOptionsFrom(
    entries: List<Pair<String, CValue>>, topLevel: Boolean = false,
): godot.scripting.SceneImportOptions? {
    val out = LinkedHashMap<String, Any?>()
    for ((key, value) in entries) {
        out[key] = when (value) {
            is CValue.Number -> value.value
            is CValue.Decimal -> value.value
            is CValue.Flag -> value.value
            is CValue.Text -> value.value
            is CValue.Nil -> null
            is CValue.Prop -> (editorImportValue(value) as? godot.scripting.EditorImportValue.Math)?.value ?: return null
            is CValue.Entries -> sceneOptionsFrom(value.entries) ?: return null
            is CValue.Instance -> {
                if (!topLevel || key != "nodes/root_script" || !NodeAccess.isClassOf(value.value, "Script")) return null
                val path = NodeAccess.callGenerated(value.value, "Resource", "get_path", 201670096L, 0, emptyList())
                    as? SArg.Text ?: return null
                godot.scripting.SceneImportOptions.RootScript(path.value)
            }
            else -> return null
        }
    }
    return godot.scripting.SceneImportOptions(out)
}

internal fun readMultiplayerRpcPayload(source: GDExtensionConstVariantPtr?): MultiplayerRpcPayload? =
    readDetachedMessage(source)?.let(::MultiplayerRpcPayload)

internal fun readEditorDebuggerPayload(source: GDExtensionConstVariantPtr?): godot.scripting.EditorDebuggerPayload? =
    readDetachedMessage(source)?.let(::editorDebuggerPayload)

internal fun readCameraFeedFormatParameters(source: GDExtensionConstVariantPtr?): godot.scripting.CameraFeedFormatParameters? {
    if (source == null || variantTypeOf(source) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return null
    val dictionary = DetachedMessageReader().read(source, 0) as? RpcValue.Dictionary ?: return null
    return godot.scripting.CameraFeedFormatParameters(dictionary.entries.mapValues { detachedPayloadValue(it.value) })
}

private fun readDetachedMessage(source: GDExtensionConstVariantPtr?): List<RpcValue>? {
    if (source == null || variantTypeOf(source) != GDEXTENSION_VARIANT_TYPE_ARRAY) return null
    return (DetachedMessageReader().read(source, 0) as? RpcValue.Array)?.values
}

private fun editorDebuggerPayload(values: List<RpcValue>): godot.scripting.EditorDebuggerPayload =
    godot.scripting.EditorDebuggerPayload(values.map(::detachedPayloadValue))

private fun detachedPayloadValue(value: RpcValue): Any? = when (value) {
    RpcValue.Nil -> null
    is RpcValue.Flag -> value.value
    is RpcValue.Integer -> value.value
    is RpcValue.Number -> value.value
    is RpcValue.Text -> value.value
    is RpcValue.Bytes -> value.value
    is RpcValue.Int32s -> value.value
    is RpcValue.Array -> value.values.map(::detachedPayloadValue)
    is RpcValue.Dictionary -> value.entries.mapValues { detachedPayloadValue(it.value) }
}

/** Detach bounded nested state from an untyped AnimationMixer Dictionary key. */
internal fun readAnimationKeyDictionary(source: GDExtensionConstVariantPtr?): Map<String, Any?>? {
    if (source == null || variantTypeOf(source) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return null
    val dictionary = DetachedMessageReader(requireUntypedContainers = true).read(source, 0) as? RpcValue.Dictionary
        ?: return null
    if (dictionary.entries.values.none { it is RpcValue.Array || it is RpcValue.Dictionary }) return null
    return dictionary.entries.mapValues { detachedPayloadValue(it.value) }
}

private class DetachedMessageReader(private val requireUntypedContainers: Boolean = false) {
    private var remainingValues = 4096
    private var remainingPackedBytes = 65536
    private var remainingTextUnits = 65536

    fun read(source: GDExtensionConstVariantPtr, depth: Int): RpcValue? {
        if (depth > MAX_CONTAINER_NESTING || remainingValues-- <= 0) return null
        return when (variantTypeOf(source)) {
            GDEXTENSION_VARIANT_TYPE_NIL -> RpcValue.Nil
            GDEXTENSION_VARIANT_TYPE_BOOL -> variantReadBoolean(source)?.let { RpcValue.Flag(it) }
            GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(source)?.let { RpcValue.Integer(it) }
            GDEXTENSION_VARIANT_TYPE_FLOAT -> memScoped {
                val decode = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_FLOAT) ?: return@memScoped null
                val number = alloc<DoubleVar>()
                decode.invoke(number.ptr, source)
                number.value.takeIf { it.isFinite() }?.let { RpcValue.Number(it) }
            }
            GDEXTENSION_VARIANT_TYPE_STRING -> text(source)?.let { RpcValue.Text(it) }
            GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY -> readPackedIntegers(source, 1, 0L..255L)
                ?.let { RpcValue.Bytes(PackedByteArray(it.map(Long::toUByte))) }
            GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY -> readPackedIntegers(
                source, 4, Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong(),
            )?.let { RpcValue.Int32s(PackedInt32Array(it.map(Long::toInt))) }
            GDEXTENSION_VARIANT_TYPE_ARRAY -> {
                if (!fits(source, remainingValues) || !allowedContainer(source)) return null
                walkIndexedWith(source) { read(it, depth + 1) }?.let { RpcValue.Array(it) }
            }
            GDEXTENSION_VARIANT_TYPE_DICTIONARY -> {
                if (!fits(source, remainingValues) || !allowedContainer(source)) return null
                readDictionaryValues(source, GDEXTENSION_VARIANT_TYPE_STRING, { (it as? CValue.Text)?.value },
                    readKeyText = ::text) { read(it, depth + 1) }?.let { RpcValue.Dictionary(it) }
            }
            else -> null
        }
    }

    private fun allowedContainer(source: GDExtensionConstVariantPtr): Boolean {
        if (!requireUntypedContainers) return true
        return memScoped {
            val flag = callNoArgs(this, source, "is_typed") ?: return@memScoped false
            try {
                variantReadBoolean(flag.pointer) == false
            } finally {
                flag.destroy()
            }
        }
    }

    private fun text(source: GDExtensionConstVariantPtr): String? {
        val value = readBoundedString(source, 4096) ?: return null
        if (value.length > remainingTextUnits) return null
        remainingTextUnits -= value.length
        return value
    }

    private fun readPackedIntegers(source: GDExtensionConstVariantPtr, width: Int, range: LongRange): List<Long>? {
        if (!fits(source, remainingPackedBytes / width)) return null
        return walkIndexedWith(source) { cell ->
            if (remainingPackedBytes < width || variantTypeOf(cell) != GDEXTENSION_VARIANT_TYPE_INT) null
            else {
                remainingPackedBytes -= width
                variantReadInt(cell)?.takeIf { it in range }
            }
        }
    }

    private fun fits(source: GDExtensionConstVariantPtr, remaining: Int): Boolean = memScoped {
        val length = callNoArgs(this, source, "size") ?: return@memScoped false
        try {
            val count = variantReadInt(length.pointer)
            count != null && count in 0L..remaining.toLong()
        } finally {
            length.destroy()
        }
    }
}

/** Read glTF node JSON with an eight-level limit and at most 4096 values across the snapshot. */
internal fun readGltfNodeJson(source: GDExtensionConstVariantPtr?): GltfNodeJson? {
    if (source == null || variantTypeOf(source) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return null
    val value = GltfJsonReader().read(source, 0)
    if (value is GltfJsonValue.Object) return value.value
    KotlinScriptType.count("container_fail")
    return null
}

private class GltfJsonReader {
    private var remaining = 4096

    fun read(source: GDExtensionConstVariantPtr, depth: Int): GltfJsonValue? {
        if (depth > MAX_CONTAINER_NESTING || remaining == 0) return null
        remaining--
        return when (variantTypeOf(source)) {
            GDEXTENSION_VARIANT_TYPE_NIL -> GltfJsonValue.Nil
            GDEXTENSION_VARIANT_TYPE_STRING -> variantText(source)?.let { GltfJsonValue.Text(it) }
            GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(source)?.let { GltfJsonValue.Integer(it) }
            GDEXTENSION_VARIANT_TYPE_FLOAT -> readNumber(source)?.let { GltfJsonValue.Number(it) }
            GDEXTENSION_VARIANT_TYPE_BOOL -> variantReadBoolean(source)?.let { GltfJsonValue.Flag(it) }
            GDEXTENSION_VARIANT_TYPE_ARRAY -> walkIndexedWith(source) { read(it, depth + 1) }
                ?.let { GltfJsonValue.Array(it) }
            GDEXTENSION_VARIANT_TYPE_DICTIONARY -> readObject(source, depth)
            else -> null
        }
    }

    private fun readNumber(source: GDExtensionConstVariantPtr): Double? = memScoped {
        val fromVariant = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_FLOAT) ?: return null
        val out = alloc<DoubleVar>()
        fromVariant.invoke(out.ptr, source)
        out.value.takeIf { it.isFinite() }
    }

    private fun readObject(source: GDExtensionConstVariantPtr, depth: Int): GltfJsonValue.Object? {
        val size = memScoped {
            val value = callNoArgs(this, source, "size") ?: return@memScoped null
            try {
                variantReadInt(value.pointer)
            } finally {
                value.destroy()
            }
        } ?: return null
        if (size !in 0L..remaining.toLong()) return null
        val fields = readDictionaryValues(source, GDEXTENSION_VARIANT_TYPE_STRING, { (it as? CValue.Text)?.value }) {
            read(it, depth + 1)
        } ?: return null
        return GltfJsonValue.Object(GltfNodeJson(fields))
    }
}

/** Replace the extras object in one write, after the complete detached result has been built. */
internal fun writeGltfNodeExport(
    source: GDExtensionConstVariantPtr?, json: GltfNodeJson, edits: Map<String, GltfJsonValue>,
): Boolean {
    if (edits.isEmpty()) return true
    if (source == null || variantTypeOf(source) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return false
    val previous = json["extras"]
    val extras = when (previous) {
        null -> edits
        is GltfJsonValue.Object -> previous.value.fields + edits
        else -> return false
    }
    val writer = GltfJsonWriter()
    val replacement = writer.encodeObject(extras, 1) ?: return false
    return writeGltfExportField(source, "extras", replacement)
}

internal fun readGltfDocumentExtras(stateId: Long): GltfNodeJson? =
    withGltfDocumentJson(stateId, ::readGltfExtrasField)

internal fun writeGltfDocumentExtras(stateId: Long, edits: Map<String, GltfJsonValue>): Boolean {
    if (edits.isEmpty()) return true
    return withGltfDocumentJson(stateId) { json ->
        val writable = memScoped {
            val flag = callNoArgs(this, json, "is_read_only") ?: return@memScoped false
            try { variantReadBoolean(flag.pointer) == false } finally { flag.destroy() }
        }
        if (!writable) return@withGltfDocumentJson false
        val current = readGltfExtrasField(json) ?: return@withGltfDocumentJson false
        val snapshot = GltfNodeJson(mapOf("extras" to GltfJsonValue.Object(current)))
        writeGltfNodeExport(json, snapshot, edits)
    } == true
}

/** GLTFState.get_json returns a Dictionary sharing the state backing storage. */
private fun <T> withGltfDocumentJson(stateId: Long, read: (GDExtensionConstVariantPtr) -> T?): T? =
    withObjectMethodResult(stateId, "GLTFState", "get_json") { json ->
        if (variantTypeOf(json) == GDEXTENSION_VARIANT_TYPE_DICTIONARY) read(json) else null
    }

private fun <T> withObjectMethodResult(
    id: Long, type: String, method: String, read: (GDExtensionConstVariantPtr) -> T?,
): T? = memScoped {
    if (!NodeAccess.isClassOf(id, type)) return null
    val objectSlot = CValue.Instance(id).build(this) ?: return null
    try {
        val result = callNoArgs(this, objectSlot.pointer, method) ?: return null
        try {
            read(result.pointer)
        } finally {
            result.destroy()
        }
    } finally {
        objectSlot.destroy()
    }
}

internal fun readProjectedObstructions2D(id: Long): List<NavigationProjectedObstruction2D>? =
    readProjectedObstructions(id, "NavigationMeshSourceGeometryData2D", 2) { fields, flat, carve ->
        if (fields.size != 3) return@readProjectedObstructions null
        val points = (flat.indices step 2).map { index -> Vector2(flat[index], flat[index + 1]) }
        if (!validProjectedObstruction(points)) return@readProjectedObstructions null
        NavigationProjectedObstruction2D(PackedVector2Array(points), carve)
    }

internal fun readProjectedObstructions3D(id: Long): List<NavigationProjectedObstruction3D>? =
    readProjectedObstructions(id, "NavigationMeshSourceGeometryData3D", 3) { fields, flat, carve ->
        if (fields.size != 5) return@readProjectedObstructions null
        val elevation = fields["elevation"] as? Double ?: return@readProjectedObstructions null
        val height = fields["height"] as? Double ?: return@readProjectedObstructions null
        val points = (flat.indices step 3).map { index -> Vector3(flat[index], flat[index + 1], flat[index + 2]) }
        NavigationProjectedObstruction3D(PackedVector3Array(points), elevation, height, carve)
            .takeIf(NavigationProjectedObstruction3D::validForProjection)
    }

private fun <T> readProjectedObstructions(
    id: Long,
    owner: String,
    dimensions: Int,
    read: (Map<String, Any>, List<Double>, Boolean) -> T?,
): List<T>? = withObjectMethodResult(id, owner, "get_projected_obstructions") { result ->
    if (variantTypeOf(result) != GDEXTENSION_VARIANT_TYPE_ARRAY) return@withObjectMethodResult null
    var remaining = MAX_PROJECTED_POINTS * dimensions
    var rows = 0
    walkIndexedWith(result) { row ->
        if (++rows > MAX_PROJECTED_OBSTRUCTIONS || variantTypeOf(row) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) {
            return@walkIndexedWith null
        }
        val fields = readDictionaryWith<Any>(row) { value ->
            when (variantTypeOf(value)) {
                GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(value)
                GDEXTENSION_VARIANT_TYPE_BOOL -> variantReadBoolean(value)
                GDEXTENSION_VARIANT_TYPE_FLOAT -> variantReadFloat(value)
                GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY -> walkIndexedWith(value) { cell ->
                    if (remaining-- <= 0 || variantTypeOf(cell) != GDEXTENSION_VARIANT_TYPE_FLOAT) null
                    else variantReadFloat(cell)
                }
                else -> null
            }
        } ?: return@walkIndexedWith null
        if (fields["version"] != 1L) return@walkIndexedWith null
        val carve = fields["carve"] as? Boolean ?: return@walkIndexedWith null
        val flat = fields["vertices"] as? List<*> ?: return@walkIndexedWith null
        if (flat.size < 3 * dimensions || flat.size % dimensions != 0) return@walkIndexedWith null
        read(fields, flat.map { it as? Double ?: return@walkIndexedWith null }, carve)
    }
}

private fun readGltfExtrasField(json: GDExtensionConstVariantPtr): GltfNodeJson? = memScoped {
    val getKeyed = Gd.variantGetKeyed ?: return null
    val key = CValue.Text("extras").build(this) ?: return null
    val result = VariantSlot.uninitialized(this)
    val valid = alloc<UByteVar>()
    valid.value = 0.toUByte()
    try {
        getKeyed.invoke(json, key.pointer, result.pointer, valid.ptr)
        if (valid.value == 0.toUByte()) GltfNodeJson(emptyMap()) else readGltfNodeJson(result.pointer)
    } finally {
        result.destroy()
        key.destroy()
    }
}

/** Mutate the original Dictionary through a temporary reference after the replacement Variant is built. */
internal fun writeGltfExportField(source: GDExtensionConstVariantPtr?, key: String, replacement: CValue): Boolean {
    if (source == null || variantTypeOf(source) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return false
    val copy = Gd.variantNewCopy ?: return false
    return memScoped {
        val existing = VariantSlot.uninitialized(this)
        copy.invoke(existing.pointer, source)
        try {
            val staged = replacement.build(this) ?: return@memScoped false
            try {
                dictAssign(existing, key, staged)
            } finally {
                staged.destroy()
            }
        } finally {
            existing.destroy()
        }
    }
}

/** The optional preview proxy supplies its own writable untyped Dictionary for this call. */
internal fun readPreviewMetadata(source: GDExtensionConstVariantPtr?): Map<String, String>? {
    if (source == null || variantTypeOf(source) != GDEXTENSION_VARIANT_TYPE_DICTIONARY) return null
    val (readOnly, typed, size) = memScoped {
        fun <T> readMember(name: String, read: (GDExtensionConstVariantPtr) -> T?): T? {
            val result = callNoArgs(this, source, name) ?: return null
            return try { read(result.pointer) } finally { result.destroy() }
        }
        Triple(readMember("is_read_only", ::variantReadBoolean), readMember("is_typed", ::variantReadBoolean),
            readMember("size", ::variantReadInt))
    }
    if (readOnly != false || typed != false || size == null || size !in 0L..PREVIEW_METADATA_MAX_FIELDS.toLong()) return null
    val fields = readDictionaryValues(source, GDEXTENSION_VARIANT_TYPE_STRING, { (it as? CValue.Text)?.value },
        readKeyText = { readBoundedString(it, PREVIEW_METADATA_MAX_NAME_POINTS) },
    ) { readBoundedString(it, PREVIEW_METADATA_MAX_VALUE_BYTES) } ?: return null
    return fields.takeIf(::validPreviewMetadata)
}

private fun readBoundedString(value: GDExtensionConstVariantPtr, maxPoints: Int): String? = memScoped {
    if (variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_STRING) return null
    val size = callNoArgs(this, value, "length") ?: return null
    val points = try { variantReadInt(size.pointer) } finally { size.destroy() }
    if (points == null || points !in 0L..maxPoints.toLong()) return null
    variantText(value)
}

/** Validate and build the whole detached output before assigning once through an owned alias of the Dictionary. */
internal fun writePreviewMetadata(
    source: GDExtensionConstVariantPtr?, initial: Map<String, String>, output: Map<String, String>,
): Boolean {
    if (output == initial) return true
    if (source == null || !validPreviewMetadata(output) || readPreviewMetadata(source) != initial) return false
    val copy = Gd.variantNewCopy ?: return false
    val call = Gd.variantCall ?: return false
    return memScoped {
        val staged = CValue.Entries(output.map { (key, value) -> key to CValue.Text(value) }).build(this) ?: return false
        try {
            val alias = VariantSlot.uninitialized(this)
            copy.invoke(alias.pointer, source)
            try {
                val arguments = allocArray<GDExtensionConstVariantPtrVar>(1)
                arguments[0] = staged.pointer
                val result = VariantSlot.uninitialized(this)
                val error = alloc<GDExtensionCallError>()
                error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
                call.invoke(alias.pointer, cachedStringName("assign").address, arguments, 1, result.pointer, error.ptr)
                result.destroy()
                error.error == GDEXTENSION_CALL_OK
            } finally {
                alias.destroy()
            }
        } finally {
            staged.destroy()
        }
    }
}

private class GltfJsonWriter {
    private var remaining = 4096

    fun encodeObject(fields: Map<String, GltfJsonValue>, depth: Int): CValue.Entries? {
        if (fields.size > remaining) return null
        return CValue.Entries(fields.map { (key, value) -> key to (encode(value, depth + 1) ?: return null) })
    }

    private fun encode(value: GltfJsonValue, depth: Int): CValue? {
        if (depth > MAX_CONTAINER_NESTING || remaining-- == 0) return null
        return when (value) {
            GltfJsonValue.Nil -> CValue.Nil
            is GltfJsonValue.Text -> CValue.Text(value.value)
            is GltfJsonValue.Integer -> CValue.Number(value.value)
            is GltfJsonValue.Number -> CValue.Decimal(value.value.takeIf { it.isFinite() } ?: return null)
            is GltfJsonValue.Flag -> CValue.Flag(value.value)
            is GltfJsonValue.Object -> encodeObject(value.value.fields, depth)
            is GltfJsonValue.Array -> CValue.Items(value.values.map { encode(it, depth + 1) ?: return null })
        }
    }
}

/** The synthetic CameraFeed descriptor wire shape follows the stock Linux/Android format dictionaries. */
internal fun cameraFeedFormatItems(value: CameraFeedFormats): List<CValue.Entries>? {
    if (value.formats.size > MAX_VALUE_ROW_SIZE) return null
    return value.formats.map { format ->
        if (format.width <= 0 || format.height <= 0 || format.format.isBlank() ||
            format.format.length > 64 || '\u0000' in format.format
        ) return null
        val numerator = format.frameNumerator
        val denominator = format.frameDenominator
        val hasRate = numerator != null || denominator != null
        if (hasRate && (numerator == null || numerator <= 0 || denominator == null || denominator <= 0)) return null
        CValue.Entries(buildList {
            add("width" to CValue.Number(format.width.toLong()))
            add("height" to CValue.Number(format.height.toLong()))
            add("format" to CValue.Text(format.format))
            if (numerator != null && denominator != null) {
                add("frame_numerator" to CValue.Number(numerator.toLong()))
                add("frame_denominator" to CValue.Number(denominator.toLong()))
            }
        })
    }
}

/** Match AudioStream::get_parameter_list: PropertyInfo plus an exact default value in each dictionary. */
internal fun audioStreamParameterItems(value: AudioStreamParameters): List<CValue.Entries>? {
    val parameters = value.parameters
    if (parameters.size > 64) return null
    val names = HashSet<String>()
    return parameters.map { parameter ->
        val name = parameter.name
        if (name.length !in 1..64 || name.first() in '0'..'9' ||
            name.any { it != '_' && it !in 'a'..'z' && it !in 'A'..'Z' && it !in '0'..'9' } || !names.add(name)
        ) return null
        val (type, default) = when (val item = parameter.default) {
            is Default.Toggle -> GDEXTENSION_VARIANT_TYPE_BOOL to CValue.Flag(item.value)
            is Default.Integer -> GDEXTENSION_VARIANT_TYPE_INT to CValue.Number(item.value)
            is Default.Decimal -> GDEXTENSION_VARIANT_TYPE_FLOAT to
                CValue.Decimal(item.value.takeIf { it.isFinite() } ?: return null)
            is Default.Text -> GDEXTENSION_VARIANT_TYPE_STRING to
                CValue.Text(item.value.takeIf { it.length <= 4096 } ?: return null)
        }
        val hint = parameter.enumChoices?.let { choices ->
            val index = (parameter.default as? Default.Integer)?.value ?: return null
            val labels = choices.labels
            if (labels.size !in 1..32 || index !in 0L until labels.size.toLong()) return null
            val distinct = HashSet<String>()
            for (label in labels) {
                if (label.length !in 1..64 || label != label.trim() || !distinct.add(label) ||
                    label.any { it < ' ' || it in '\u007f'..'\u009f' || it == ',' || it == ':' }
                ) return null
            }
            labels.joinToString(",")
        }
        CValue.Entries(buildList {
            add("name" to CValue.Text(name))
            add("type" to CValue.Number(type.toLong()))
            add("usage" to CValue.Number(PROPERTY_USAGE_DEFAULT.toLong()))
            add("default_value" to default)
            if (hint != null) {
                add("hint" to CValue.Number(godot.api.PropertyHint.ENUM.value))
                add("hint_string" to CValue.Text(hint))
            }
        })
    }
}

private fun isTypedEditorMenu(value: GDExtensionConstVariantPtr, size: Long): Boolean =
    variantTypeOf(value) == GDEXTENSION_VARIANT_TYPE_DICTIONARY && dictionaryBuiltin(value, "size") == size &&
        dictionaryBuiltin(value, "get_typed_key_builtin") == GDEXTENSION_VARIANT_TYPE_STRING_NAME.toLong() &&
        dictionaryBuiltin(value, "get_typed_value_builtin") == GDEXTENSION_VARIANT_TYPE_NIL.toLong()

/** Read one field after checking the editor's native OptionsData dictionary. */
private fun <T> readEditorMenuField(
    value: GDExtensionConstVariantPtr, field: String, decode: (GDExtensionConstVariantPtr) -> T?,
): T? {
    return memScoped {
        val getKeyed = Gd.variantGetKeyed ?: return null
        val key = CValue.Name(field).build(this) ?: return null
        val result = VariantSlot.uninitialized(this)
        val valid = alloc<UByteVar>()
        try {
            getKeyed.invoke(value, key.pointer, result.pointer, valid.ptr)
            if (valid.value == 0.toUByte()) null else decode(result.pointer)
        } finally {
            result.destroy()
            key.destroy()
        }
    }
}

internal fun readFileSystemMenuContext(value: GDExtensionConstVariantPtr?): godot.scripting.FileSystemMenuContext? {
    if (value == null || !isTypedEditorMenu(value, 1L)) return null
    return readEditorMenuField(value, "selected_files") { packedStringRow(it)?.let { paths -> godot.scripting.FileSystemMenuContext(paths) } }
}

internal fun readSceneTreeMenuContext(value: GDExtensionConstVariantPtr?): godot.scripting.SceneTreeMenuContext? {
    if (value == null || !godot.api.Thread.isMainThread() || !godot.api.Engine.isEditorHint() ||
        !isTypedEditorMenu(value, 1L)
    ) return null
    val rootId = godot.api.EditorInterface.getEditedSceneRoot()?.instanceId ?: 0L
    val ids = readEditorMenuField(value, "selected_nodes") { array ->
        val objectType = GDEXTENSION_VARIANT_TYPE_OBJECT.toLong()
        if (variantTypeOf(array) != GDEXTENSION_VARIANT_TYPE_ARRAY || typedArrayElementBuiltin(array) != objectType ||
            objectClassMetadata(array, objectType) != ("Node" to 0L)
        ) return@readEditorMenuField null
        walkIndexedWith(array) { item ->
            when (variantTypeOf(item)) {
                GDEXTENSION_VARIANT_TYPE_OBJECT -> Gd.variantGetObjectInstanceId?.invoke(item)?.toLong()
                GDEXTENSION_VARIANT_TYPE_NIL -> 0L
                else -> null
            }
        }
    } ?: return null
    return godot.scripting.SceneTreeMenuContext(rootId, ids)
}

internal fun readScriptCodeMenuContext(value: GDExtensionConstVariantPtr?): godot.scripting.ScriptCodeMenuContext? {
    if (value == null || !isTypedEditorMenu(value, 2L)) return null
    val path = readEditorMenuField(value, "file_path") {
        variantText(it)?.takeIf { text -> variantTypeOf(it) == GDEXTENSION_VARIANT_TYPE_STRING && text.isNotEmpty() }
    } ?: return null
    val codeId = readEditorMenuField(value, "code_edit") {
        if (variantTypeOf(it) != GDEXTENSION_VARIANT_TYPE_OBJECT) return@readEditorMenuField null
        Gd.variantGetObjectInstanceId?.invoke(it)?.toLong()?.takeIf { id ->
            !NodeAccess.isAlive(id) || NodeAccess.isClassOf(id, "CodeEdit")
        }
    } ?: return null
    return godot.scripting.ScriptCodeMenuContext(path, codeId)
}

internal fun readEditorPathMenuContext(value: GDExtensionConstVariantPtr?): godot.scripting.EditorPathMenuContext? {
    if (value == null || !godot.api.Thread.isMainThread() || !godot.api.Engine.isEditorHint()) return null
    fun text(field: String): String? = readEditorMenuField(value, field) {
        if (variantTypeOf(it) == GDEXTENSION_VARIANT_TYPE_STRING) variantText(it) else null
    }
    if (isTypedEditorMenu(value, 1L)) {
        return text("selected_scene")?.let { godot.scripting.EditorPathMenuContext.SceneTab(it) }
    }
    if (!isTypedEditorMenu(value, 2L)) return null
    val directory = text("base_directory")
    if (directory != null) {
        if (!directory.startsWith("res://") || '\u0000' in directory) return null
        val prefix = readEditorMenuField(value, "needs_prefix", ::variantReadBoolean) ?: return null
        return godot.scripting.EditorPathMenuContext.FileCreation(directory, prefix)
    }
    val path = text("path") ?: return null
    val resource = readEditorMenuField(value, "selected_resource") {
        when (variantTypeOf(it)) {
            GDEXTENSION_VARIANT_TYPE_NIL -> 0L
            GDEXTENSION_VARIANT_TYPE_OBJECT -> Gd.variantGetObjectInstanceId?.invoke(it)?.toLong()?.takeIf { id ->
                id == 0L || NodeAccess.isClassOf(id, "Resource")
            }
            else -> null
        }
    } ?: return null
    return godot.scripting.EditorPathMenuContext.ScriptDocument(path, resource)
}

internal fun readEditorObjectMenuContext(value: GDExtensionConstVariantPtr?): godot.scripting.EditorObjectMenuContext? {
    if (value == null || !godot.api.Thread.isMainThread() || !godot.api.Engine.isEditorHint()) return null
    fun instance(field: GDExtensionConstVariantPtr): Long? = when (variantTypeOf(field)) {
        GDEXTENSION_VARIANT_TYPE_OBJECT -> Gd.variantGetObjectInstanceId?.invoke(field)?.toLong()
        GDEXTENSION_VARIANT_TYPE_NIL -> 0L
        else -> null
    }
    if (isTypedEditorMenu(value, 2L)) {
        val position = readEditorMenuField(value, "mouse_position") {
            readMath(it, MathKind.VECTOR2)?.takeIf { coordinates -> coordinates.all(Double::isFinite) }?.toVector2()
        } ?: return null
        val hits = readEditorMenuField(value, "hovered_nodes") { array ->
            val objectType = GDEXTENSION_VARIANT_TYPE_OBJECT.toLong()
            // Beta3 builds TypedArray<CanvasItem *> with the Object builtin and no class/script tag.
            if (variantTypeOf(array) != GDEXTENSION_VARIANT_TYPE_ARRAY || typedArrayElementBuiltin(array) != objectType ||
                objectClassMetadata(array, objectType) != ("" to 0L)
            ) return@readEditorMenuField null
            walkIndexedWith(array) { item ->
                instance(item)?.takeIf { id -> !NodeAccess.isAlive(id) || NodeAccess.isClassOf(id, "CanvasItem") }
            }
        } ?: return null
        val rootId = godot.api.EditorInterface.getEditedSceneRoot()?.instanceId ?: 0L
        return godot.scripting.EditorObjectMenuContext.Canvas(position, rootId, hits)
    }
    if (!isTypedEditorMenu(value, 3L)) return null
    val name = readEditorMenuField(value, "property_name") {
        if (variantTypeOf(it) == GDEXTENSION_VARIANT_TYPE_STRING_NAME) variantText(it) else null
    }?.takeIf { it.isNotEmpty() } ?: return null
    val row = readEditorMenuField(value, "property", ::instance) ?: return null
    if (NodeAccess.isAlive(row) && !NodeAccess.isClassOf(row, "EditorProperty")) return null
    val target = readEditorMenuField(value, "object", ::instance) ?: return null
    return godot.scripting.EditorObjectMenuContext.InspectorProperty(StringName(name), row, target)
}

internal fun packedStringRow(element: GDExtensionConstVariantPtr): List<String>? {
    if (variantTypeOf(element) != GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY) return null
    val items = memScoped { walkIndexed(this, element) } ?: return null
    return items.map { (it as? CValue.Text)?.value ?: return null }
}

/**
 * P5-95 — [walkIndexed] for an element kind the [CValue] snapshot cannot carry (a `Callable`, whose copy has a
 * lifetime, or a `Signal`): each element's live Variant is handed to [read] while it is still in the walk's slot, and
 * a null answer refuses the whole array (`container_fail`), as every element rule does.
 */
internal fun <T> walkIndexedWith(self: GDExtensionConstVariantPtr?, read: (GDExtensionConstVariantPtr) -> T?): List<T>? = memScoped {
    val getIndexed = Gd.variantGetIndexed ?: return null
    val element = VariantSlot.raw(this)
    val valid = alloc<UByteVar>()
    val oob = alloc<UByteVar>()
    val out = ArrayList<T>()
    while (true) {
        valid.value = 0.toUByte()
        oob.value = 0.toUByte()
        getIndexed.invoke(self, out.size.toLong(), element.pointer, valid.ptr, oob.ptr)
        element.markConstructed()
        val ended = oob.value != 0.toUByte() || valid.value == 0.toUByte()
        val value = if (ended) null else read(element.pointer)
        element.destroy()
        if (ended) return out
        if (value == null) {
            KotlinScriptType.count("container_fail")
            return null
        }
        out.add(value)
    }
    @Suppress("UNREACHABLE_CODE")
    null
}

/** P5-95 — [readDictionary] with the same per-value reader as [walkIndexedWith]; keys are text, as for every map. */
internal fun <T> readDictionaryWith(self: GDExtensionConstVariantPtr?, read: (GDExtensionConstVariantPtr) -> T?): Map<String, T>? =
    readDictionaryValues(self, null, { (it as? CValue.Text)?.value }, read = read)

/** The exact value records returned by AStarGrid2D.get_point_data_in_region. */
internal fun readAStarGridPoints(
    value: GDExtensionConstVariantPtr, region: godot.scripting.Rect2i, count: Int,
): List<godot.scripting.AStarGridPointSnapshot>? {
    if (variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_ARRAY ||
        typedArrayElementBuiltin(value) != GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong()
    ) return null

    var index = 0
    val points = walkIndexedWith(value) { row ->
        if (index >= count || !boundedRowMap(row)) return@walkIndexedWith null
        val fields = readDictionaryValues(row, GDEXTENSION_VARIANT_TYPE_STRING, ::readStringGroupKey) { field ->
            when (variantTypeOf(field)) {
                GDEXTENSION_VARIANT_TYPE_VECTOR2I -> readMath(field, MathKind.VECTOR2I)?.let {
                    CValue.Prop(Vector2iValue(Vector2i(it[0].toInt(), it[1].toInt())))
                }
                GDEXTENSION_VARIANT_TYPE_VECTOR2 -> readMath(field, MathKind.VECTOR2)?.let {
                    CValue.Prop(Vector2Value(Vector2(it[0], it[1])))
                }
                GDEXTENSION_VARIANT_TYPE_BOOL -> variantReadBoolean(field)?.let { CValue.Flag(it) }
                GDEXTENSION_VARIANT_TYPE_FLOAT -> variantReadFloat(field)?.let { CValue.Decimal(it) }
                else -> null
            }
        } ?: return@walkIndexedWith null
        if (fields.size != 4) return@walkIndexedWith null
        val id = ((fields["id"] as? CValue.Prop)?.value as? Vector2iValue)?.value ?: return@walkIndexedWith null
        val position = ((fields["position"] as? CValue.Prop)?.value as? Vector2Value)?.value ?: return@walkIndexedWith null
        val solid = (fields["solid"] as? CValue.Flag)?.value ?: return@walkIndexedWith null
        val weight = (fields["weight_scale"] as? CValue.Decimal)?.value ?: return@walkIndexedWith null
        val expectedX = region.position.x + index % region.size.x
        val expectedY = region.position.y + index / region.size.x
        if (id.x != expectedX || id.y != expectedY ||
            !position.x.isFinite() || !position.y.isFinite() || !weight.isFinite() || weight < 0.0
        ) return@walkIndexedWith null
        index++
        godot.scripting.AStarGridPointSnapshot(id, position, solid, weight)
    } ?: return null
    return points.takeIf { index == count }
}

internal fun readGraphConnections(value: GDExtensionConstVariantPtr): List<godot.scripting.GraphConnection>? {
    if (variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_ARRAY ||
        typedArrayElementBuiltin(value) != GDEXTENSION_VARIANT_TYPE_DICTIONARY.toLong()
    ) return null
    return walkIndexedWith(value, ::readGraphConnectionRow)
}

/** The nearest-connection getter returns a native empty Dictionary on a miss. */
internal fun readGraphConnectionHit(value: GDExtensionConstVariantPtr): List<godot.scripting.GraphConnection>? {
    val fields = graphConnectionFields(value) ?: return null
    if (fields.isEmpty()) return emptyList()
    return graphConnectionFromFields(fields)?.let(::listOf)
}

private fun readGraphConnectionRow(value: GDExtensionConstVariantPtr): godot.scripting.GraphConnection? =
    graphConnectionFields(value)?.let(::graphConnectionFromFields)

private fun graphConnectionFields(value: GDExtensionConstVariantPtr): Map<String, CValue>? {
    if (!boundedRowMap(value)) return null
    return readDictionaryValues(value, GDEXTENSION_VARIANT_TYPE_STRING, ::readStringGroupKey) { field ->
        when (variantTypeOf(field)) {
            GDEXTENSION_VARIANT_TYPE_STRING_NAME -> variantText(field)?.let { CValue.Name(it) }
            GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(field)?.let { CValue.Number(it) }
            GDEXTENSION_VARIANT_TYPE_BOOL -> variantReadBoolean(field)?.let { CValue.Flag(it) }
            else -> null
        }
    }
}

private fun graphConnectionFromFields(fields: Map<String, CValue>): godot.scripting.GraphConnection? {
    if (fields.size != 5) return null
    val from = (fields["from_node"] as? CValue.Name)?.value ?: return null
    val to = (fields["to_node"] as? CValue.Name)?.value ?: return null
    val fromPort = (fields["from_port"] as? CValue.Number)?.value ?: return null
    val toPort = (fields["to_port"] as? CValue.Number)?.value ?: return null
    val keepAlive = (fields["keep_alive"] as? CValue.Flag)?.value ?: return null
    if (fromPort !in 0L..Int.MAX_VALUE.toLong() || toPort !in 0L..Int.MAX_VALUE.toLong()) return null
    return godot.scripting.GraphConnection(StringName(from), fromPort, StringName(to), toPort, keepAlive)
}

/** ShapeCast publishes an untyped array of dictionaries. The object field is only checked, never retained. */
internal fun <V : Any> readShapeCastRows(
    value: GDExtensionConstVariantPtr, count: Int, kind: MathKind, vector: (PropValue) -> V?,
): List<godot.scripting.ShapeCastContact<V>>? {
    if (variantTypeOf(value) != GDEXTENSION_VARIANT_TYPE_ARRAY ||
        typedArrayElementBuiltin(value) != GDEXTENSION_VARIANT_TYPE_NIL.toLong()
    ) return null
    var index = 0
    val rows = walkIndexedWith(value) { row ->
        if (index >= count || !boundedRowMap(row)) return@walkIndexedWith null
        val fields = readDictionaryValues<String, CValue>(row, GDEXTENSION_VARIANT_TYPE_STRING, ::readStringGroupKey) { field ->
            when (variantTypeOf(field)) {
                GDEXTENSION_VARIANT_TYPE_VECTOR2, GDEXTENSION_VARIANT_TYPE_VECTOR3 -> {
                    val actual = if (variantTypeOf(field) == GDEXTENSION_VARIANT_TYPE_VECTOR2) MathKind.VECTOR2 else MathKind.VECTOR3
                    if (actual != kind) null else readMath(field, actual)?.takeIf { it.all(Double::isFinite) }?.let {
                        if (actual == MathKind.VECTOR2) CValue.Prop(Vector2Value(Vector2(it[0], it[1])))
                        else CValue.Prop(Vector3Value(Vector3(it[0], it[1], it[2])))
                    }
                }
                GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(field)?.let { CValue.Number(it) }
                GDEXTENSION_VARIANT_TYPE_RID -> readRid(field)?.let { CValue.Prop(RidPropValue(it)) }
                GDEXTENSION_VARIANT_TYPE_OBJECT -> Gd.variantGetObjectInstanceId?.invoke(field)?.toLong()?.let { CValue.Instance(it) }
                GDEXTENSION_VARIANT_TYPE_NIL -> CValue.Nil
                else -> null
            }
        } ?: return@walkIndexedWith null
        if (fields.size != 7) return@walkIndexedWith null
        val point = (fields["point"] as? CValue.Prop)?.value?.let(vector) ?: return@walkIndexedWith null
        val normal = (fields["normal"] as? CValue.Prop)?.value?.let(vector) ?: return@walkIndexedWith null
        val velocity = (fields["linear_velocity"] as? CValue.Prop)?.value?.let(vector) ?: return@walkIndexedWith null
        val rid = ((fields["rid"] as? CValue.Prop)?.value as? RidPropValue)?.id ?: return@walkIndexedWith null
        val colliderId = (fields["collider_id"] as? CValue.Number)?.value ?: return@walkIndexedWith null
        val shape = (fields["shape"] as? CValue.Number)?.value ?: return@walkIndexedWith null
        val objectId = when (val collider = fields["collider"]) {
            is CValue.Instance -> collider.value
            CValue.Nil -> 0L
            else -> return@walkIndexedWith null
        }
        if (rid == 0L || shape !in 0L..Int.MAX_VALUE.toLong() || (objectId != 0L && objectId != colliderId))
            return@walkIndexedWith null
        index++
        godot.scripting.ShapeCastContact(point, normal, velocity, godot.scripting.PhysicsShapeHit(colliderId, godot.scripting.RID(rid), shape))
    } ?: return null
    return rows.takeIf { index == count }
}

private fun <K : Any, T> readDictionaryValues(
    self: GDExtensionConstVariantPtr?,
    exactKeyType: GDExtensionVariantType?,
    decodeKey: (CValue) -> K?,
    readKeyText: (GDExtensionConstVariantPtr) -> String? = { variantText(it) },
    read: (GDExtensionConstVariantPtr) -> T?,
): Map<K, T>? = memScoped {
    val getKeyed = Gd.variantGetKeyed ?: return null
    val keys = callNoArgs(this, self, "keys") ?: return null
    val walked = if (exactKeyType == null) {
        walkIndexed(this, keys.pointer)
    } else {
        walkIndexedWith(keys.pointer) { key ->
            if (variantTypeOf(key) != exactKeyType) null
            else when (exactKeyType) {
                GDEXTENSION_VARIANT_TYPE_STRING -> readKeyText(key)?.let { CValue.Text(it) }
                GDEXTENSION_VARIANT_TYPE_STRING_NAME -> readKeyText(key)?.let { CValue.Name(it) }
                GDEXTENSION_VARIANT_TYPE_NODE_PATH -> readKeyText(key)?.let { CValue.Prop(NodePathValue(NodePath(it))) }
                GDEXTENSION_VARIANT_TYPE_INT -> variantReadInt(key)?.let { CValue.Number(it) }
                else -> null
            }
        }
    }
    keys.destroy()
    if (walked == null) return null
    val value = VariantSlot.raw(this)
    val valid = alloc<UByteVar>()
    val out = LinkedHashMap<K, T>()
    for (key in walked) {
        val decoded = decodeKey(key)
        val keySlot = if (decoded != null) key.build(this) else null
        if (decoded == null || keySlot == null) {
            KotlinScriptType.count("container_fail")
            return null
        }
        valid.value = 0.toUByte()
        getKeyed.invoke(self, keySlot.pointer, value.pointer, valid.ptr)
        value.markConstructed()
        val held = if (valid.value != 0.toUByte()) read(value.pointer) else null
        value.destroy()
        keySlot.destroy()
        if (held == null) {
            KotlinScriptType.count("container_fail")
            return null
        }
        out[decoded] = held
    }
    out
}

/** Calls a zero-argument method on a Variant and hands back the constructed result slot (caller destroys it). */
internal fun callNoArgs(mem: MemScope, self: GDExtensionConstVariantPtr?, method: String): VariantSlot? {
    val call = Gd.variantCall ?: return null
    val name = cachedStringName(method)
    val result = VariantSlot.uninitialized(mem)
    val error = mem.alloc<GDExtensionCallError>()
    error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
    call.invoke(self, name.address, null, 0, result.pointer, error.ptr)
    if (error.error != GDEXTENSION_CALL_OK) {
        result.destroy()
        KotlinScriptType.count("container_fail")
        return null
    }
    return result
}

internal fun objectClassMetadata(value: GDExtensionConstVariantPtr?, builtin: Long, side: String = ""): Pair<String, Long>? = memScoped {
    if (builtin != GDEXTENSION_VARIANT_TYPE_OBJECT.toLong()) return@memScoped "" to 0L
    val script = callNoArgs(this, value, "get_typed_${side}script") ?: return@memScoped null
    val scriptId = try {
        when (variantTypeOf(script.pointer)) {
            GDEXTENSION_VARIANT_TYPE_NIL -> 0L
            GDEXTENSION_VARIANT_TYPE_OBJECT -> Gd.variantGetObjectInstanceId?.invoke(script.pointer)?.toLong()
            else -> null
        }
    } finally { script.destroy() }
    if (scriptId == null) return@memScoped null
    val name = callNoArgs(this, value, "get_typed_${side}class_name") ?: return@memScoped null
    try { variantText(name.pointer)?.let { it to scriptId } } finally { name.destroy() }
}

private fun dictionaryBuiltin(value: GDExtensionConstVariantPtr, method: String): Long? = memScoped {
    val slot = callNoArgs(this, value, method) ?: return@memScoped null
    try { variantReadInt(slot.pointer) } finally { slot.destroy() }
}

/** Preserve the engine's actual declared types. Script resources and RefCounted entries require an explicit owner. */
internal fun readFileDictionary(value: GDExtensionConstVariantPtr?): CValue.FileDictionary? {
    if (value == null) return null
    val keyBuiltin = dictionaryBuiltin(value, "get_typed_key_builtin") ?: return null
    val valueBuiltin = dictionaryBuiltin(value, "get_typed_value_builtin") ?: return null
    val objectType = GDEXTENSION_VARIANT_TYPE_OBJECT.toLong()
    val classes = if (keyBuiltin == objectType || valueBuiltin == objectType) {
        val (key, keyScript) = objectClassMetadata(value, keyBuiltin, "key_") ?: return null
        val (item, valueScript) = objectClassMetadata(value, valueBuiltin, "value_") ?: return null
        DictionaryClasses(key, item, keyScript, valueScript)
    } else DictionaryClasses.EMPTY
    val entries = readArrayKeyDictionary(value, ::readFileDictionaryKey) ?: return null
    return CValue.FileDictionary(entries, keyBuiltin, valueBuiltin, classes = classes)
}

internal class CompoundKeyReadBudget(
    private var remaining: Int = godot.scripting.MAX_ARRAY_KEY_ELEMENTS,
    val maxText: Int? = null,
    val allowBorrowedObjects: Boolean = false,
) {
    fun take(count: Int = 1): Boolean {
        if (count > remaining) return false
        remaining -= count
        return true
    }
}

internal fun readCompoundMath(slot: VariantSlot): CValue.Prop? {
    val kind = variantTypeOf(slot.pointer)?.let { MathKind.of(it) } ?: return null
    return readMathPropValue(slot.pointer, kind)?.let { CValue.Prop(it) }
}

internal fun readCompoundPacked(slot: VariantSlot, budget: CompoundKeyReadBudget, maxText: Int?): CValue.Items? = memScoped {
    val type = variantTypeOf(slot.pointer) ?: return@memScoped null
    if (type !in packedTypes) return@memScoped null
    walkIndexed(this, slot.pointer) { element ->
        if (!budget.take()) null
        else if (type == GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY)
            readArrayKeyText(element, GDEXTENSION_VARIANT_TYPE_STRING, maxText)
        else containerElement(element)
    }?.let { CValue.Items(it, packedType = type) }
}

private fun readArrayKeyText(slot: VariantSlot, type: GDExtensionVariantType, maxText: Int?): CValue? {
    val limit = maxText ?: return containerElement(slot)
    val text = variantText(slot.pointer, limit.toLong() * 4L)?.takeIf { it.length <= limit } ?: return null
    return if (type == GDEXTENSION_VARIANT_TYPE_STRING_NAME) CValue.Name(text) else CValue.Text(text)
}

/** Decode a bounded Array key while its exact typed engine argument is still in scope. */
internal fun readFileArrayKey(
    slot: VariantSlot,
    budget: CompoundKeyReadBudget = CompoundKeyReadBudget(),
    rootDepth: Int = 1,
    maxText: Int? = budget.maxText,
): CValue? {
    fun readArray(array: VariantSlot, depth: Int): CValue? = nested {
        if (depth > godot.scripting.MAX_ARRAY_KEY_DEPTH) return@nested null
        memScoped {
            val typeSlot = callNoArgs(this, array.pointer, "get_typed_builtin") ?: return@memScoped null
            val builtin = try { variantReadInt(typeSlot.pointer) } finally { typeSlot.destroy() }
                ?: return@memScoped null
            if (!godot.scripting.supportsArrayKeyElementType(godot.api.VariantType(builtin))) return@memScoped null
            val (className, scriptId) = objectClassMetadata(array.pointer, builtin) ?: return@memScoped null
            val items = walkIndexed(this, array.pointer) { child ->
                if (!budget.take()) return@walkIndexed null
                when (val type = variantTypeOf(child.pointer)) {
                    GDEXTENSION_VARIANT_TYPE_ARRAY -> readArray(child, depth + 1)
                    GDEXTENSION_VARIANT_TYPE_DICTIONARY -> readDictionaryVariantKey(child, budget, depth + 1)
                    in packedTypes -> readCompoundPacked(child, budget, maxText)
                    GDEXTENSION_VARIANT_TYPE_STRING -> readArrayKeyText(child, GDEXTENSION_VARIANT_TYPE_STRING, maxText)
                    GDEXTENSION_VARIANT_TYPE_STRING_NAME -> readArrayKeyText(child, GDEXTENSION_VARIANT_TYPE_STRING_NAME, maxText)
                    GDEXTENSION_VARIANT_TYPE_OBJECT -> readCompoundKeyObject(child, budget.allowBorrowedObjects)
                    GDEXTENSION_VARIANT_TYPE_NODE_PATH -> readCompoundNodePath(child)
                    GDEXTENSION_VARIANT_TYPE_SIGNAL -> readCompoundSignal(child)
                    GDEXTENSION_VARIANT_TYPE_CALLABLE -> readCompoundCallable(child)
                    GDEXTENSION_VARIANT_TYPE_NIL, GDEXTENSION_VARIANT_TYPE_BOOL, GDEXTENSION_VARIANT_TYPE_INT,
                    GDEXTENSION_VARIANT_TYPE_RID -> containerElement(child)
                    GDEXTENSION_VARIANT_TYPE_FLOAT ->
                        containerElement(child)?.takeIf { it is CValue.Decimal && !it.value.isNaN() }
                    else -> readCompoundMath(child)
                }
            } ?: return@memScoped null
            val containsDictionary = items.any { it is CValue.FileDictionary || it is CValue.Items && it.engineKeyHash != null }
            val hash = if (containsDictionary) array.compoundKeyHash() ?: return@memScoped null else null
            CValue.Items(items, elementBuiltin = builtin, elementClass = className, engineKeyHash = hash, elementScriptId = scriptId)
        }
    }

    return readArray(slot, rootDepth)
}

private fun readFileDictionaryKey(slot: VariantSlot): CValue? {
    when (variantTypeOf(slot.pointer)) {
        GDEXTENSION_VARIANT_TYPE_ARRAY -> return readFileArrayKey(slot)
        GDEXTENSION_VARIANT_TYPE_DICTIONARY -> return readDictionaryVariantKey(slot)
        else -> Unit
    }
    val value = containerElement(slot)
    return when (value) {
        CValue.Nil, is CValue.Instance, is CValue.Text, is CValue.Number, is CValue.Decimal, is CValue.Name, is CValue.Flag -> value
        is CValue.Items -> value.takeIf { it.packedType != null }
        is CValue.Prop -> value.takeIf { it.value is NodePathValue || it.value is MathPropValue || it.value is RidPropValue }
        else -> null
    }
}

/**
 * Every entry of a DICTIONARY Variant: its keys through the `keys()` builtin method, each value through
 * `variant_get_keyed`.
 *
 * Key order is the engine's own (`Dictionary` is a hash map), so a driver must compare entries as a set, not as
 * a sequence. The ordinary script and signal paths only accept text keys. Generated typed dictionary accessors
 * may also opt into numeric and Color keys without changing the ordinary map contract.
 */
internal fun readDictionary(
    self: GDExtensionConstVariantPtr?, allowValueKeys: Boolean = false,
): List<Pair<CValue, CValue>>? = memScoped {
    val getKeyed = Gd.variantGetKeyed ?: return null
    val keys = callNoArgs(this, self, "keys") ?: return null
    val walked = walkIndexed(this, keys.pointer)
    keys.destroy()
    if (walked == null) return null
    val value = VariantSlot.raw(this)
    val valid = alloc<UByteVar>()
    val out = ArrayList<Pair<CValue, CValue>>(walked.size)
    for (key in walked) {
        val isValueKey = key is CValue.Number || key is CValue.Decimal ||
            (key is CValue.Prop && (key.value as? MathPropValue)?.kind == MathKind.COLOR)
        if (key !is CValue.Text && !(allowValueKeys && isValueKey)) {
            KotlinScriptType.count("container_fail")
            return null
        }
        val keySlot = key.build(this)
        if (keySlot == null) {
            KotlinScriptType.count("container_fail")
            return null
        }
        valid.value = 0.toUByte()
        // One slot, one release per key: `variant_get_keyed` placement-constructs into it unconditionally
        // (core/extension/gdextension_interface.cpp:431-438), so the re-arm below is what keeps the second and
        // later values from being read as an already-released slot.
        getKeyed.invoke(self, keySlot.pointer, value.pointer, valid.ptr)
        value.markConstructed()
        val held = if (valid.value != 0.toUByte()) containerElement(value) else null
        value.destroy()
        keySlot.destroy()
        if (held == null) {
            KotlinScriptType.count("container_fail")
            return null
        }
        out.add(key to held)
    }
    out
}

/**
 * P5-303 — a Dictionary whose keys are not text, read for the one named property that needs it
 * (`Translation.messages`, whose storage form keys every entry by a `[context, msgid]` Array).
 *
 * The difference from [readDictionary] is the key handed to `variant_get_keyed`: this reads each key Variant the
 * engine's own `keys()` answers and looks the value up with **that original Variant**, not a rebuild from a
 * [CValue]. The rebuild loses the key's element types — `containerElement` folds STRING_NAME into [CValue.Text] —
 * and a rebuilt `Array[String]` does not match the engine's `Array[StringName]` key: `Variant::hash_compare` is
 * type-strict per element (`Array::recursive_equal`, array.cpp:154) and `StringLikeVariantComparator::compare`
 * equates STRING with STRING_NAME only at the top level, never inside an Array (variant.cpp:3437-3448). Keeping
 * the original key Variant makes the lookup exact whatever the key's shape.
 *
 * The Kotlin-facing key is still the [CValue] [containerElement] reads (an Array becomes a `List` of its text
 * elements), so the map a driver sees has `List<String>` keys it can look up with `listOf(...)`; only the internal
 * value lookup needs the engine's own key type. Bounded by the same [ContainerNesting] rule as any nested API
 * answer, and all-or-nothing: a key or value the walk cannot read refuses the whole dictionary.
 */
internal fun readArrayKeyDictionary(
    self: GDExtensionConstVariantPtr?,
    readKey: (VariantSlot) -> CValue? = ::containerElement,
    readValue: (VariantSlot) -> CValue? = ::containerElement,
): List<Pair<CValue, CValue>>? = memScoped {
    val getKeyed = Gd.variantGetKeyed ?: return null
    val getIndexed = Gd.variantGetIndexed ?: return null
    val keys = callNoArgs(this, self, "keys") ?: return null
    val keySlot = VariantSlot.raw(this)
    val value = VariantSlot.raw(this)
    val valid = alloc<UByteVar>()
    val oob = alloc<UByteVar>()
    val out = ArrayList<Pair<CValue, CValue>>()
    var index = 0L
    while (true) {
        valid.value = 0.toUByte()
        oob.value = 0.toUByte()
        getIndexed.invoke(keys.pointer, index, keySlot.pointer, valid.ptr, oob.ptr)
        keySlot.markConstructed()
        if (oob.value != 0.toUByte() || valid.value == 0.toUByte()) {
            keySlot.destroy()
            break
        }
        val key = readKey(keySlot)
        if (key == null) {
            keySlot.destroy()
            keys.destroy()
            KotlinScriptType.count("container_fail")
            return null
        }
        valid.value = 0.toUByte()
        getKeyed.invoke(self, keySlot.pointer, value.pointer, valid.ptr)
        value.markConstructed()
        val held = if (valid.value != 0.toUByte()) readValue(value) else null
        value.destroy()
        keySlot.destroy()
        if (held == null) {
            keys.destroy()
            KotlinScriptType.count("container_fail")
            return null
        }
        out.add(key to held)
        index++
    }
    keys.destroy()
    out
}

@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.FontFeatureOverrides
import godot.scripting.FontVariationCoordinates
import godot.scripting.FontVariationCoordinates.Coordinate
import godot.scripting.RID
import kotlinx.cinterop.*

/**
 * P2-7 — the engine's Packed arrays and `NodePath`, for generated engine calls.
 *
 * Both directions go through Variants the engine itself converts, so no Packed memory layout is assumed here:
 *  * **in** — the elements are written as an ordinary `Array` Variant (the container writer every List parameter
 *    already uses, math elements through the P2-1 codec) and `variant_construct(PACKED_X, [array])` builds the
 *    Packed array from it, which is the engine's own `PackedXArray(Array)` constructor;
 *  * **out** — a returned Packed array is walked with `variant_get_indexed` exactly like an `Array`
 *    ([walkIndexed]), each element read by the same rule a container element is.
 * Packed bytes also support contiguous reads and writes through the official index operators.
 * A `NodePath` crosses as its text: `variant_construct(NODE_PATH, [String])` in, `variant_stringify` out.
 */
internal val packedTypes = setOf(
    GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY,
    GDEXTENSION_VARIANT_TYPE_PACKED_INT64_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT32_ARRAY,
    GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY,
    GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR2_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR3_ARRAY,
    GDEXTENSION_VARIANT_TYPE_PACKED_COLOR_ARRAY, GDEXTENSION_VARIANT_TYPE_PACKED_VECTOR4_ARRAY,
)

/** One constructor call `T(source)`, into an empty [dest] slot. True only when the engine reports OK. */
private fun constructFrom(type: GDExtensionVariantType, dest: VariantSlot, source: GDExtensionConstVariantPtr): Boolean {
    val construct = Gd.variantConstruct ?: return false
    memScoped {
        val arguments = allocArray<GDExtensionConstVariantPtrVar>(1).also { it[0] = source }
        val error = alloc<GDExtensionCallError>()
        error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
        construct.invoke(type, dest.pointer, arguments, 1, error.ptr)
        dest.markConstructed()
        return error.error == GDEXTENSION_CALL_OK
    }
}

/** A Packed array Variant of [type] holding [items], or null (nothing left constructed) when an element cannot be written. */
internal fun buildPacked(mem: MemScope, type: GDExtensionVariantType, items: List<CValue>): VariantSlot? {
    if (type == GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY && items.size >= 256 &&
        items.all { it is CValue.Number && it.value in 0L..255L }) {
        val index = Gd.packedByteArrayIndex
        val getter = Gd.variantGetPtrInternalGetter?.invoke(type)
        if (index != null && getter != null) {
            // Use the ordinary constructor for an empty, unshared destination.
            val bytes = constructPacked(mem, type, emptyList()) ?: return null
            var filled = false
            try {
                val length = items.size
                if (!resizeBytes(bytes, length)) return null
                val packed = getter.invoke(bytes.pointer) ?: return null
                val data = index.invoke(packed, 0L) ?: return null
                // Borrow only until the next engine call. No layout assumptions about Vector.
                var offset = 0
                for (item in items) {
                    if (offset >= length || item !is CValue.Number || item.value !in 0L..255L) return null
                    data[offset++] = item.value.toUByte()
                }
                if (offset != length) return null
                filled = true
                return bytes
            } finally {
                if (!filled) bytes.destroy()
            }
        }
    }
    return constructPacked(mem, type, items)
}

private fun resizeBytes(bytes: VariantSlot, length: Int): Boolean = memScoped {
    val call = Gd.variantCall ?: return@memScoped false
    val resize = cachedStringName("resize")
    val size = CValue.Number(length.toLong()).build(this) ?: return@memScoped false
    try {
        val args = allocArray<GDExtensionConstVariantPtrVar>(1)
        args[0] = size.pointer
        val result = VariantSlot.uninitialized(this)
        val error = alloc<GDExtensionCallError>()
        error.error = GDEXTENSION_CALL_ERROR_INVALID_METHOD
        call.invoke(bytes.pointer, resize.address, args, 1, result.pointer, error.ptr)
        try {
            if (error.error != GDEXTENSION_CALL_OK || variantReadInt(result.pointer) != 0L) return@memScoped false
        } finally { result.destroy() }
        val actual = callNoArgs(this, bytes.pointer, "size") ?: return@memScoped false
        try { variantReadInt(actual.pointer) == length.toLong() } finally { actual.destroy() }
    } finally { size.destroy() }
}

private fun constructPacked(mem: MemScope, type: GDExtensionVariantType, items: List<CValue>): VariantSlot? {
    val array = CValue.Items(items).build(mem) ?: return null
    val slot = VariantSlot.raw(mem)
    val ok = constructFrom(type, slot, array.pointer)
    array.destroy()
    if (!ok) {
        slot.destroy()
        return null
    }
    return slot
}

/** A `NodePath` Variant from its text. */
internal fun buildNodePath(mem: MemScope, path: String): VariantSlot? {
    val text = VariantSlot.raw(mem)
    if (!variantWriteString(text.pointer, path)) return null
    text.markConstructed()
    val slot = VariantSlot.raw(mem)
    val ok = constructFrom(GDEXTENSION_VARIANT_TYPE_NODE_PATH, slot, text.pointer)
    text.destroy()
    if (!ok) {
        slot.destroy()
        return null
    }
    return slot
}

/** The `SArg` a generated call writes for a List parameter declared as a Packed array. */
internal fun packedSArg(type: GDExtensionVariantType, values: List<Any>): SArg =
    SArg.Packed(type, packedElements(values))

/** An Array[PackedXArray] must carry the engine's element type even when it is empty. */
internal fun packedRowsSArg(type: GDExtensionVariantType, rows: List<List<Any>>): SArg =
    SArg.Items(rows.map { CValue.Packed(type, packedElements(it)) }, elementBuiltin = type.toLong())

/** Generated engine calls accept wide Kotlin values. Reject narrowing before constructing the argument. */
internal fun packedIntegerSArg(type: GDExtensionVariantType, values: List<Long>): SArg =
    SArg.Packed(type, checkedPackedIntegerElements(type, values))

internal fun packedIntegerRowsSArg(type: GDExtensionVariantType, rows: List<List<Long>>): SArg =
    SArg.Items(rows.map { CValue.Packed(type, checkedPackedIntegerElements(type, it)) }, elementBuiltin = type.toLong())

private fun checkedPackedIntegerElements(type: GDExtensionVariantType, values: List<Long>): List<CValue> {
    val range = when (type) {
        GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY -> 0L..255L
        GDEXTENSION_VARIANT_TYPE_PACKED_INT32_ARRAY -> Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong()
        else -> error("Unsupported packed integer type: $type")
    }
    return values.mapIndexed { index, value ->
        require(value in range) { "Packed integer at index $index does not fit ${range.first}..${range.last}: $value" }
        CValue.Number(value)
    }
}

/** A typed Array of ordinary Variants, used by mesh blend shapes and Ogg packet pages. */
internal fun arrayRowsSArg(rows: List<List<Any?>>): SArg =
    SArg.Items(
        rows.map { row -> requireNotNull(containerValue(row)) { "Array row contains an unsupported Variant" } },
        elementBuiltin = GDEXTENSION_VARIANT_TYPE_ARRAY.toLong(),
    )

internal fun godot.scripting.PackedArray.containerValue(): CValue = CValue.Packed(type, packedElements(values))

/** Typed Dictionary property arguments carry both element types even when empty. */
internal fun typedDictionarySArg(
    values: Map<out Any, Any>, keyBuiltin: GDExtensionVariantType, valueBuiltin: GDExtensionVariantType,
): SArg = SArg.Entries(values.entries.map { (key, value) ->
    requireNotNull(containerValue(key)) { "Unsupported typed Dictionary key" } to
        requireNotNull(containerValue(value)) { "Unsupported typed Dictionary value" }
}, keyBuiltin.toLong(), valueBuiltin.toLong())

/** GLTF skins and skeletons use native signed Int32 indices. Validate the full update before dispatch. */
internal fun gltfIndexDictionarySArg(values: Map<Long, Any>, valueBuiltin: GDExtensionVariantType): SArg {
    val int32 = Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong()
    val entries = values.entries.map { (index, value) ->
        require(index in int32) { "glTF dictionary key $index does not fit native Int32" }
        val encoded = when {
            valueBuiltin == GDEXTENSION_VARIANT_TYPE_INT && value is Long && value in int32 -> CValue.Number(value)
            valueBuiltin == GDEXTENSION_VARIANT_TYPE_STRING && value is String && '\u0000' !in value -> CValue.Text(value)
            else -> throw IllegalArgumentException("Invalid glTF dictionary value at index $index")
        }
        CValue.Number(index) to encoded
    }
    return SArg.Entries(entries, GDEXTENSION_VARIANT_TYPE_INT.toLong(), valueBuiltin.toLong(), rejectDuplicateKeys = true)
}

/** Mesh LOD dictionaries have numeric distances. Preserve the previous String-keyed call spelling. */
internal fun meshLodsSArg(values: Map<out Any, Any?>): SArg =
    SArg.Entries(values.entries.map { (key, value) ->
        require(key is String || key is Byte || key is Short || key is Int || key is Long || key is Float || key is Double) {
            "Unsupported mesh LOD Dictionary key"
        }
        requireNotNull(containerValue(key)) to requireNotNull(containerValue(value)) {
            "Unsupported mesh LOD Dictionary value"
        }
    })

/** OpenType axes and features may be addressed by an integer tag or a text name. */
internal fun fontOpenTypeSArg(values: Map<out Any?, Any?>): SArg {
    val entries = values.entries.map { (key, value) ->
        val axis = when (key) {
            is String -> CValue.Text(key)
            is Byte, is Short, is Int, is Long -> CValue.Number((key as Number).toLong())
            else -> error("OpenType keys require an integer tag or String name")
        }
        axis to requireNotNull(containerValue(value)) { "Unsupported OpenType Dictionary value" }
    }
    return SArg.Entries(entries, rejectDuplicateKeys = true)
}

/** Font span methods take Array[RID], including when the input has no fonts. */
internal fun fontSpanRidsSArg(fonts: List<RID>): SArg =
    SArg.Items(fonts.map { CValue.Prop(RidPropValue(it.id)) }, elementBuiltin = GDEXTENSION_VARIANT_TYPE_RID.toLong())

internal fun fontFeatureEntries(
    value: FontFeatureOverrides,
    checkTag: (Long) -> Unit = {},
    checkName: (String) -> Unit = {},
    checkSetting: (Long) -> Unit = {},
): List<Pair<CValue, CValue>> =
    value.tags.map { (tag, setting) ->
        checkTag(tag)
        checkSetting(setting)
        CValue.Number(tag) to CValue.Number(setting)
    } + value.names.map { (name, setting) ->
        checkName(name)
        checkSetting(setting)
        CValue.Text(name) to CValue.Number(setting)
    }

private fun checkOpenTypeTag(tag: Long) {
    require(tag in 0L..UInt.MAX_VALUE.toLong()) { "OpenType tag must fit UInt32" }
}

private fun checkOpenTypeName(name: String) {
    require('\u0000' !in name) { "OpenType name contains NUL" }
}

internal fun fontVariationEntries(
    value: FontVariationCoordinates,
    checkTag: (Long) -> Unit = {},
    checkName: (String) -> Unit = {},
    checkFloating: (Double) -> Unit = {},
): List<Pair<CValue, CValue>> {
    fun encode(coordinate: Coordinate): CValue = when (coordinate) {
        is Coordinate.Integer -> CValue.Number(coordinate.value)
        is Coordinate.Floating -> {
            checkFloating(coordinate.value)
            CValue.Decimal(coordinate.value)
        }
    }
    return value.tags.map { (tag, coordinate) ->
        checkTag(tag)
        CValue.Number(tag) to encode(coordinate)
    } + value.names.map { (name, coordinate) ->
        checkName(name)
        CValue.Text(name) to encode(coordinate)
    }
}

/** FontFile uses native real_t to match axis coordinates before selecting its cache entry. */
internal fun fontVariationLookupSArg(value: FontVariationCoordinates): SArg = SArg.Entries(
    fontVariationEntries(value, ::checkOpenTypeTag, ::checkOpenTypeName) { coordinate ->
        require(coordinate.isFinite() && coordinate.toFloat().isFinite()) {
            "OpenType variation coordinate must be finite in native single precision"
        }
    },
    rejectDuplicateKeys = true,
)

/** HarfBuzz span keys use uint32 tags. The text server reads feature settings as int32. */
internal fun fontSpanFeaturesSArg(value: FontFeatureOverrides): SArg = SArg.Entries(
    fontFeatureEntries(
        value,
        checkTag = ::checkOpenTypeTag,
        checkName = ::checkOpenTypeName,
        checkSetting = { require(it in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong()) { "OpenType setting must fit Int32" } },
    ),
    rejectDuplicateKeys = true,
)

private fun packedElements(values: List<Any>): List<CValue> = values.map { value ->
    when (value) {
        is Long -> CValue.Number(value)
        is Double -> CValue.Decimal(value)
        is String -> CValue.Text(value)
        else -> mathComponents(value)?.let { CValue.Prop(mathPropOf(it.first, it.second)) }
            ?: error("${value::class.simpleName} cannot be a Packed array element")
    }
}

/** A math struct as the property value class that writes it. */
internal fun mathPropOf(kind: MathKind, components: DoubleArray): PropValue = object : MathPropValue(kind) {
    override fun components() = components
}

/** The `SArg` a generated call writes for a `NodePath` parameter. */
internal fun nodePathSArg(path: godot.scripting.NodePath): SArg = SArg.Path(path.path)

/**
 * P2-8 — a Kotlin value as the `SArg` a `Variant` parameter of a generated call writes: `null` is NIL, everything
 * else goes through the same mapping a signal argument does ([signalArgument]: the four scalars, StringName, objects,
 * containers, math structs), plus `NodePath`. A value with no Variant spelling is refused by name.
 */
internal fun variantSArg(value: Any?): SArg = when (value) {
    null -> SArg.Nil
    is godot.scripting.NodePath -> SArg.Path(value.path)
    is godot.scripting.PackedArray -> packedSArg(value.type, value.values)
    is godot.scripting.PackedStringArray -> packedSArg(GDEXTENSION_VARIANT_TYPE_PACKED_STRING_ARRAY, value.values)
    is godot.scripting.MeshLods -> meshLodsSArg(value.entries)
    else -> signalArgument(value) ?: error("${value::class.simpleName} has no Variant spelling on this boundary")
}

/** Godot Variant serialization preserves supported engine dictionary keys and typed metadata. */
internal fun serializedVariantSArg(value: Any?, inspectorDictionaryScripts: Boolean = false): SArg = when (value) {
    is godot.scripting.RefCounted -> {
        require(value.referenceTicket == 0L || value.ownsReference) { "Serialized Variant reference lease was released" }
        variantSArg(value)
    }
    is godot.scripting.PackedArray -> variantSArg(value)
    is List<*>, is Map<*, *> -> when (val container = containerValue(
        value, fileDictionaryKeys = true, inspectorDictionaryScripts = inspectorDictionaryScripts,
    )) {
        is CValue.Items -> SArg.Items(container.items, container.elementBuiltin,
            elementClass = container.elementClass, elementScriptId = container.elementScriptId)
        is CValue.FileDictionary -> SArg.Entries(
            container.entries, container.keyBuiltin, container.valueBuiltin, rejectDuplicateKeys = true, classes = container.classes,
        )
        else -> error("Variant serialization accepts bounded lists and dictionaries with text, path, Boolean, integer, float, math, Array, Dictionary or Packed keys and Variant values")
    }
    else -> variantSArg(value)
}

/** P2-8 — a read answer as the Kotlin value of its shape. */
internal fun variantValue(answer: SArg, preservePacked: Boolean = false, holds: FileSnapshotRefs? = null, site: () -> String): Any? = when (answer) {
    is SArg.Nil -> null
    is SArg.Number -> answer.value
    is SArg.Decimal -> answer.value
    is SArg.Flag -> answer.value
    is SArg.Text -> answer.value
    is SArg.Name -> godot.scripting.StringName(answer.value)
    is SArg.Path -> godot.scripting.NodePath(answer.path)
    is SArg.Rid -> godot.scripting.RID(answer.id)
    is SArg.Math -> mathValue(answer.mathKind, answer.components)
    is SArg.SignalValue -> answer.value
    is SArg.Object -> borrowedObject(answer.instanceId, site)
    is SArg.Items ->
        indexedVariantValue(answer.values, answer.packedType, answer.elementBuiltin, answer.elementClass,
            answer.elementScriptId, preservePacked, holds, site)
    is SArg.Entries -> dictionaryVariantValue(answer.values, answer.keyBuiltin, answer.valueBuiltin, answer.classes, preservePacked, holds, site)
    else -> error("${site()} answered a ${answer.kind()} Variant, which has no Kotlin value here")
}

private fun dictionaryVariantValue(
    entries: List<Pair<CValue, CValue>>, keyBuiltin: Long, valueBuiltin: Long,
    classes: DictionaryClasses, preservePacked: Boolean, holds: FileSnapshotRefs?, site: () -> String,
): Map<Any?, Any?> {
    val values = entries.associate { (key, value) ->
        require(!preservePacked || key !is CValue.Instance || holds != null) { "${site()} requires an owner for object keys" }
        val snapshotKey = if (preservePacked && key is CValue.Items) {
            if (key.packedType != null) {
                (cvalueToKotlin(key, preservePacked = true, site = site) as godot.scripting.PackedArray).asDictionaryKey()
            } else {
                key.arrayDictionaryKey(holds?.let { it::retain }, site)
            }
        } else if (preservePacked && key is CValue.FileDictionary && key.engineKeyHash != null) {
            key.dictionaryVariantKey(holds?.let { it::retain })
        } else {
            cvalueToKotlin(key, preservePacked, holds, site)
        }
        snapshotKey to cvalueToKotlin(value, preservePacked, holds, site)
    }
    if (preservePacked) require(values.size == entries.size) {
        "${site()} has distinct Godot keys that collide in Kotlin"
    }
    val keyScript = if (classes.keyScriptId == 0L) null else requireNotNull(holds) { "${site()} requires an owner for the key Script" }.retain(classes.keyScriptId)
    val valueScript = if (classes.valueScriptId == 0L) null else requireNotNull(holds) { "${site()} requires an owner for the value Script" }.retain(classes.valueScriptId)
    if (keyBuiltin == 0L && valueBuiltin == 0L &&
        (!preservePacked || entries.none { (key, _) ->
            key is CValue.Instance || key is CValue.Decimal || key is CValue.Prop && (key.value as? MathPropValue)?.kind?.integer == false
        })
    ) return values
    return godot.scripting.FileDictionarySnapshot(
        godot.api.VariantType(keyBuiltin), godot.api.VariantType(valueBuiltin), values, classes, keyScript, valueScript,
    )
}

internal fun CValue.Items.arrayDictionaryKey(resolve: ((Long) -> godot.scripting.GodotObject)?, site: () -> String): godot.scripting.ArrayDictionaryKey =
    godot.scripting.ArrayDictionaryKey.snapshot(items.map { item ->
        when {
            item is CValue.Items && item.packedType == null -> item.arrayDictionaryKey(resolve, site)
            item is CValue.FileDictionary -> item.dictionaryVariantKey(resolve)
            item is CValue.Instance -> requireNotNull(resolve) { "${site()} requires an owner for compound key objects" }(item.value)
            else -> cvalueToKotlin(item, preservePacked = true, site = site)
        }
    }, godot.api.VariantType(elementBuiltin), engineKeyHash, elementClass,
        resolveDictionaryKeyScript(elementScriptId, resolve))

internal fun encodeCompoundKeyRef(value: godot.scripting.RefCounted): CValue.Instance {
    require(value.ownsReference) { "Compound key reference lease was released" }
    return CValue.Instance(value.instanceId)
}

internal fun encodeCompoundKeyObject(value: godot.scripting.GodotObject): CValue.Instance {
    if (value is godot.scripting.RefCounted) return encodeCompoundKeyRef(value)
    require(value.isAlive && !NodeAccess.isRefCounted(value.instanceId)) {
        "Compound key object must be live; reference-counted objects require an owning wrapper"
    }
    return CValue.Instance(value.instanceId)
}

internal fun godot.scripting.ArrayDictionaryKey.containerKey(): CValue.Items = CValue.Items(
    elements.map { value ->
        when (value) {
            is godot.scripting.GodotObject -> encodeCompoundKeyObject(value)
            is godot.scripting.GodotSignal -> encodeCompoundSignal(value)
            godot.scripting.EmptyCallable -> CValue.Prop(EmptyCompoundCallableValue)
            is godot.scripting.ArrayDictionaryKey -> value.containerKey()
            is godot.scripting.DictionaryVariantKey -> value.containerKey()
            is godot.scripting.PackedArrayKey -> value.array.containerValue()
            else -> requireNotNull(containerValue(value))
        }
    },
    elementBuiltin = elementType.value, elementClass = elementClassName,
    elementScriptId = elementScript?.let { encodeCompoundKeyRef(it).value } ?: 0L,
)

private fun indexedVariantValue(
    items: List<CValue>, packedType: GDExtensionVariantType?, elementBuiltin: Long, elementClass: String,
    elementScriptId: Long, preservePacked: Boolean, holds: FileSnapshotRefs?, site: () -> String,
): List<Any?> {
    val values = items.map { cvalueToKotlin(it, preservePacked, holds, site) }
    if (!preservePacked) return values
    if (packedType != null) return godot.scripting.PackedArray.snapshot(packedType, values.map { requireNotNull(it) })
    if (elementBuiltin != 0L) {
        val script = if (elementScriptId == 0L) null
        else requireNotNull(holds) { "${site()} requires an owner for the array Script" }.retain(elementScriptId)
        return godot.scripting.InspectorTypedArraySnapshot(godot.api.VariantType(elementBuiltin), elementClass, script, values)
    }
    return values
}

private fun borrowedObject(id: Long, site: () -> String): godot.scripting.GodotObject {
    if (NodeAccess.isRefCounted(id)) {
        error("${site()} answered a RefCounted inside a Variant; with no owner to take its reference, use a typed member")
    }
    return godot.scripting.GodotObject.wrap(id)
}

/**
 * P2-8 — one read element as the Kotlin value of its shape.
 *
 * P5-346b reuses it for a completion candidate's `default_value` (see [readCodeCompletionOptions]), so the value a
 * Variant carries cannot mean one thing on the `Any?` channel and another inside the engine's own Dictionary.
 */
internal fun cvalueToKotlin(value: CValue, preservePacked: Boolean = false, holds: FileSnapshotRefs? = null, site: () -> String): Any? = when (value) {
    is CValue.Number -> value.value
    is CValue.Decimal -> value.value
    is CValue.Flag -> value.value
    is CValue.Text -> value.value
    is CValue.Name -> godot.scripting.StringName(value.value)
    is CValue.Instance -> if (holds != null && NodeAccess.isRefCounted(value.value)) holds.retain(value.value) else borrowedObject(value.value, site)
    is CValue.Prop -> when (val inner = value.value) {
        is MathPropValue -> mathValue(inner.kind, inner.components())
        is RidPropValue -> godot.scripting.RID(inner.id)
        is NodePathValue -> inner.value
        is CompoundSignalValue -> inner.signal
        EmptyCompoundCallableValue -> godot.scripting.EmptyCallable
        else -> null
    }
    is CValue.Nil -> null
    // Matrix 1.6 — nested containers, one level of the same mapping each.
    is CValue.Items ->
        indexedVariantValue(value.items, value.packedType, value.elementBuiltin, value.elementClass,
            value.elementScriptId, preservePacked, holds, site)
    is CValue.Entries -> value.entries.associate { (key, inner) -> key to cvalueToKotlin(inner, preservePacked, holds, site) }
    is CValue.FileDictionary ->
        dictionaryVariantValue(value.entries, value.keyBuiltin, value.valueBuiltin, value.classes, preservePacked, holds, site)
    else -> error("${site()} answered an element with no Kotlin value here")
}

/** P2-10 — an exported `NodePath` property's value, written as a real NODE_PATH Variant. */
internal class NodePathValue(val value: godot.scripting.NodePath) : PropValue(GDEXTENSION_VARIANT_TYPE_NODE_PATH) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean {
        if (slot == null) return false
        memScoped {
            val built = buildNodePath(this, value.path) ?: return false
            Gd.variantNewCopy?.invoke(slot, built.pointer) ?: return false
            built.destroy()
        }
        return true
    }
}

/** P2-15 — an RID out of a Variant (its 8-byte id), or null when the Variant is not an RID. */
internal fun readRid(slot: GDExtensionConstVariantPtr?): Long? {
    if (slot == null || variantTypeOf(slot) != GDEXTENSION_VARIANT_TYPE_RID) return null
    val toType = Gd.variantToTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_RID) ?: return null
    return memScoped {
        val out = alloc<LongVar>()
        toType.invoke(out.ptr, slot)
        out.value
    }
}

/** P2-15 — an RID Variant written into [slot]. */
internal fun writeRid(slot: GDExtensionVariantPtr?, id: Long): Boolean {
    if (slot == null) return false
    val fromType = Gd.variantFromTypeConstructor?.invoke(GDEXTENSION_VARIANT_TYPE_RID) ?: return false
    memScoped {
        val data = alloc<LongVar>().also { it.value = id }
        fromType.invoke(slot, data.ptr)
    }
    return true
}

internal fun ridSArg(value: godot.scripting.RID): SArg = SArg.Rid(value.id)

/** P5-26 — an RID inside a container, written back as a real RID Variant. */
internal class RidPropValue(val id: Long) : PropValue(GDEXTENSION_VARIANT_TYPE_RID) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean = writeRid(slot, id)
}

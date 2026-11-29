@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import godot.api.VariantType
import godot.gdext.*
import godot.scripting.PackedArray
import godot.scripting.RefCounted
import godot.scripting.PackedArrayKey
import godot.scripting.compoundMathType
import godot.scripting.ArrayDictionaryKey
import godot.scripting.DictionaryVariantKey
import godot.scripting.MAX_ARRAY_KEY_DEPTH
import godot.scripting.MAX_ARRAY_KEY_ELEMENTS
import godot.scripting.NodePath
import godot.scripting.StringName
import kotlinx.cinterop.*

private const val MAX_DICTIONARY_KEY_ENTRIES = 128
private const val MAX_DICTIONARY_KEY_TEXT = 1024

private fun supportedKeyType(type: VariantType): Boolean = when (type) {
    VariantType.NIL, VariantType.STRING, VariantType.INT, VariantType.BOOL,
    VariantType.FLOAT, VariantType.NODE_PATH -> true
    else -> MathKind.entries.any { it.variantType.toLong() == type.value }
}

private fun supportedValueType(type: VariantType): Boolean = godot.scripting.supportsArrayKeyElementType(type)

private fun CValue.dictionaryKeyValueType(): VariantType? = when (this) {
    is CValue.Nil -> VariantType.NIL
    is CValue.Instance -> VariantType.OBJECT
    is CValue.Flag -> VariantType.BOOL
    is CValue.Number -> VariantType.INT
    is CValue.Decimal -> VariantType.FLOAT.takeUnless { value.isNaN() }
    is CValue.Text -> VariantType.STRING.takeIf { value.length <= MAX_DICTIONARY_KEY_TEXT }
    is CValue.Name -> VariantType.STRING_NAME.takeIf { value.length <= MAX_DICTIONARY_KEY_TEXT }
    is CValue.Prop -> when (val prop = value) {
        is NodePathValue -> VariantType.NODE_PATH.takeIf { prop.value.path.length <= MAX_DICTIONARY_KEY_TEXT }
        is MathPropValue -> VariantType(prop.kind.variantType.toLong())
        else -> null
    }
    is CValue.Packed -> VariantType(type.toLong()).takeIf { fitsArrayTextLimit() }
    is CValue.Items -> VariantType.ARRAY.takeIf { packedType == null && fitsArrayTextLimit() }
    is CValue.FileDictionary -> VariantType.DICTIONARY
    else -> null
}

private fun CValue.fitsArrayTextLimit(): Boolean = when (this) {
    is CValue.Text -> value.length <= MAX_DICTIONARY_KEY_TEXT
    is CValue.Name -> value.length <= MAX_DICTIONARY_KEY_TEXT
    is CValue.Prop -> (value as? NodePathValue)?.value?.path?.let { it.length <= MAX_DICTIONARY_KEY_TEXT } ?: true
    is CValue.Items -> items.all { it.fitsArrayTextLimit() }
    is CValue.Packed -> items.all { it.fitsArrayTextLimit() }
    else -> true
}

private fun VariantSlot.readKeyInteger(method: String): Long? = memScoped {
    val result = callNoArgs(this, pointer, method) ?: return@memScoped null
    try { variantReadInt(result.pointer) } finally { result.destroy() }
}

internal fun VariantSlot.compoundKeyHash(): Long? =
    readKeyInteger("hash")?.let { if (it == 0L) 1L else it }

internal fun hashArrayDictionaryKey(key: ArrayDictionaryKey): Long = memScoped {
    val slot = key.containerKey().build(this) ?: error("Godot refused to build an Array key")
    try { requireNotNull(slot.compoundKeyHash()) { "Godot refused to hash an Array key" } }
    finally { slot.destroy() }
}

private fun readKeyText(slot: VariantSlot): CValue.Text? {
    if (variantTypeOf(slot.pointer) != GDEXTENSION_VARIANT_TYPE_STRING) return null
    val length = slot.readKeyInteger("length") ?: return null
    if (length !in 0L..MAX_DICTIONARY_KEY_TEXT.toLong()) return null
    val value = containerElement(slot) as? CValue.Text ?: return null
    return value.takeIf { it.value.length <= MAX_DICTIONARY_KEY_TEXT }
}

private fun readInnerDictionaryKey(slot: VariantSlot): CValue? = when (variantTypeOf(slot.pointer)) {
    GDEXTENSION_VARIANT_TYPE_STRING -> readKeyText(slot)
    GDEXTENSION_VARIANT_TYPE_INT, GDEXTENSION_VARIANT_TYPE_BOOL, GDEXTENSION_VARIANT_TYPE_FLOAT ->
        containerElement(slot)?.takeIf { it.dictionaryKeyValueType() != null }
    GDEXTENSION_VARIANT_TYPE_NODE_PATH -> readCompoundNodePath(slot)
    else -> readCompoundMath(slot)
}

internal fun readCompoundNodePath(slot: VariantSlot): CValue.Prop? {
    val path = variantText(slot.pointer, MAX_DICTIONARY_KEY_TEXT.toLong() * 4L)
        ?.takeIf { it.length <= MAX_DICTIONARY_KEY_TEXT } ?: return null
    return CValue.Prop(NodePathValue(NodePath(path)))
}

internal fun normalizeCompoundNodePath(path: NodePath): NodePath = memScoped {
    require(path.path.length <= MAX_DICTIONARY_KEY_TEXT) { "Compound key NodePath is too long" }
    val slot = buildNodePath(this, path.path) ?: error("Godot refused to build a compound key NodePath")
    try {
        val normalized = readCompoundNodePath(slot)?.value as? NodePathValue
        requireNotNull(normalized) { "Godot refused to normalize a compound key NodePath" }.value
    } finally {
        slot.destroy()
    }
}

internal fun readCompoundKeyObject(slot: VariantSlot): CValue? = containerElement(slot)?.takeIf {
    it is CValue.Nil || it is CValue.Instance && NodeAccess.isRefCounted(it.value)
}

private fun readKeyValue(slot: VariantSlot, budget: CompoundKeyReadBudget, depth: Int): CValue? =
    when (variantTypeOf(slot.pointer)) {
    GDEXTENSION_VARIANT_TYPE_STRING -> readKeyText(slot)
    GDEXTENSION_VARIANT_TYPE_STRING_NAME -> variantText(slot.pointer, MAX_DICTIONARY_KEY_TEXT.toLong() * 4L)
        ?.takeIf { it.length <= MAX_DICTIONARY_KEY_TEXT }?.let { CValue.Name(it) }
    GDEXTENSION_VARIANT_TYPE_OBJECT -> readCompoundKeyObject(slot)
    GDEXTENSION_VARIANT_TYPE_NODE_PATH -> readCompoundNodePath(slot)
    GDEXTENSION_VARIANT_TYPE_NIL, GDEXTENSION_VARIANT_TYPE_BOOL, GDEXTENSION_VARIANT_TYPE_INT,
    GDEXTENSION_VARIANT_TYPE_FLOAT -> containerElement(slot)?.takeIf { it.dictionaryKeyValueType() != null }
    GDEXTENSION_VARIANT_TYPE_ARRAY -> readFileArrayKey(slot, budget, rootDepth = depth, maxText = MAX_DICTIONARY_KEY_TEXT)
    GDEXTENSION_VARIANT_TYPE_DICTIONARY -> readDictionaryVariantKey(slot, budget, depth)
    in packedTypes -> readCompoundPacked(slot, budget, MAX_DICTIONARY_KEY_TEXT)
    else -> readCompoundMath(slot)
}

internal fun readDictionaryVariantKey(
    slot: VariantSlot,
    budget: CompoundKeyReadBudget = CompoundKeyReadBudget(maxText = MAX_DICTIONARY_KEY_TEXT),
    depth: Int = 1,
): CValue.FileDictionary? {
    if (depth > MAX_ARRAY_KEY_DEPTH) return null
    val size = slot.readKeyInteger("size") ?: return null
    if (size !in 0L..MAX_DICTIONARY_KEY_ENTRIES.toLong() || !budget.take(size.toInt())) return null
    val keyBuiltin = slot.readKeyInteger("get_typed_key_builtin") ?: return null
    val valueBuiltin = slot.readKeyInteger("get_typed_value_builtin") ?: return null
    if (!supportedKeyType(VariantType(keyBuiltin)) || !supportedValueType(VariantType(valueBuiltin))) return null
    val entries = readArrayKeyDictionary(slot.pointer, ::readInnerDictionaryKey) { value ->
        readKeyValue(value, budget, depth + 1)
    }?.takeIf { it.size.toLong() == size } ?: return null
    val hash = slot.compoundKeyHash() ?: return null
    val (name, script) = objectClassMetadata(slot.pointer, valueBuiltin, "value_") ?: return null
    return CValue.FileDictionary(entries, keyBuiltin, valueBuiltin, hash, DictionaryClasses("", name, valueScriptId = script))
}

internal fun CValue.FileDictionary.dictionaryVariantKey(resolve: ((Long) -> RefCounted)?): DictionaryVariantKey =
    DictionaryVariantKey(entries.map { (key, value) ->
        val decoded = when (value) {
            is CValue.Items -> if (value.packedType == null) value.arrayDictionaryKey(resolve) { "serialized Dictionary key" }
                else (cvalueToKotlin(value, preservePacked = true) { "serialized packed Dictionary key" } as PackedArray).asDictionaryKey()
            is CValue.FileDictionary -> value.dictionaryVariantKey(resolve)
            is CValue.Instance -> requireNotNull(resolve) { "Compound key object requires an owner" }(value.value)
            else -> cvalueToKotlin(value) { "serialized Dictionary key" }
        }
        val decodedKey = requireNotNull(cvalueToKotlin(key) { "serialized inner Dictionary key" })
        decodedKey to decoded
    }, VariantType(keyBuiltin), VariantType(valueBuiltin), requireNotNull(engineKeyHash), classes.value,
        classes.valueScriptId.takeIf { it != 0L }?.let { requireNotNull(resolve) { "Compound key Script requires an owner" }(it) })

private fun encodeKeyEntries(
    entries: List<Pair<Any, Any?>>,
    keyType: VariantType,
    valueType: VariantType,
): List<Pair<CValue, CValue>> {
    require(entries.size <= MAX_DICTIONARY_KEY_ENTRIES) { "Dictionary key has too many entries" }
    var remaining = MAX_ARRAY_KEY_ELEMENTS - entries.size
    return entries.map { (key, value) ->
        val (size, depth) = when (value) {
            is PackedArrayKey -> value.array.size to 0
            is PackedArray -> value.size to 0
            is ArrayDictionaryKey -> value.sizeWithChildren to value.depth
            is DictionaryVariantKey -> value.sizeWithChildren to value.depth
            else -> 0 to 0
        }
        require(depth < MAX_ARRAY_KEY_DEPTH && size <= remaining) { "Dictionary key exceeds its compound bounds" }
        remaining -= size
        val encodedKey = when (key) {
            is String -> CValue.Text(key)
            is Byte, is Short, is Int, is Long -> CValue.Number((key as Number).toLong())
            is Boolean -> CValue.Flag(key)
            is Float, is Double -> CValue.Decimal((key as Number).toDouble())
            is NodePath -> CValue.Prop(NodePathValue(key))
            else -> if (compoundMathType(key) != null) requireNotNull(containerValue(key))
                else error("Unsupported inner Dictionary key")
        }
        val actualKeyType = requireNotNull(encodedKey.dictionaryKeyValueType()) { "Unsupported or out-of-bounds inner Dictionary key" }
        require(keyType == VariantType.NIL || keyType == actualKeyType) { "Mismatched typed inner Dictionary key" }
        val encoded = when (value) {
            null -> CValue.Nil
            is Boolean -> CValue.Flag(value)
            is Byte, is Short, is Int, is Long -> CValue.Number((value as Number).toLong())
            is Float, is Double -> CValue.Decimal((value as Number).toDouble())
            is String -> CValue.Text(value)
            is StringName -> CValue.Name(value.text)
            is RefCounted -> encodeCompoundKeyRef(value)
            is NodePath -> CValue.Prop(NodePathValue(value))
            is ArrayDictionaryKey -> value.containerKey()
            is DictionaryVariantKey -> value.containerKey()
            is PackedArray -> value.asDictionaryKey().array.containerValue()
            is PackedArrayKey -> value.array.containerValue()
            else -> if (compoundMathType(value) != null) requireNotNull(containerValue(value))
                else error("Unsupported Dictionary key value")
        }
        val actualType = requireNotNull(encoded.dictionaryKeyValueType()) { "Unsupported Dictionary key value" }
        require(valueType == VariantType.NIL || valueType == actualType || (valueType == VariantType.OBJECT && actualType == VariantType.NIL)) { "Mismatched typed Dictionary key value" }
        encodedKey to encoded
    }
}

internal fun DictionaryVariantKey.containerKey(): CValue.FileDictionary =
    CValue.FileDictionary(encodeKeyEntries(variantEntries, keyType, valueType), keyType.value, valueType.value,
        classes = DictionaryClasses("", valueClassName, valueScriptId = valueScript?.let { encodeCompoundKeyRef(it).value } ?: 0L))

internal fun createDictionaryVariantKey(
    entries: List<Pair<Any, Any?>>,
    keyType: VariantType,
    valueType: VariantType,
): DictionaryVariantKey = memScoped {
    require(supportedKeyType(keyType) && supportedValueType(valueType)) { "Unsupported Dictionary key type" }
    val encoded = encodeKeyEntries(entries, keyType, valueType)
    val slot = buildDictionaryEntries(this, encoded, keyType.value, valueType.value, rejectDuplicateKeys = true)
        ?: error("Godot refused to build a Dictionary key")
    try {
        val snapshot = ContainerNesting.allowing(fileKeys = true) { readDictionaryVariantKey(slot) }
        val supplied = mutableMapOf<Long, RefCounted>()
        fun remember(value: Any?) {
            when (value) {
                is RefCounted -> supplied[value.instanceId] = value
                is ArrayDictionaryKey -> {
                    remember(value.elementScript)
                    value.elements.forEach(::remember)
                }
                is DictionaryVariantKey -> {
                    remember(value.valueScript)
                    value.variantEntries.forEach { remember(it.second) }
                }
            }
        }
        entries.forEach { remember(it.second) }
        requireNotNull(snapshot) { "Godot refused to read its Dictionary key" }.dictionaryVariantKey(supplied::getValue)
    } finally {
        slot.destroy()
    }
}

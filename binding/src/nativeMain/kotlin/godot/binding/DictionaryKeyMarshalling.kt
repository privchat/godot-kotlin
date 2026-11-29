@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package godot.binding

import godot.api.VariantType
import godot.gdext.*
import godot.scripting.PackedArray
import godot.scripting.GodotObject
import godot.scripting.GodotSignal
import godot.scripting.EmptyCallable
import godot.scripting.RefCounted
import godot.scripting.PackedArrayKey
import godot.scripting.compoundMathType
import godot.scripting.compoundKeyChildSize
import godot.scripting.compoundKeyChildDepth
import godot.scripting.ArrayDictionaryKey
import godot.scripting.DictionaryVariantKey
import godot.scripting.MAX_ARRAY_KEY_DEPTH
import godot.scripting.MAX_ARRAY_KEY_ELEMENTS
import godot.scripting.NodePath
import godot.scripting.RID
import godot.scripting.StringName
import kotlinx.cinterop.*

private const val MAX_DICTIONARY_KEY_ENTRIES = 128
private const val MAX_DICTIONARY_KEY_TEXT = 1024

private fun supportedValueType(type: VariantType): Boolean = godot.scripting.supportsArrayKeyElementType(type)

private fun CValue.dictionaryKeyValueType(allowNan: Boolean): VariantType? = when (this) {
    is CValue.Nil -> VariantType.NIL
    is CValue.Instance -> VariantType.OBJECT
    is CValue.Flag -> VariantType.BOOL
    is CValue.Number -> VariantType.INT
    is CValue.Decimal -> VariantType.FLOAT.takeIf { allowNan || !value.isNaN() }
    is CValue.Text -> VariantType.STRING.takeIf { value.length <= MAX_DICTIONARY_KEY_TEXT }
    is CValue.Name -> VariantType.STRING_NAME.takeIf { value.length <= MAX_DICTIONARY_KEY_TEXT }
    is CValue.Prop -> when (val prop = value) {
        is NodePathValue -> VariantType.NODE_PATH.takeIf { prop.value.path.length <= MAX_DICTIONARY_KEY_TEXT }
        is RidPropValue -> VariantType.RID
        is CompoundSignalValue -> VariantType.SIGNAL
        EmptyCompoundCallableValue -> VariantType.CALLABLE
        is MathPropValue -> VariantType(prop.kind.variantType.toLong())
        else -> null
    }
    is CValue.Packed -> VariantType(type.toLong()).takeIf { fitsArrayTextLimit() }
    is CValue.Items -> VariantType.ARRAY.takeIf { packedType == null && fitsArrayTextLimit() }
    is CValue.FileDictionary -> VariantType.DICTIONARY
    else -> null
}

internal object EmptyCompoundCallableValue : PropValue(GDEXTENSION_VARIANT_TYPE_CALLABLE) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        variantWriteEmpty(slot, GDEXTENSION_VARIANT_TYPE_CALLABLE)
}

internal fun readCompoundCallable(slot: VariantSlot): CValue.Prop? = memScoped {
    val answer = callNoArgs(this, slot.pointer, "is_null") ?: return@memScoped null
    try {
        if (variantReadBoolean(answer.pointer) == true) CValue.Prop(EmptyCompoundCallableValue) else null
    } finally {
        answer.destroy()
    }
}

internal class CompoundSignalValue(val signal: GodotSignal) : PropValue(GDEXTENSION_VARIANT_TYPE_SIGNAL) {
    override fun writeInto(slot: GDExtensionVariantPtr?): Boolean =
        if (signal.objectId == 0L) variantWriteEmpty(slot, GDEXTENSION_VARIANT_TYPE_SIGNAL)
        else SignalBridge.write(slot, signal)
}

internal fun validCompoundSignal(signal: GodotSignal): Boolean =
    if (signal.objectId == 0L) signal.name.isEmpty()
    else !signal.isNull && signal.name.length in 1..MAX_DICTIONARY_KEY_TEXT

internal fun readCompoundSignal(slot: VariantSlot): CValue.Prop? =
    SignalBridge.read(slot.pointer)?.takeIf(::validCompoundSignal)?.let { CValue.Prop(CompoundSignalValue(it)) }

internal fun encodeCompoundSignal(signal: GodotSignal): CValue.Prop {
    require(validCompoundSignal(signal)) { "Compound key Signal requires a live source or the empty Signal" }
    return CValue.Prop(CompoundSignalValue(signal))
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

internal fun readCompoundKeyObject(slot: VariantSlot, allowBorrowed: Boolean): CValue? =
    containerElement(slot)?.takeIf {
        it is CValue.Nil || it is CValue.Instance &&
            (NodeAccess.isRefCounted(it.value) || allowBorrowed && NodeAccess.isAlive(it.value))
    }

private fun readKeyValue(
    slot: VariantSlot,
    budget: CompoundKeyReadBudget,
    depth: Int,
    allowNan: Boolean = false,
): CValue? =
    when (variantTypeOf(slot.pointer)) {
    GDEXTENSION_VARIANT_TYPE_STRING -> readKeyText(slot)
    GDEXTENSION_VARIANT_TYPE_STRING_NAME -> variantText(slot.pointer, MAX_DICTIONARY_KEY_TEXT.toLong() * 4L)
        ?.takeIf { it.length <= MAX_DICTIONARY_KEY_TEXT }?.let { CValue.Name(it) }
    GDEXTENSION_VARIANT_TYPE_OBJECT -> readCompoundKeyObject(slot, budget.allowBorrowedObjects)
    GDEXTENSION_VARIANT_TYPE_NODE_PATH -> readCompoundNodePath(slot)
    GDEXTENSION_VARIANT_TYPE_RID -> containerElement(slot)
    GDEXTENSION_VARIANT_TYPE_SIGNAL -> readCompoundSignal(slot)
    GDEXTENSION_VARIANT_TYPE_CALLABLE -> readCompoundCallable(slot)
    GDEXTENSION_VARIANT_TYPE_NIL, GDEXTENSION_VARIANT_TYPE_BOOL, GDEXTENSION_VARIANT_TYPE_INT,
    GDEXTENSION_VARIANT_TYPE_FLOAT -> containerElement(slot)?.takeIf { it.dictionaryKeyValueType(allowNan) != null }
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
    if (!supportedValueType(VariantType(keyBuiltin)) || !supportedValueType(VariantType(valueBuiltin))) return null
    val entries = readArrayKeyDictionary(slot.pointer, { key -> readKeyValue(key, budget, depth + 1, allowNan = true) }) { value ->
        readKeyValue(value, budget, depth + 1)
    }
        ?.takeIf { it.size.toLong() == size } ?: return null
    val hash = slot.compoundKeyHash() ?: return null
    val (keyClass, keyScript) = objectClassMetadata(slot.pointer, keyBuiltin, "key_") ?: return null
    val (valueClass, valueScript) = objectClassMetadata(slot.pointer, valueBuiltin, "value_") ?: return null
    return CValue.FileDictionary(entries, keyBuiltin, valueBuiltin, hash,
        DictionaryClasses(keyClass, valueClass, keyScript, valueScript))
}

private fun CValue.decodeDictionaryKeyPart(resolve: ((Long) -> GodotObject)?): Any? = when (this) {
    is CValue.Items -> if (packedType == null) arrayDictionaryKey(resolve) { "serialized Dictionary key" }
        else (cvalueToKotlin(this, preservePacked = true) { "serialized packed Dictionary key" } as PackedArray).asDictionaryKey()
    is CValue.FileDictionary -> dictionaryVariantKey(resolve)
    is CValue.Instance -> requireNotNull(resolve) { "Compound key object requires an owner" }(value)
    else -> cvalueToKotlin(this) { "serialized Dictionary key" }
}

internal fun CValue.FileDictionary.dictionaryVariantKey(resolve: ((Long) -> GodotObject)?): DictionaryVariantKey =
    DictionaryVariantKey(entries.map { (key, value) ->
        key.decodeDictionaryKeyPart(resolve) to value.decodeDictionaryKeyPart(resolve)
    }, VariantType(keyBuiltin), VariantType(valueBuiltin), requireNotNull(engineKeyHash), classes.value,
        resolveDictionaryKeyScript(classes.valueScriptId, resolve), classes.key,
        resolveDictionaryKeyScript(classes.keyScriptId, resolve))

internal fun resolveDictionaryKeyScript(id: Long, resolve: ((Long) -> GodotObject)?): RefCounted? =
    id.takeIf { it != 0L }?.let {
        requireNotNull(requireNotNull(resolve) { "Compound key Script requires an owner" }(it) as? RefCounted)
    }

private fun encodeKeyEntries(
    entries: List<Pair<Any?, Any?>>,
    keyType: VariantType,
    valueType: VariantType,
): List<Pair<CValue, CValue>> {
    require(entries.size <= MAX_DICTIONARY_KEY_ENTRIES) { "Dictionary key has too many entries" }
    var remaining = MAX_ARRAY_KEY_ELEMENTS - entries.size
    fun encode(part: Any?, expected: VariantType, allowNan: Boolean = false): CValue {
        val size = compoundKeyChildSize(part)
        require(compoundKeyChildDepth(part) < MAX_ARRAY_KEY_DEPTH && size <= remaining) {
            "Dictionary key exceeds its compound bounds"
        }
        remaining -= size
        val encoded = when (part) {
            null -> CValue.Nil
            is Boolean -> CValue.Flag(part)
            is Byte, is Short, is Int, is Long -> CValue.Number((part as Number).toLong())
            is Float, is Double -> CValue.Decimal((part as Number).toDouble())
            is String -> CValue.Text(part)
            is StringName -> CValue.Name(part.text)
            is GodotObject -> encodeCompoundKeyObject(part)
            is NodePath -> CValue.Prop(NodePathValue(part))
            is RID -> CValue.Prop(RidPropValue(part.id))
            is GodotSignal -> encodeCompoundSignal(part)
            EmptyCallable -> CValue.Prop(EmptyCompoundCallableValue)
            is ArrayDictionaryKey -> part.containerKey()
            is DictionaryVariantKey -> part.containerKey()
            is PackedArray -> part.asDictionaryKey().array.containerValue()
            is PackedArrayKey -> part.array.containerValue()
            else -> if (compoundMathType(part) != null) requireNotNull(containerValue(part))
                else error("Unsupported Dictionary key entry")
        }
        val actual = requireNotNull(encoded.dictionaryKeyValueType(allowNan)) { "Unsupported or out-of-bounds Dictionary key entry" }
        require(expected == VariantType.NIL || expected == actual || (expected == VariantType.OBJECT && actual == VariantType.NIL)) {
            "Mismatched typed Dictionary key entry"
        }
        return encoded
    }
    return entries.map { (key, value) -> encode(key, keyType, allowNan = true) to encode(value, valueType) }
}

internal fun DictionaryVariantKey.containerKey(): CValue.FileDictionary =
    CValue.FileDictionary(encodeKeyEntries(variantEntries, keyType, valueType), keyType.value, valueType.value,
        classes = DictionaryClasses(keyClassName, valueClassName,
            keyScript?.let { encodeCompoundKeyRef(it).value } ?: 0L,
            valueScript?.let { encodeCompoundKeyRef(it).value } ?: 0L))

internal fun createDictionaryVariantKey(
    entries: List<Pair<Any?, Any?>>,
    keyType: VariantType,
    valueType: VariantType,
): DictionaryVariantKey = memScoped {
    require(supportedValueType(keyType) && supportedValueType(valueType)) { "Unsupported Dictionary key type" }
    val encoded = encodeKeyEntries(entries, keyType, valueType)
    val slot = buildDictionaryEntries(this, encoded, keyType.value, valueType.value, rejectDuplicateKeys = true)
        ?: error("Godot refused to build a Dictionary key")
    try {
        val snapshot = ContainerNesting.allowing(fileKeys = true) {
            val budget = CompoundKeyReadBudget(maxText = MAX_DICTIONARY_KEY_TEXT, allowBorrowedObjects = true)
            readDictionaryVariantKey(slot, budget)
        }
        val supplied = mutableMapOf<Long, GodotObject>()
        fun remember(value: Any?) {
            when (value) {
                is GodotObject -> supplied[value.instanceId] = value
                is ArrayDictionaryKey -> {
                    remember(value.elementScript)
                    value.elements.forEach(::remember)
                }
                is DictionaryVariantKey -> {
                    remember(value.keyScript)
                    remember(value.valueScript)
                    value.variantEntries.forEach { (key, item) -> remember(key); remember(item) }
                }
            }
        }
        entries.forEach { (key, item) -> remember(key); remember(item) }
        requireNotNull(snapshot) { "Godot refused to read its Dictionary key" }.dictionaryVariantKey(supplied::getValue)
    } finally {
        slot.destroy()
    }
}

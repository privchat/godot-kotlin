package test.project

import godot.api.FileAccess
import godot.api.VariantType
import godot.scripting.ArrayDictionaryKey
import godot.scripting.DictionaryVariantKey
import godot.scripting.FileDictionarySnapshot
import godot.scripting.EmptyCallable
import godot.scripting.GodotSignal
import godot.scripting.PackedArray
import godot.scripting.RID
import godot.scripting.StringName
import godot.scripting.Node
import godot.scripting.NodePath
import godot.scripting.Vector2

class KotlinFileDictionaryKeys : Node() {
    fun copy_dictionary(source: String, target: String): Boolean {
        val input = FileAccess.open(this, source, FileAccess.ModeFlags.READ) ?: return false
        val dictionary = try {
            input.getVar() as? Map<*, *> ?: return false
        } finally {
            input.close()
            input.release()
        }
        val width = dictionary[Long.MIN_VALUE] == "min" && dictionary[Long.MAX_VALUE] == "max"
        val disjoint = dictionary[7L] == "integer" && dictionary[7.0] == "decimal" && dictionary["7"] == "text"
        val nested = ((dictionary["nested"] as? List<*>)?.singleOrNull() as? Map<*, *>)?.get(-9L) == "inside"
        val nil = dictionary.containsKey(0L) && dictionary[0L] == null
        val floats = dictionary["floats"] as? FileDictionarySnapshot ?: return false
        val floating = floats.keyType == VariantType.FLOAT && floats.valueType == VariantType.STRING &&
            floats[1.0000000000000002] == "precision" && floats[0.0] == "zero" && floats[-0.0] == "zero" &&
            floats.containsKey(0.0) && floats.containsKey(-0.0) && floats[Double.NaN] == "nan" &&
            floats[Double.POSITIVE_INFINITY] == "positive" && floats[Double.NEGATIVE_INFINITY] == "negative" &&
            floats.keys.filterIsInstance<Double>().any { it.toRawBits() == Long.MIN_VALUE } &&
            floats.keys.filterIsInstance<Double>().any { it.toRawBits() == 0x7ff8000000000001L } &&
            dictionary.containsKey(0.0) && dictionary.containsKey(-0.0) && dictionary[0.0] == null
        val arrayKeys = dictionary["array_keys"] as? FileDictionarySnapshot ?: return false
        val ordered = ArrayDictionaryKey(listOf(1, "雪", ArrayDictionaryKey(listOf(9L)), PackedArray.int32(listOf(2L))))
        val typed = arrayKeys.keys.filterIsInstance<ArrayDictionaryKey>().singleOrNull { it.elementType == VariantType.INT }
        val parent = arrayKeys.keys.filterIsInstance<ArrayDictionaryKey>().firstOrNull { it == ordered }
        val nestedType = (parent?.elements?.getOrNull(2) as? ArrayDictionaryKey)?.elementType
        val arrays = arrayKeys.keyType == VariantType.ARRAY && arrayKeys.valueType == VariantType.STRING &&
            arrayKeys[ordered] == "ordered" && nestedType == VariantType.INT && typed == ArrayDictionaryKey(listOf(3L, 4L)) &&
            arrayKeys[typed] == "typed" && arrayKeys[ArrayDictionaryKey(listOf(1L, null))] == "integer" &&
            arrayKeys[ArrayDictionaryKey(listOf(1.0, null))] == "float" &&
            arrayKeys[ArrayDictionaryKey(listOf(0.0))] == "zero" &&
            arrayKeys[ArrayDictionaryKey(listOf("id"))] == "text" &&
            arrayKeys[ArrayDictionaryKey(listOf(StringName("id")))] == "name"
        val dictionaryKeys = dictionary["dictionary_keys"] as? FileDictionarySnapshot ?: return false
        val first = DictionaryVariantKey.create(listOf("a" to 1L, "b" to 2L), VariantType.STRING, VariantType.INT)
        val reverse = DictionaryVariantKey.create(listOf("b" to 2L, "a" to 1L))
        val zero = DictionaryVariantKey.create(listOf("zero" to 0.0))
        val absent = DictionaryVariantKey.create(listOf("v" to null))
        val falseValue = DictionaryVariantKey.create(listOf("v" to false))
        val storedFirst = dictionaryKeys.keys.filterIsInstance<DictionaryVariantKey>().firstOrNull { it == first }
        val arrayValue = DictionaryVariantKey.create(
            listOf("array" to ArrayDictionaryKey(listOf(7L, 8L))),
            valueType = VariantType.ARRAY,
        )
        val childForward = DictionaryVariantKey.create(listOf("a" to 1L, "b" to 2L))
        val childReverse = DictionaryVariantKey.create(listOf("b" to 2L, "a" to 1L))
        val nestedForward = DictionaryVariantKey.create(listOf("child" to childForward))
        val nestedReverse = DictionaryVariantKey.create(listOf("child" to childReverse))
        val storedArray = dictionaryKeys.keys.filterIsInstance<DictionaryVariantKey>().firstOrNull { it == arrayValue }
        val storedNested = dictionaryKeys.keys.filterIsInstance<DictionaryVariantKey>().firstOrNull { it == nestedForward }
        val nestedArrayType = (storedArray?.entries?.singleOrNull()?.second as? ArrayDictionaryKey)?.elementType
        val nestedDictValue = storedNested?.entries?.singleOrNull()?.second as? DictionaryVariantKey
        val dictionaries = dictionaryKeys.keyType == VariantType.DICTIONARY && dictionaryKeys.valueType == VariantType.STRING &&
            dictionaryKeys[first] == "first" && dictionaryKeys[reverse] == "reverse" && first != reverse &&
            dictionaryKeys[absent] == "nil" && dictionaryKeys[falseValue] == "false" &&
            absent != falseValue && absent.hashCode() == falseValue.hashCode() && dictionaryKeys[zero] == "zero" &&
            storedFirst?.keyType == VariantType.STRING && storedFirst.valueType == VariantType.INT &&
            storedFirst.entries.map { it.first } == listOf("a", "b") &&
            dictionaryKeys[arrayValue] == "array_value" && storedArray?.valueType == VariantType.ARRAY &&
            nestedArrayType == VariantType.INT && dictionaryKeys[nestedForward] == "nested_forward" &&
            dictionaryKeys[nestedReverse] == "nested_reverse" && nestedForward != nestedReverse &&
            nestedDictValue?.keyType == VariantType.STRING && nestedDictValue.valueType == VariantType.INT
        val forwardArray = ArrayDictionaryKey(listOf(first))
        val reverseArray = ArrayDictionaryKey(listOf(reverse), VariantType.DICTIONARY)
        val absentArray = ArrayDictionaryKey(listOf(absent))
        val falseArray = ArrayDictionaryKey(listOf(falseValue))
        val arrayOfDictionaries = arrayKeys.keys.filterIsInstance<ArrayDictionaryKey>().firstOrNull { it == forwardArray }
        val mixed = arrayKeys[forwardArray] == "forward_dict" && arrayKeys[reverseArray] == "reverse_dict" &&
            forwardArray != reverseArray && arrayKeys[absentArray] == "nil_dict" && arrayKeys[falseArray] == "false_dict" &&
            absentArray != falseArray && absentArray.hashCode() == falseArray.hashCode() &&
            arrayOfDictionaries?.elementType == VariantType.DICTIONARY &&
            (arrayOfDictionaries.elements.singleOrNull() as? DictionaryVariantKey)?.valueType == VariantType.INT
        val integerInner = DictionaryVariantKey.createVariantEntries(
            listOf(1 to "integer", -2 to "negative"), VariantType.INT, VariantType.STRING,
        )
        val mixedInner = DictionaryVariantKey.createVariantEntries(
            listOf(true to "boolean", 1L to "integer", "1" to "text"),
        )
        val storedInteger = dictionaryKeys.keys.filterIsInstance<DictionaryVariantKey>().firstOrNull { it == integerInner }
        val innerKeys = dictionaryKeys[integerInner] == "typed_inner" && dictionaryKeys[mixedInner] == "mixed_inner" &&
            storedInteger?.keyType == VariantType.INT && storedInteger.variantEntries.map { it.first } == listOf(1L, -2L) &&
            runCatching { DictionaryVariantKey.createVariantEntries(listOf(1 to true), VariantType.BOOL) }.isFailure &&
            runCatching { DictionaryVariantKey.createVariantEntries(listOf(1 to true, 1L to false)) }.isFailure
        val floatInner = DictionaryVariantKey.createVariantEntries(
            listOf(0.0 to "zero", Double.POSITIVE_INFINITY to "infinite", 3.125 to "exact"), VariantType.FLOAT,
        )
        val vectorInner = DictionaryVariantKey.createVariantEntries(listOf(Vector2(1.25, -2.5) to "vector"), VariantType.VECTOR2)
        val pathInner = DictionaryVariantKey.createVariantEntries(listOf(NodePath("Root/Child:origin") to "path"), VariantType.NODE_PATH)
        val nanInner = DictionaryVariantKey.createVariantEntries(listOf(Double.NaN to "nan"), VariantType.FLOAT)
        val storedNan = dictionaryKeys.keys.filterIsInstance<DictionaryVariantKey>().firstOrNull { it == nanInner }
        val nanKeys = dictionaryKeys[nanInner] == "nan_inner" && storedNan?.keyType == VariantType.FLOAT &&
            (storedNan.variantEntries.single().first as? Double)?.toRawBits() == 0x7ff8000000000001L &&
            runCatching {
                val otherNan = Double.fromBits(0x7ff8000000000002L)
                DictionaryVariantKey.createVariantEntries(listOf(Double.NaN to "first", otherNan to "second"))
            }.isFailure
        val scalarKeys = dictionaryKeys[floatInner] == "float_inner" && dictionaryKeys[vectorInner] == "vector_inner" &&
            dictionaryKeys[pathInner] == "path_inner" &&
            runCatching { DictionaryVariantKey.createVariantEntries(listOf(true to Double.NaN)) }.isFailure
        val nameInner = DictionaryVariantKey.createVariantEntries(listOf(StringName("雪") to "name"), VariantType.STRING_NAME)
        val nestedKeyInner = DictionaryVariantKey.createVariantEntries(listOf(
            ArrayDictionaryKey(listOf("tag", 4L)) to "array",
            DictionaryVariantKey.createVariantEntries(listOf(2L to "two")) to "dictionary",
            PackedArray.int32(listOf(3, 5)).asDictionaryKey() to "packed",
            null to "nil",
        ))
        val storedName = dictionaryKeys.keys.filterIsInstance<DictionaryVariantKey>().firstOrNull { it == nameInner }
        val compoundKeys = dictionaryKeys[nestedKeyInner] == "compound_inner" && dictionaryKeys[nameInner] == "name_inner" &&
            storedName?.keyType == VariantType.STRING_NAME && storedName.variantEntries.single().first == StringName("雪") &&
            runCatching {
                DictionaryVariantKey.createVariantEntries(listOf("duplicate" to 1, StringName("duplicate") to 2))
            }.isFailure &&
            runCatching {
                DictionaryVariantKey.createVariantEntries(listOf(ArrayDictionaryKey(List(256) { it.toLong() }) to true))
            }.isFailure
        val ridDictionary = DictionaryVariantKey.createVariantEntries(listOf(RID(37) to RID(73)), VariantType.RID, VariantType.RID)
        val ridArray = ArrayDictionaryKey(listOf(RID(37), RID(73)), VariantType.RID)
        val ridKeys = arrayKeys[ridArray] == "rid_array" && dictionaryKeys[ridDictionary] == "rid_inner" &&
            arrayKeys[ArrayDictionaryKey(listOf(RID(73), RID(37)), VariantType.RID)] == null &&
            dictionaryKeys[DictionaryVariantKey.createVariantEntries(listOf(RID(37) to RID(74)), VariantType.RID, VariantType.RID)] == null &&
            runCatching { DictionaryVariantKey.createVariantEntries(listOf(37L to RID(73)), VariantType.RID, VariantType.RID) }.isFailure
        val signalArray = ArrayDictionaryKey(emptyList(), VariantType.SIGNAL)
        val callbackDictionary = DictionaryVariantKey.createVariantEntries(emptyList(), VariantType.CALLABLE, VariantType.SIGNAL)
        val emptyMeta = arrayKeys[signalArray] == "empty_signals" && dictionaryKeys[callbackDictionary] == "empty_callbacks" &&
            arrayKeys.keys.filterIsInstance<ArrayDictionaryKey>().single { it == signalArray }.elementType == VariantType.SIGNAL &&
            dictionaryKeys.keys.filterIsInstance<DictionaryVariantKey>().single { it == callbackDictionary }.keyType == VariantType.CALLABLE &&
            runCatching { ArrayDictionaryKey(listOf(false), VariantType.SIGNAL) }.isFailure
        val storedSignalArray = arrayKeys.keys.filterIsInstance<ArrayDictionaryKey>().singleOrNull { arrayKeys[it] == "signal_array" }
        val arrived = storedSignalArray?.elements?.firstOrNull() as? GodotSignal ?: return false
        val leaving = GodotSignal(arrived.objectId, "tree_exiting")
        val signalDictionary = DictionaryVariantKey.createVariantEntries(listOf(arrived to leaving), VariantType.SIGNAL, VariantType.SIGNAL)
        val signalKeys = !arrived.isNull && arrived.name == "ready" && dictionaryKeys[signalDictionary] == "signal_dict" &&
            arrayKeys[ArrayDictionaryKey(listOf(arrived, leaving), VariantType.SIGNAL)] == "signal_array" &&
            arrayKeys[ArrayDictionaryKey(listOf(leaving, arrived), VariantType.SIGNAL)] == null &&
            runCatching { ArrayDictionaryKey(listOf(GodotSignal(0, "ready")), VariantType.SIGNAL) }.isFailure
        val emptyCallableArray = ArrayDictionaryKey(listOf(EmptyCallable), VariantType.CALLABLE)
        val emptyCallableDictionary = DictionaryVariantKey.createVariantEntries(
            listOf(EmptyCallable to EmptyCallable), VariantType.CALLABLE, VariantType.CALLABLE,
        )
        val callableKeys = arrayKeys[emptyCallableArray] == "empty_callable_array" &&
            dictionaryKeys[emptyCallableDictionary] == "empty_callable_dict" &&
            arrayKeys[ArrayDictionaryKey(listOf(null))] != "empty_callable_array" &&
            runCatching { ArrayDictionaryKey(listOf(null), VariantType.CALLABLE) }.isFailure
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            return width && disjoint && nested && nil && floating && arrays && dictionaries && mixed && innerKeys && scalarKeys && compoundKeys && nanKeys && ridKeys && emptyMeta && signalKeys && callableKeys && output.storeVar(dictionary)
        } finally {
            output.close()
            output.release()
        }
    }

    fun debug_compound_dictionary_boundaries(): Boolean {
        val forward = DictionaryVariantKey.create(listOf("a" to 1L, "b" to 2L), VariantType.STRING, VariantType.INT)
        val reverse = DictionaryVariantKey.create(listOf("b" to 2L, "a" to 1L))
        val asArray = ArrayDictionaryKey(listOf(forward), VariantType.DICTIONARY)
        val mixed = linkedMapOf<Any, String>(
            forward to "forward", reverse to "reverse", asArray to "array",
            ArrayDictionaryKey(listOf(1L, null)) to "integer", ArrayDictionaryKey(listOf(1.0, null)) to "float",
        )
        val budgetEdge = mapOf(ArrayDictionaryKey(List(63) { 1L }, VariantType.INT) to "fits")
        val overItems = mapOf(ArrayDictionaryKey(List(64) { 1L }, VariantType.INT) to "over")
        val overText = mapOf(ArrayDictionaryKey(listOf("x".repeat(4097))) to "over")
        val invalidText = ArrayDictionaryKey(listOf("\uD800"))
        val aliased = linkedMapOf<Any, Long>(listOf("id") to 1L, ArrayDictionaryKey(listOf("id"), VariantType.STRING) to 2L)
        val liveObjects = ArrayDictionaryKey(listOf(this), VariantType.OBJECT)
        val liveSignals = mapOf(ArrayDictionaryKey(listOf(GodotSignal(instanceId, "ready"))) to "signal")
        return budgetEdge.size == 1 && mixed.size == 5 && overItems.size == 1 && overText.size == 1 &&
            invalidText.elements.size == 1 && aliased.size == 2 && liveObjects.elements.single() === this &&
            liveSignals.size == 1
    }

    fun rejects_key_writes(target: String): Boolean {
        val output = FileAccess.open(this, target, FileAccess.ModeFlags.WRITE) ?: return false
        try {
            val mutableSource = mutableListOf(1L, 2L)
            val key = ArrayDictionaryKey(mutableSource, VariantType.INT)
            mutableSource[0] = 99L
            (key.elements as? MutableList<Any?>)?.set(1, 99L)
            if (key.elements != listOf(1L, 2L)) return false
            val entries = mutableListOf<Pair<String, Any?>>("a" to 1L, "b" to 2L)
            val compound = DictionaryVariantKey.create(entries, VariantType.STRING, VariantType.INT)
            entries[0] = "changed" to 99L
            (compound.entries as? MutableList<Pair<String, Any?>>)?.set(1, "changed" to 99L)
            if (compound.entries != listOf("a" to 1L, "b" to 2L)) return false
            if (!output.storeVar(mapOf<Any, String>(-1 to "negative", "1" to "text", key to "array", compound to "dictionary"))) return false
            val before = output.getPosition()
            val wrongKind = runCatching { output.storeVar(listOf(mapOf(listOf(1L, 2L) to "unsupported"))) }.isFailure
            val duplicate = runCatching {
                output.storeVar(mapOf<Any, String>(1 to "narrow", 1L to "wide"))
            }.isFailure
            val duplicateWidth = runCatching {
                output.storeVar(mapOf<Any, String>(1.5f to "float", 1.5 to "double"))
            }.isFailure
            val duplicateZeros = runCatching {
                output.storeVar(mapOf<Any, String>(0.0 to "positive", -0.0 to "negative"))
            }.isFailure
            val duplicateNan = runCatching {
                output.storeVar(mapOf<Any, String>(Float.NaN to "single", Double.NaN to "double"))
            }.isFailure
            val sizeRefused = runCatching { ArrayDictionaryKey(List(257) { 0L }) }.isFailure
            val depthRefused = runCatching {
                var item = ArrayDictionaryKey(emptyList())
                repeat(4) { item = ArrayDictionaryKey(listOf(item)) }
            }.isFailure
            val invalidType = runCatching { ArrayDictionaryKey(listOf(1L), VariantType.STRING) }.isFailure
            val nanRefused = runCatching { ArrayDictionaryKey(listOf(Double.NaN)) }.isFailure
            val oversizedDictionary = runCatching {
                DictionaryVariantKey.create(List(129) { index -> "$index" to index })
            }.isFailure
            val mismatchedDictionary = runCatching {
                DictionaryVariantKey.create(listOf("a" to 1L), valueType = VariantType.STRING)
            }.isFailure
            val nonreflexiveDictionary = runCatching { DictionaryVariantKey.create(listOf("a" to Double.NaN)) }.isFailure
            val duplicateDictionary = runCatching { DictionaryVariantKey.create(listOf("a" to 1L, "a" to 2L)) }.isFailure
            val exhaustedDictionary = runCatching {
                DictionaryVariantKey.create(listOf("a" to ArrayDictionaryKey(List(256) { 0L })))
            }.isFailure
            val deepDictionary = runCatching {
                var item = DictionaryVariantKey.create(emptyList())
                repeat(4) { item = DictionaryVariantKey.create(listOf("child" to item)) }
            }.isFailure
            val oversizedText = runCatching {
                DictionaryVariantKey.create(listOf("a" to ArrayDictionaryKey(listOf("x".repeat(1025)))))
            }.isFailure
            val tooManyCombined = runCatching {
                val child = DictionaryVariantKey.create(listOf("wide" to ArrayDictionaryKey(List(255) { 1L })))
                ArrayDictionaryKey(listOf(child))
            }.isFailure
            val tooDeepCombined = runCatching {
                val child = DictionaryVariantKey.create(listOf("a" to ArrayDictionaryKey(listOf(ArrayDictionaryKey(emptyList())))))
                ArrayDictionaryKey(listOf(ArrayDictionaryKey(listOf(child))))
            }.isFailure
            return wrongKind && duplicate && duplicateWidth && duplicateZeros && duplicateNan &&
                sizeRefused && depthRefused && invalidType && nanRefused && oversizedDictionary &&
                mismatchedDictionary && nonreflexiveDictionary && duplicateDictionary && exhaustedDictionary &&
                deepDictionary && oversizedText && tooManyCombined && tooDeepCombined && output.getPosition() == before
        } finally {
            output.close()
            output.release()
        }
    }

    fun rejects_key_reads(source: String): Boolean {
        val input = FileAccess.open(this, source, FileAccess.ModeFlags.READ) ?: return false
        try {
            for (tail in listOf("compound", "nan", "oversize", "dictionary_nested", "dictionary_text")) {
                if (!runCatching { input.getVar() }.isFailure || input.getVar() != tail) return false
            }
            return true
        } finally {
            input.close()
            input.release()
        }
    }
}

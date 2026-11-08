package godot.scripting

/** An owned snapshot for a Kotlin script method's Godot PackedByteArray parameter or result. */
class PackedByteArray(values: List<UByte>) {
    val values: List<UByte> = values.toList()
}

/** An owned snapshot for a Kotlin script method's Godot PackedInt32Array parameter or result. */
class PackedInt32Array(values: List<Int>) {
    val values: List<Int> = values.toList()
}

/** An owned snapshot for a Kotlin script method's Godot PackedVector2Array parameter or result. */
class PackedVector2Array(values: List<Vector2>) {
    val values: List<Vector2> = values.toList()
}

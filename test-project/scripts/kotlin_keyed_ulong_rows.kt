package test.project

import godot.api.GodotError
import godot.api.KeyModifierMask
import godot.api.Resource
import godot.scripting.Export

class KotlinKeyedULongRows : Resource() {
    fun kotlin_state(): String = "script=KeyedULongRows"

    @Export(exactInt64Inspector = true)
    var signedRows: Map<Short, List<ULong>> = mapOf((-32768).toShort() to listOf(18446744073709551615uL))

    @Export(exactInt64Inspector = true)
    var nullableSignedRows: Map<Short, List<ULong?>> = mapOf((-32768).toShort() to listOf(null))

    fun echo_signedRows(value: Map<Short, List<ULong>>): Map<Short, List<ULong>> = value
    fun echo_nullable_signedRows(value: Map<Short, List<ULong?>>): Map<Short, List<ULong?>> = value
    fun lookup_signedRows(key: Short): List<Long> = signedRows[key].orEmpty().map(ULong::toLong)

    @Export(exactInt64Inspector = true)
    var boundedRows: Map<UInt, List<ULong>> = mapOf(4294967295u to listOf(18446744073709551615uL))

    @Export(exactInt64Inspector = true)
    var nullableBoundedRows: Map<UInt, List<ULong?>> = mapOf(4294967295u to listOf(null))

    fun echo_boundedRows(value: Map<UInt, List<ULong>>): Map<UInt, List<ULong>> = value
    fun echo_nullable_boundedRows(value: Map<UInt, List<ULong?>>): Map<UInt, List<ULong?>> = value
    fun lookup_boundedRows(key: UInt): List<Long> = boundedRows[key].orEmpty().map(ULong::toLong)

    @Export(exactInt64Inspector = true)
    var errorRows: Map<GodotError, List<ULong>> = mapOf(GodotError.ERR_BUSY to listOf(18446744073709551615uL))

    @Export(exactInt64Inspector = true)
    var nullableErrorRows: Map<GodotError, List<ULong?>> = mapOf(GodotError.ERR_BUSY to listOf(null))

    fun echo_errorRows(value: Map<GodotError, List<ULong>>): Map<GodotError, List<ULong>> = value
    fun echo_nullable_errorRows(value: Map<GodotError, List<ULong?>>): Map<GodotError, List<ULong?>> = value
    fun lookup_errorRows(key: GodotError): List<Long> = errorRows[key].orEmpty().map(ULong::toLong)

    @Export(exactInt64Inspector = true)
    var modifierRows: Map<KeyModifierMask, List<ULong>> = mapOf(KeyModifierMask.MASK_SHIFT to listOf(18446744073709551615uL))

    @Export(exactInt64Inspector = true)
    var nullableModifierRows: Map<KeyModifierMask, List<ULong?>> = mapOf(KeyModifierMask.MASK_SHIFT to listOf(null))

    fun echo_modifierRows(value: Map<KeyModifierMask, List<ULong>>): Map<KeyModifierMask, List<ULong>> = value
    fun echo_nullable_modifierRows(value: Map<KeyModifierMask, List<ULong?>>): Map<KeyModifierMask, List<ULong?>> = value
    fun lookup_modifierRows(key: KeyModifierMask): List<Long> = modifierRows[key].orEmpty().map(ULong::toLong)
}

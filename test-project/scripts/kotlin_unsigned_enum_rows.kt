package test.project

import godot.api.GodotError
import godot.api.KeyModifierMask
import godot.api.Resource
import godot.scripting.Export

class KotlinUnsignedEnumRows : Resource() {
    fun kotlin_state(): String = "script=UnsignedEnumRows"

    @Export(exactInt64Inspector = true)
    var errorRows: Map<ULong, List<GodotError>> =
        mapOf(18446744073709551615uL to listOf(GodotError.ERR_BUSY), 0uL to listOf())

    @Export(exactInt64Inspector = true)
    var nullableErrorRows: Map<ULong, List<GodotError?>> =
        mapOf(18446744073709551615uL to listOf(GodotError.ERR_BUSY, null))

    @Export(exactInt64Inspector = true)
    var modifierRows: Map<ULong, List<KeyModifierMask>> =
        mapOf(18446744073709551615uL to listOf(KeyModifierMask.MASK_SHIFT or KeyModifierMask.MASK_CTRL), 0uL to listOf())

    @Export(exactInt64Inspector = true)
    var nullableModifierRows: Map<ULong, List<KeyModifierMask?>> =
        mapOf(18446744073709551615uL to listOf(KeyModifierMask.MASK_SHIFT or KeyModifierMask.MASK_CTRL, null))

    @Export(exactInt64Inspector = true)
    var nilOnlyModifiers: Map<ULong, List<KeyModifierMask?>> = mapOf(18446744073709551615uL to listOf(null))

    fun echo_errorRows(value: Map<ULong, List<GodotError>>): Map<ULong, List<GodotError>> = value
    fun echo_nullable_errorRows(value: Map<ULong, List<GodotError?>>): Map<ULong, List<GodotError?>> = value
    fun echo_modifierRows(value: Map<ULong, List<KeyModifierMask>>): Map<ULong, List<KeyModifierMask>> = value
    fun echo_nullable_modifierRows(value: Map<ULong, List<KeyModifierMask?>>): Map<ULong, List<KeyModifierMask?>> = value
    fun lookup_errorRows(keyBits: Long): List<GodotError> = errorRows[keyBits.toULong()].orEmpty()
    fun lookup_modifierRows(keyBits: Long): List<KeyModifierMask> = modifierRows[keyBits.toULong()].orEmpty()
}

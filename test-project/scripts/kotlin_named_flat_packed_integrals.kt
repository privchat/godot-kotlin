package test.project

import godot.api.GLTFState
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedByteArray
import godot.scripting.PackedInt32Array
import godot.scripting.PackedInt64Array
import godot.scripting.StringName

class KotlinNamedFlatPackedIntegrals : Resource() {
    @Export var chunks: Map<StringName, PackedByteArray> = mapOf()
    @Export var indices: Map<StringName, PackedInt32Array> = mapOf()
    @Export var identifiers: Map<StringName, PackedInt64Array> = mapOf()

    fun echo_chunks(input: Map<StringName, PackedByteArray>): Map<StringName, PackedByteArray> = input
    fun echo_indices(input: Map<StringName, PackedInt32Array>): Map<StringName, PackedInt32Array> = input
    fun echo_identifiers(input: Map<StringName, PackedInt64Array>): Map<StringName, PackedInt64Array> = input

    fun apply_chunk(state: GLTFState, name: StringName): Boolean {
        val chunk = chunks[name] ?: return false
        state.setBuffers(listOf(chunk.values.map(UByte::toLong)))
        return true
    }

    fun invalid_identifiers(): Map<StringName, PackedInt64Array> =
        mapOf(StringName("a".repeat(257)) to PackedInt64Array(listOf(Long.MAX_VALUE)))
}

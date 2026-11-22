package test.project

import godot.api.GLTFState
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedByteArray

class KotlinPackedByteRows : Resource() {
    @Export var chunks: List<PackedByteArray> = listOf()

    fun kotlin_state(): String = "script=KotlinPackedByteRows"

    fun echo_chunks(input: List<PackedByteArray>): List<PackedByteArray> = input

    fun apply_chunks(target: GLTFState) {
        target.setBuffers(chunks.map { row -> row.values.map { it.toLong() } })
    }

    fun oversized_chunks(): List<PackedByteArray> = List(257) { PackedByteArray(emptyList()) }
}

package test.project

import godot.api.GLTFState
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedByteArray

class KotlinPackedByteRows : Resource() {
    @Export var chunks: List<PackedByteArray> = listOf()
    @Export var chunksByName: Map<String, PackedByteArray> = mapOf()

    fun kotlin_state(): String = "script=KotlinPackedByteRows"

    fun echo_chunks(input: List<PackedByteArray>): List<PackedByteArray> = input

    fun apply_chunks(target: GLTFState) {
        target.setBuffers(chunks.map { row -> row.values.map { it.toLong() } })
    }

    fun echo_named_chunks(input: Map<String, PackedByteArray>): Map<String, PackedByteArray> = input

    fun apply_named_chunks(target: GLTFState, order: List<String>): Boolean {
        if (order.size > chunksByName.size || order.toSet().size != order.size) return false
        val buffers = order.map { name ->
            val chunk = chunksByName[name] ?: return false
            chunk.values.map { it.toLong() }
        }
        target.setBuffers(buffers)
        return true
    }

    fun oversized_named_chunks(): Map<String, PackedByteArray> =
        (0..256).associate { it.toString() to PackedByteArray(emptyList()) }

    fun oversized_chunks(): List<PackedByteArray> = List(257) { PackedByteArray(emptyList()) }
}

package test.project

import godot.api.GLTFState
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedByteArray

class KotlinGroupedBinaryChunks : Resource() {
    @Export var groups: Map<String, List<PackedByteArray>> = mapOf()

    fun echo_groups(input: Map<String, List<PackedByteArray>>): Map<String, List<PackedByteArray>> = input

    fun apply_group(state: GLTFState, name: String): Boolean {
        val rows = groups[name] ?: return false
        state.setBuffers(rows.map { row -> row.values.map { it.toLong() } })
        return true
    }
}

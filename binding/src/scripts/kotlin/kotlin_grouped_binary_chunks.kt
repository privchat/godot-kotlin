package test.project

import godot.api.GLTFState
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedByteArray
import godot.scripting.StringName

class KotlinGroupedBinaryChunks : Resource() {
    @Export var groups: Map<String, List<PackedByteArray>> = mapOf()

    @Export var nameGroups: Map<StringName, List<PackedByteArray>> = mapOf()

    fun echo_name_groups(input: Map<StringName, List<PackedByteArray>>): Map<StringName, List<PackedByteArray>> = input

    fun apply_name_group(state: GLTFState, name: StringName): Boolean {
        return applyBuffers(state, nameGroups[name] ?: return false)
    }

    fun echo_groups(input: Map<String, List<PackedByteArray>>): Map<String, List<PackedByteArray>> = input

    fun apply_group(state: GLTFState, name: String): Boolean {
        return applyBuffers(state, groups[name] ?: return false)
    }

    private fun applyBuffers(state: GLTFState, rows: List<PackedByteArray>): Boolean {
        state.setBuffers(rows.map { row -> row.values.map { it.toLong() } })
        return true
    }
}

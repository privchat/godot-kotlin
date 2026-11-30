package test.project

import godot.api.Gradient
import godot.api.Resource
import godot.scripting.Export
import godot.scripting.PackedColorArray

class KotlinGroupedPalettes : Resource() {
    @Export var palettes: Map<String, List<PackedColorArray>> = mapOf()

    fun echo_palettes(input: Map<String, List<PackedColorArray>>): Map<String, List<PackedColorArray>> = input

    fun apply_palette(gradient: Gradient, group: String, index: Int): Boolean {
        val palette = palettes[group]?.getOrNull(index) ?: return false
        if (palette.values.size < 2 || palette.values.size.toLong() != gradient.getPointCount()) return false
        gradient.colors = palette.values
        return true
    }
}

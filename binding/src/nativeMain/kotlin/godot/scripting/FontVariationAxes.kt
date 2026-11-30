package godot.scripting

/**
 * OpenType axes reported by `TextServerExtension._font_supported_variation_list`.
 * Tags use the signed 32-bit representation of the four-byte OpenType identifier.
 * The binding returns an empty dictionary for duplicate tags, inverted bounds,
 * defaults outside the interval, or snapshots containing more than 256 axes.
 */
class FontVariationAxes(axes: List<Axis>) {
    val axes: List<Axis> = axes.toList()

    data class Axis(val tag: Int, val minimum: Int, val maximum: Int, val default: Int)
}

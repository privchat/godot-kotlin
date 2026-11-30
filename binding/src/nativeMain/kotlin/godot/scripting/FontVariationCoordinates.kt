package godot.scripting

/** Coordinates passed through TextServerExtension's get/set variation coordinates callbacks. */
class FontVariationCoordinates(tags: Map<Long, Coordinate> = emptyMap(), names: Map<String, Coordinate> = emptyMap()) {
    /** Keeps Godot integer and floating-point coordinates distinct. */
    sealed interface Coordinate {
        data class Integer(val value: Long) : Coordinate
        data class Floating(val value: Double) : Coordinate
    }

    val tags: Map<Long, Coordinate> = tags.toMap()
    val names: Map<String, Coordinate> = names.toMap()
}

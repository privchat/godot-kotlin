package godot.scripting

/**
 * Ordered format descriptors returned by a custom `CameraFeed._get_formats()`.
 *
 * Width and height are positive pixel counts. The nonblank format identifier can have at most
 * 64 characters. Supply a positive numerator and denominator together, or omit both. The
 * engine-facing boundary publishes at most 256 records and publishes no records for an
 * invalid descriptor list. It does not open a device or interpret the format identifier.
 */
class CameraFeedFormats(formats: List<Format>) {
    val formats: List<Format> = formats.toList()

    data class Format(
        val width: Int,
        val height: Int,
        val format: String,
        val frameNumerator: Int? = null,
        val frameDenominator: Int? = null,
    )
}

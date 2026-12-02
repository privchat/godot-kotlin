package godot.scripting

import godot.api.Image

/**
 * Images for one `Texture3D._get_data` call, in the texture's native slice order.
 *
 * Each [Slice] configures a new borrowed Image. Godot owns the accepted array after return.
 * A declined or invalid slice discards the entire batch and releases every temporary image.
 */
class TextureVolumeImages(slices: List<Slice>) {
    internal val slices = slices.toList()

    class Slice(
        val width: Int,
        val height: Int,
        val format: Image.Format,
        val useMipmaps: Boolean = false,
        internal val configure: (Image) -> Boolean = { true },
    ) {
        // Native Image::MAX_WIDTH, MAX_HEIGHT and MAX_PIXELS at the pinned engine revision.
        internal fun validGeometry(): Boolean =
            width in 1..(1 shl 24) && height in 1..(1 shl 24) &&
                width.toLong() * height <= 268_435_456L && format.value in 0L until Image.Format.MAX.value
    }
}

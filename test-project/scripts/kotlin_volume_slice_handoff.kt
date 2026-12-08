package test.project

import godot.api.Image
import godot.api.Texture3D
import godot.scripting.Color
import godot.scripting.TextureVolumeImages

class KotlinVolumeSliceHandoff : Texture3D() {
    private var mode = 0L
    private val ids = mutableListOf<Long>()

    fun configure_slices(nextMode: Long) { mode = nextMode }
    fun slice_ids(): List<Long> = ids.toList()

    fun _get_width(): Long = 4L
    fun _get_height(): Long = 2L
    fun _get_depth(): Long = 2L
    fun _get_format(): Image.Format = Image.Format.RGBA8
    fun _has_mipmaps(): Boolean = false

    fun _get_data(): TextureVolumeImages {
        ids.clear()
        return TextureVolumeImages(listOf(
            slice(Color(1.0, 0.0, 0.0, 1.0), true),
            slice(Color(0.0, 1.0, 0.0, 1.0), mode != 1L),
        ))
    }

    private fun slice(color: Color, accept: Boolean): TextureVolumeImages.Slice =
        TextureVolumeImages.Slice(4, 2, Image.Format.RGBA8) { image ->
            ids.add(image.instanceId)
            image.fill(color)
            accept
        }
}

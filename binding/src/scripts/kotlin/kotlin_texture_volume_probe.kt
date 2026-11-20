package test.project

import godot.api.Image
import godot.api.Texture3D
import godot.scripting.Color

class KotlinTextureVolumeProbe : Texture3D() {
    fun _get_width(): Long = 4L
    fun _get_height(): Long = 2L
    fun _get_depth(): Long = 2L
    fun _get_format(): Image.Format = Image.Format.RGBA8
    fun _has_mipmaps(): Boolean = false

    fun _get_data(): List<Image> {
        val first = Image.create(this, 4L, 2L, false, Image.Format.RGBA8) ?: return emptyList()
        val second = Image.create(this, 4L, 2L, false, Image.Format.RGBA8) ?: return emptyList()
        first.fill(Color(1.0, 0.0, 0.0, 1.0))
        second.fill(Color(0.0, 1.0, 0.0, 1.0))
        return listOf(first, second)
    }

    fun kotlin_state(): String = "script=KotlinTextureVolumeProbe"
}

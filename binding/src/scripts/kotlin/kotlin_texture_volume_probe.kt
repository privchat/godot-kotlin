package test.project

import godot.api.Image
import godot.api.Texture3D
import godot.scripting.Color

class KotlinTextureVolumeProbe : Texture3D() {
    private var fixture_width = 4L
    private var fixture_height = 2L
    private var fixture_depth = 2L

    private var fixture_format = Image.Format.RGBA8.value

    fun kotlin_set_fixture_format(value: Long) { fixture_format = value }

    fun kotlin_set_fixture_dimensions(first: Long, second: Long, third: Long) {
        fixture_width = first
        fixture_height = second
        fixture_depth = third
    }

    fun _get_width(): Long = fixture_width
    fun _get_height(): Long = fixture_height
    fun _get_depth(): Long = fixture_depth
    fun _get_format(): Image.Format = Image.Format(fixture_format)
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

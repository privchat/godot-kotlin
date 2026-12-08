package test.project

import godot.api.Image
import godot.api.TextureLayered
import godot.scripting.Color
import godot.scripting.TextureImageHandoff

class KotlinTextureLayeredProbe : TextureLayered() {
    private var fixture_width = 4L
    private var fixture_height = 4L
    private var fixture_layers = 6L

    private var fixture_format = Image.Format.RGBA8.value

    fun kotlin_set_fixture_format(value: Long) { fixture_format = value }

    private var fixture_layered_type = TextureLayered.LayeredType.CUBEMAP.value

    fun kotlin_set_fixture_layered_type(value: Long) { fixture_layered_type = value }

    fun kotlin_set_fixture_dimensions(first: Long, second: Long, third: Long) {
        fixture_width = first
        fixture_height = second
        fixture_layers = third
    }

    fun _get_width(): Long = fixture_width
    fun _get_height(): Long = fixture_height
    fun _get_layers(): Long = fixture_layers
    fun _get_layered_type(): TextureLayered.LayeredType = TextureLayered.LayeredType(fixture_layered_type)
    fun _get_format(): Image.Format = Image.Format(fixture_format)
    fun _has_mipmaps(): Boolean = false

    fun _get_layer_data(layer: Long): TextureImageHandoff? {
        if (layer !in 0L..5L) return null
        val face = Image.create(this, 4L, 4L, false, Image.Format.RGBA8) ?: return null
        face.fill(if (layer % 2L == 0L) Color(0.0, 0.0, 1.0, 1.0) else Color(1.0, 1.0, 0.0, 1.0))
        return TextureImageHandoff(face)
    }

    fun kotlin_state(): String = "script=KotlinTextureLayeredProbe"
}

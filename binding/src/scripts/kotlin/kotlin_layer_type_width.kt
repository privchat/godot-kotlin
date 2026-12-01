package test.project

import godot.api.TextureLayered

class KotlinLayerTypeWidth : TextureLayered() {
    private var kind = 0L

    fun kotlin_reply(value: Long) {
        kind = value
    }

    fun _get_layered_type(): Long = kind
}

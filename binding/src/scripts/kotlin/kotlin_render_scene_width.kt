package test.project

import godot.api.RenderSceneDataExtension

class KotlinRenderSceneWidth : RenderSceneDataExtension() {
    private var count = 0L

    fun kotlin_reply(value: Long) {
        count = value
    }

    fun _get_view_count(): Long = count
}

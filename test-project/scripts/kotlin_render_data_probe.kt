package test.project

import godot.api.RenderDataExtension
import godot.api.RenderSceneBuffers
import godot.api.RenderSceneData
import godot.scripting.RID

class KotlinRenderDataProbe : RenderDataExtension() {
    private var buffers: RenderSceneBuffers? = null
    private var scene: RenderSceneData? = null
    private var environment = RID(0L)
    private var camera = RID(0L)

    fun kotlin_offer(
        nextBuffers: RenderSceneBuffers?,
        nextScene: RenderSceneData?,
        nextEnvironment: RID,
        nextCamera: RID,
    ) {
        buffers = nextBuffers
        scene = nextScene
        environment = nextEnvironment
        camera = nextCamera
    }

    fun kotlin_verify_bound_getters(): Boolean {
        val result = getRenderSceneBuffers(this) ?: return false
        return try {
            result.ownsReference && result.instanceId == buffers?.instanceId &&
                getRenderSceneData()?.instanceId == scene?.instanceId &&
                getEnvironment() == environment && getCameraAttributes() == camera
        } finally {
            result.release()
        }
    }

    fun _get_render_scene_buffers(): RenderSceneBuffers? = buffers

    fun _get_render_scene_data(): RenderSceneData? = scene

    fun _get_environment(): RID = environment

    fun _get_camera_attributes(): RID = camera
}

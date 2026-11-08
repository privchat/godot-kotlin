package test.project

import godot.api.Resource
import godot.scripting.RID

class KotlinResourceLifecycle : Resource() {
    private var setupScene = 0L
    private var resets = 0L
    private var cachedPath = ""
    private var resourceId = RID(0L)

    fun kotlin_state(): String = "script=KotlinResourceLifecycle"

    fun _setup_local_to_scene() {
        setupScene = getLocalScene()?.instanceId ?: 0L
    }

    fun _reset_state() {
        resets += 1L
    }

    fun _set_path_cache(path: String) {
        cachedPath = path
    }

    fun _get_rid(): RID = resourceId

    fun kotlin_set_rid(value: RID) {
        resourceId = value
    }

    fun kotlin_scene_id(): Long = setupScene

    fun kotlin_reset_count(): Long = resets

    fun kotlin_cached_path(): String = cachedPath
}

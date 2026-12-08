package test.project

import godot.api.FileAccess
import godot.api.GodotError
import godot.api.Resource
import godot.api.ResourceFormatSaver
import godot.scripting.StringName

class KotlinResourceSaverErrors : ResourceFormatSaver() {
    private var reply = 0L
    private var trace = ""

    fun configure_saver_reply(value: Long) {
        reply = value
        trace = ""
    }

    fun saver_trace(): String = trace

    fun _recognize(resource: Resource): Boolean = true

    fun _recognize_path(resource: Resource, path: String): Boolean = path.endsWith(".kerrprobe")

    fun _get_recognized_extensions(resource: Resource): List<StringName> =
        if (resource.resourceName == "stored α") listOf(StringName("kerrprobe"), StringName("kerrbackup"))
        else emptyList()

    fun _save(resource: Resource, path: String, flags: Int): GodotError {
        trace = "save:${resource.resourceName}:$flags"
        if (reply == GodotError.OK.value) {
            val file = FileAccess.open(this, path, FileAccess.ModeFlags.WRITE) ?: return GodotError.ERR_CANT_OPEN
            file.storeString(resource.resourceName)
            file.close()
        }
        return GodotError(reply)
    }

    fun _set_uid(path: String, uid: Long): Long {
        trace = "uid:$uid"
        return reply
    }
}

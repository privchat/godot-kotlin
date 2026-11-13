// P5-306 (matrix 1.15) — ResourceFormatSaver virtuals through the engine's public callers. `ResourceSaver.save`
// asks `_recognize` then `_recognize_path` then `_save` (core/io/resource_saver.cpp:113-129); `get_recognized_extensions`
// asks `_get_recognized_extensions` (:66); `set_uid` asks `_set_uid` (:54). A user script answers them through the
// generic script-table dispatch. `_save` returns GodotError: OK writes the file, ERR_UNAVAILABLE is the return refusal
// the engine propagates as the save result (resource_saver.cpp:129/154, silent). `accept=false` makes `_recognize`
// decline so the saver is skipped (resource_saver.cpp:113). The Resource argument is borrowed; the driver owns it.
package test.project

import godot.api.FileAccess
import godot.api.GodotError
import godot.api.Resource
import godot.api.ResourceFormatSaver
import godot.scripting.PackedStringArray

class KotlinResourceSaver : ResourceFormatSaver() {
    var accept = true
    var failSave = false
    var recognizeCalls = 0L
    var recognizePathCalls = 0L
    var extensionsCalls = 0L
    var saveCalls = 0L
    var setUidCalls = 0L
    var lastFlags = -1L
    var lastUid = -1L
    var lastSavedPath = ""
    var wrote = false

    fun kotlin_set_accept(value: Boolean) {
        accept = value
    }

    fun kotlin_set_fail_save(value: Boolean) {
        failSave = value
    }

    fun kotlin_state(): String =
        "script=KotlinResourceSaver accept=$accept fail_save=$failSave recognize=$recognizeCalls " +
            "recognize_path=$recognizePathCalls extensions=$extensionsCalls save=$saveCalls set_uid=$setUidCalls " +
            "flags=$lastFlags uid=$lastUid saved_path=$lastSavedPath wrote=$wrote"

    fun _recognize(resource: Resource): Boolean {
        recognizeCalls++
        return accept
    }

    fun _recognize_path(resource: Resource, path: String): Boolean {
        recognizePathCalls++
        return accept && path.endsWith(".kres")
    }

    fun _get_recognized_extensions(resource: Resource): PackedStringArray {
        extensionsCalls++
        return PackedStringArray(listOf("kres"))
    }

    fun _save(resource: Resource, path: String, flags: Int): GodotError {
        saveCalls++
        lastFlags = flags.toLong()
        lastSavedPath = path
        if (!accept || failSave) return GodotError.ERR_UNAVAILABLE
        val file = FileAccess.open(this, path, FileAccess.ModeFlags.WRITE)
        if (file == null) return GodotError.ERR_CANT_OPEN
        file.storeString("kotlin-saved:${resource.resourceName}")
        file.close()
        wrote = true
        return GodotError.OK
    }

    fun _set_uid(path: String, uid: Long): GodotError {
        setUidCalls++
        lastUid = uid
        return if (accept) GodotError.OK else GodotError.ERR_UNAVAILABLE
    }
}
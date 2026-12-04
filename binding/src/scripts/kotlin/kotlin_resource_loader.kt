// P5-306 (matrix 1.15) — ResourceFormatLoader virtuals reached through the engine's own public callers, not called
// from Kotlin. A user script (this class, mounted with set_script) answers the virtuals through the same generic
// script-table dispatch as every other override; the binding's hand-written KotlinFormatLoader is a different
// mechanism (explicit native virtual table) and is not what this proves. `ResourceLoader.load` asks `_recognize_path`
// then `_load` (core/io/resource_loader.cpp:285-291); `exists` asks `_recognize_path`+`_exists` (:1257-1263);
// `get_resource_type` asks `_get_resource_type` (:1390); `get_recognized_extensions_for_type` asks `_handles_type`+
// `_get_recognized_extensions`; `get_dependencies` asks `_get_dependencies` (:1354). `_get_resource_uid` is declared
// and dispatch-capable but its only script caller `ResourceLoader.get_resource_uid` is editor-gated (:1414-1416
// returns get_path_id when !is_editor_hint), so it is a measured bounded boundary in this game-mode run, not driven.
// `accept` lets the driver make the loader decline a path so the bool returns are proven to be
// honored (silent query APIs, no failed-load print). `_load` hands back a Resource the engine adopts as Ref<Resource>.
package test.project

import godot.api.FileAccess
import godot.api.GodotError
import godot.api.ResourceFormatLoader
import godot.api.Thread
import godot.api.asResource
import godot.scripting.Godot
import godot.scripting.ResourceLoadHandoff
import godot.scripting.StringName
import godot.scripting.Tool
import kotlin.concurrent.AtomicLong

@Tool
class KotlinResourceLoader : ResourceFormatLoader() {
    var accept = true
    var recognizePathCalls = 0L
    var handlesTypeCalls = 0L
    var existsCalls = 0L
    var getResourceTypeCalls = 0L
    var recognizedExtensionsCalls = 0L
    var dependenciesCalls = 0L
    private val resourceScriptClassCalls = AtomicLong(0L)
    private var dependencyRenames = 0L
    var resourceUidCalls = 0L
    var loadCalls = 0L
    var lastAddTypes = false
    var lastCacheMode = -1L
    var lastUseSubThreads = false
    var lastOriginalPath = ""
    var loadedName = ""

    fun kotlin_set_accept(value: Boolean) {
        accept = value
    }

    fun kotlin_state(): String =
        "script=KotlinResourceLoader accept=$accept recognize_path=$recognizePathCalls handles_type=$handlesTypeCalls " +
            "exists=$existsCalls get_resource_type=$getResourceTypeCalls recognized_extensions=$recognizedExtensionsCalls " +
            "dependencies=$dependenciesCalls resource_uid=$resourceUidCalls load=$loadCalls " +
            "add_types=$lastAddTypes cache_mode=$lastCacheMode sub_threads=$lastUseSubThreads " +
            "original_path=$lastOriginalPath loaded_name=$loadedName"

    fun _get_recognized_extensions(): List<String> {
        recognizedExtensionsCalls++
        return listOf("kres")
    }

    fun _handles_type(type: StringName): Boolean {
        handlesTypeCalls++
        return accept && (type == StringName("Resource") || type == StringName("KotlinResource"))
    }

    fun _recognize_path(path: String, type: StringName): Boolean {
        recognizePathCalls++
        return accept && path.endsWith(".kres")
    }

    fun _exists(path: String): Boolean {
        existsCalls++
        return accept && path.endsWith(".kres")
    }

    fun _get_resource_type(path: String): String {
        getResourceTypeCalls++
        return if (accept && path.endsWith(".kres")) "Resource" else ""
    }

    fun kotlin_resource_script_class_calls(): Long = resourceScriptClassCalls.value

    fun _get_resource_script_class(path: String): String {
        if (path != "res://kotlin_resource_script_class_probe.kres") return ""
        resourceScriptClassCalls.incrementAndGet()
        return "KotlinResource"
    }

    fun _get_classes_used(path: String): List<StringName> =
        if (path == "res://profile_class_witness.kres") listOf(StringName("Gradient"), StringName("Curve"))
        else emptyList()

    private var fixtureUid = -1L

    fun kotlin_set_fixture_uid(value: Long) {
        fixtureUid = value
    }

    fun _get_resource_uid(path: String): Long {
        resourceUidCalls++
        if (path == "res://custom-uid.kres") return fixtureUid
        return if (accept && path.endsWith(".kres") &&
            path != "res://kotlin_resource_script_class_probe.kres" &&
            path != "res://profile_class_witness.kres" && path != "res://dependency_owner.kres"
        ) 424242L else -1L
    }

    fun _get_dependencies(path: String, addTypes: Boolean): List<String> {
        dependenciesCalls++
        lastAddTypes = addTypes
        if (accept && path == "res://dependency_owner.kres") {
            val dependency = FileAccess.getFileAsString(path)
            return if (dependency.isEmpty()) emptyList() else listOf(dependency)
        }
        return if (accept && path.endsWith(".kres")) listOf("res://dep_a.kres", "res://dep_b.kres") else emptyList()
    }

    private var dependencyRenameResult: Long? = null

    fun kotlin_set_dependency_rename_result(result: Long) {
        dependencyRenameResult = result
    }

    fun _rename_dependencies(path: String, remaps: Map<String, String>): Long {
        if (!accept || path != "res://dependency_owner.kres") return GodotError.ERR_UNAVAILABLE.value
        dependencyRenameResult?.let { return it }
        val before = FileAccess.getFileAsString(path)
        val after = remaps[before] ?: return GodotError.OK.value
        val file = FileAccess.open(this, path, FileAccess.ModeFlags.WRITE) ?: return GodotError.ERR_CANT_OPEN.value
        val saved = file.storeString(after)
        file.close()
        file.release()
        if (!saved) return GodotError.ERR_FILE_CANT_WRITE.value
        dependencyRenames += 1
        return GodotError.OK.value
    }

    fun kotlin_dependency_renames(): Long = dependencyRenames

    private val rejectedHandoffId = AtomicLong(0L)
    private val rejectedOnWorker = AtomicLong(0L)

    fun kotlin_handoff_witness(): List<Long> = listOf(rejectedHandoffId.value, rejectedOnWorker.value)

    fun _load(path: String, originalPath: String, useSubThreads: Boolean, cacheMode: Int): Any? {
        when (path) {
            "res://valid_error_probe.kres" -> return GodotError.ERR_INVALID_DATA
            "res://invalid_handoff_probe.kres", "res://worker_handoff_probe.kres" -> {
                val isWorker = !Thread.isMainThread()
                val className = if (path == "res://invalid_handoff_probe.kres") "RefCounted" else "Resource"
                val candidate = Godot.instantiateRef(className, this)
                rejectedHandoffId.value = candidate.instanceId
                rejectedOnWorker.value = if (isWorker) 1L else 0L
                return ResourceLoadHandoff(candidate)
            }
        }

        loadCalls++
        lastOriginalPath = originalPath
        lastUseSubThreads = useSubThreads
        lastCacheMode = cacheMode.toLong()
        if (!accept || !path.endsWith(".kres")) return null
        val owned = Godot.instantiateRef("Resource", this)
        val resource = owned.asResource()
        loadedName = "kotlin-loaded-$loadCalls"
        resource.resourceName = loadedName
        return if (Thread.isMainThread()) ResourceLoadHandoff(owned) else resource
    }
}
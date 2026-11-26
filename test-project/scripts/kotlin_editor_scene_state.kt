package test.project

import godot.api.EditorInterface
import godot.api.EditorPlugin
import godot.api.Engine
import godot.api.FileAccess
import godot.api.getMeta
import godot.api.sceneFilePath
import godot.api.setMeta
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinEditorSceneState : EditorPlugin() {
    private val pluginId = StringName("scene_state_plugin_id")
    private val draftScene = StringName("scene_state_draft_scene")
    private val draftValue = StringName("scene_state_draft_value")
    private val restored = StringName("scene_state_restored")
    private val events = StringName("scene_state_events")
    private val savedProperty = StringName("authored_revision")
    private val revisions = mutableMapOf<String, String>()
    private val externalDrafts = mutableMapOf<String, String>()
    private var reportedDraft: String? = null

    fun kotlin_state(): String = "script=KotlinEditorSceneState"

    override fun _enter_tree() {
        Engine.setMeta(pluginId, instanceId)
        note("enter")
    }

    override fun _exit_tree() = note("exit")

    fun _enable_plugin() = note("enable")

    fun _disable_plugin() = note("disable")

    fun _get_plugin_name(): String = "SceneStateParity"

    fun _apply_changes() {
        val root = EditorInterface.getEditedSceneRoot() ?: return
        val draft = Engine.getMeta(draftValue, "") as? String ?: return
        if (draft.isEmpty() || root.sceneFilePath != Engine.getMeta(draftScene, "")) return

        Engine.setMeta(draftValue, "")
        revisions[root.sceneFilePath] = draft
        externalDrafts[root.sceneFilePath] = draft
        root.setMeta(savedProperty, draft)
        note("apply:$draft")
    }

    fun _get_unsaved_status(forScene: String): String {
        val draft = externalDrafts[forScene] ?: return ""
        if (reportedDraft != draft) {
            reportedDraft = draft
            note("external-unsaved:$draft")
        }
        return "External data pending for $forScene"
    }

    fun _save_external_data() {
        val path = EditorInterface.getEditedSceneRoot()?.sceneFilePath ?: return
        val draft = externalDrafts[path] ?: return
        val file = FileAccess.open(this, "$path.authoring.txt", FileAccess.ModeFlags.WRITE)
        if (file == null) {
            note("external-open-failed:$draft")
            return
        }
        val stored = try {
            file.storeString(draft)
        } finally {
            file.close()
        }
        if (!stored) {
            note("external-store-failed:$draft")
            return
        }
        externalDrafts.remove(path)
        reportedDraft = null
        note("external-saved:$draft")
    }

    fun _get_state(): Map<String, String> {
        val root = EditorInterface.getEditedSceneRoot() ?: return emptyMap()
        val revision = revisions[root.sceneFilePath] ?: return emptyMap()

        note("capture:$revision")
        return mapOf("revision" to revision)
    }

    fun _set_state(state: Map<String, String>) {
        val root = EditorInterface.getEditedSceneRoot() ?: return
        val revision = state["revision"] ?: return
        if (revision.isEmpty()) return

        revisions[root.sceneFilePath] = revision
        Engine.setMeta(restored, revision)
        note("restore:$revision")
    }

    fun _clear() {
        revisions.clear()
        externalDrafts.clear()
        reportedDraft = null
        note("clear")
    }

    private fun note(value: String) {
        val trace = Engine.getMeta(events, "") as? String ?: ""
        Engine.setMeta(events, "$trace$value;")
    }
}

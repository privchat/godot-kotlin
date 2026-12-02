package test.project

import godot.api.EditorScenePostImport
import godot.api.Engine
import godot.api.owner
import godot.api.setMeta
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.PostImportSceneCopy
import godot.scripting.StringName
import godot.scripting.Tool

@Tool
class KotlinPostImportReplace : EditorScenePostImport() {
    fun _post_import(scene: Node): PostImportSceneCopy? {
        val name = getSourceFile().substringAfterLast('/').substringBeforeLast('.')
        note("source_id", scene.instanceId)
        note("source_file", getSourceFile())
        if (name == "unchanged") return null
        return PostImportSceneCopy { copy ->
            note("copy_id", copy.instanceId)
            val marker = Godot.instantiate("Node3D")
            marker.name = "Replacement_" + name
            copy.addChild(marker)
            marker.owner = copy
            name != "declined"
        }
    }

    private fun note(key: String, value: Any) {
        Engine.setMeta(StringName("postreplacement_" + key), value)
    }
}

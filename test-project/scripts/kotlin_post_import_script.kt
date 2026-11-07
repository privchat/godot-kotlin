// Matrix 3.9 (P5-198) — an EditorScenePostImport in Kotlin, the per-file post-import script: no addon registers it.
// A scene's import option `import_script/path` names this file; ResourceImporterScene::import (main thread) loads it,
// checks that its base is EditorScenePostImport, instantiates that class, attaches the script, hands it the source
// path (`get_source_file`) and calls `_post_import(scene)` with the imported tree (resource_importer_scene.cpp
// :3462-3501). The answer is the scene that gets saved: this script adds a child `Script_<source file name>` owned
// by the root. One instance per import; the engine drops it when the import ends.
package test.project

import godot.api.EditorScenePostImport
import godot.api.owner
import godot.scripting.Godot
import godot.scripting.Node
import godot.scripting.Tool

@Tool
class KotlinPostImportScript : EditorScenePostImport() {
    fun _post_import(scene: Node?): Node? {
        val root = scene ?: return null
        val source = getSourceFile()
        val child = Godot.instantiate("Node3D")
        child.name = "Script_" + source.substringAfterLast('/').substringBeforeLast('.')
        root.addChild(child)
        child.owner = root
        PipelineLog.note("postscript:$source root=${root.name}")
        return root
    }

    fun kotlin_state(): String = "script=KotlinPostImportScript"
}

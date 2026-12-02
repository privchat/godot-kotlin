package godot.scripting

import godot.api.Resource

/**
 * A copy to offer from `EditorExportPlugin._customize_resource`. Godot duplicates the source for [edit]
 * within the same callback. Return true to hand the copy to the exporter, or false to discard it.
 * The copy is borrowed for the edit. After return, its lifetime belongs to the export pass.
 */
class ExportResourceCopy(internal val edit: (Resource) -> Boolean)

/**
 * A copy to offer from `EditorExportPlugin._customize_scene`. [edit] receives a detached duplicate
 * within the same callback. Return true to replace the temporary source root. The binding frees that
 * root after publication and the exporter owns the replacement. Returning false frees the copy.
 * Keep the replacement detached. Use each new child's owner to include it in the packed scene.
 */
class ExportSceneCopy(internal val edit: (Node) -> Boolean)

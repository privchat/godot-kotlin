package godot.scripting

/**
 * A detached scene edit for `EditorScenePostImport._post_import`. [edit] receives a borrowed root
 * from Godot's normal Node duplication. Assign the owner of new children so they are packed.
 *
 * Returning true publishes the detached replacement and releases the displaced source root.
 * Returning false discards the duplicate and preserves the original. A null plan also preserves
 * the original. Do not retain the temporary roots or reparent them outside the callback.
 */
class PostImportSceneCopy(internal val edit: (Node) -> Boolean)

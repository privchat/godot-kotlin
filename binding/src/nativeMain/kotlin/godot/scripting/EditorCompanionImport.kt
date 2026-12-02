package godot.scripting

import godot.api.EditorImportPlugin
import godot.api.GodotError
import godot.binding.dispatchCompanionImport

/**
 * Reimport one indexed project source from this plugin's active typed `_import` callback on the editor main thread.
 * A typed callback declares its platform and generated-file arguments as [EditorImportOutput]. [path] must be
 * a canonical `res://` path. An empty [importer] lets the editor select it. Overrides and optional generator
 * parameters are fully checked and copied before dispatch. Generator parameters become part of the child's
 * `.import` file. The editor applies the child import synchronously, and a later parent failure does not undo it.
 * A callback can dispatch each child once. Its own source, its Kotlin ancestors and currently dispatched sources
 * are cyclic targets. Native import errors are returned unchanged.
 */
fun EditorImportPlugin.importCompanion(
    path: String,
    options: Map<StringName, EditorImportValue> = emptyMap(),
    importer: String = "",
    generatorParameters: Map<StringName, EditorWorkspaceValue>? = null,
): GodotError = dispatchCompanionImport(instanceId, path, options, importer, generatorParameters)

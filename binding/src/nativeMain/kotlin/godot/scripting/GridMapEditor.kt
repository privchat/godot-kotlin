package godot.scripting

import godot.api.EditorInterface
import godot.api.Engine
import godot.api.GridMapEditorPlugin
import godot.api.Thread
import godot.api.asGridMapEditorPluginOrNull
import godot.api.getChildren

/**
 * Borrow the built-in GridMap editor on the editor main thread. Godot 4.8 places it
 * next to the editor base control. A missing or ambiguous match returns null.
 * The editor owns the plugin and its lifetime.
 */
fun findGridMapEditorPlugin(): GridMapEditorPlugin? {
    if (!Thread.isMainThread() || !Engine.isEditorHint()) return null
    val editor = EditorInterface.getBaseControl()?.parent ?: return null
    val plugin = editor.getChildren().filterIsInstance<GodotObject>()
        .singleOrNull { it.className == "GridMapEditorPlugin" }
    return plugin?.asGridMapEditorPluginOrNull()
}

/** What [replaceSelectedGridMapCells] did: [Replaced] counts the cells it wrote and the ones the filter skipped, [Refused] names the guard that stopped it. */
sealed class GridMapReplace {
    data class Replaced(val written: Long, val skipped: Long) : GridMapReplace()
    data class Refused(val reason: String) : GridMapReplace()
}

/**
 * Replace the grid map the built-in editor is currently showing: every selected cell that holds [fromItem] becomes
 * item [toItem] with [orientation], as one undoable editor action.
 *
 * Godot 4.8-beta3 has no entry that registers a custom replacement — neither for Kotlin nor for C# (see the ruling in
 * docs/SPEC.md), so this composes the entries the engine does bind instead: `GridMapEditorPlugin.get_selected_cells`
 * (modules/gridmap/editor/grid_map_editor_plugin.cpp:2247), `GridMap.set_cell_item` (modules/gridmap/grid_map.cpp:1438)
 * and `EditorUndoRedoManager` (editor/editor_undo_redo_manager.cpp:541-560).
 *
 * Every guard runs before the action opens and before the first write, so a refusal never leaves a half-applied
 * replacement or an open action behind.
 */
fun replaceSelectedGridMapCells(
    fromItem: Long,
    toItem: Long,
    orientation: Long = 0L,
    actionName: String = "Kotlin GridMap replace",
): GridMapReplace {
    if (!Thread.isMainThread() || !Engine.isEditorHint()) return GridMapReplace.Refused("not-editor-main-thread")
    val plugin = findGridMapEditorPlugin() ?: return GridMapReplace.Refused("missing-plugin")
    val gridMap = plugin.getCurrentGridMap() ?: return GridMapReplace.Refused("no-current-grid-map")
    if (!plugin.hasSelection()) return GridMapReplace.Refused("no-selection")
    val library = gridMap.meshLibrary ?: return GridMapReplace.Refused("no-mesh-library")
    // `set_cell_item` erases the cell on a negative item (modules/gridmap/grid_map.cpp:531) and stores any other value
    // without checking it (`:596-597`), so the range check has to live here rather than in the engine.
    if (fromItem < 0L || toItem < 0L) return GridMapReplace.Refused("negative-item")
    if (orientation < 0L) return GridMapReplace.Refused("negative-orientation")
    if (toItem >= library.getItemCount()) return GridMapReplace.Refused("item-outside-library")
    // Cells live in a 2^20 cube per axis; beyond it the engine fails the write and returns (modules/gridmap/grid_map.cpp:520-522),
    // which would leave the action half-applied.
    val limit = 1 shl 20
    val selected = ArrayList<Vector3i>()
    for (answer in plugin.getSelectedCells()) {
        val cell = answer as? Vector3i ?: return GridMapReplace.Refused("cell-not-a-coordinate")
        if (cell.x <= -limit || cell.x >= limit || cell.y <= -limit || cell.y >= limit || cell.z <= -limit || cell.z >= limit) {
            return GridMapReplace.Refused("cell-outside-grid")
        }
        selected.add(cell)
    }
    if (selected.isEmpty()) return GridMapReplace.Refused("empty-selection")
    val undo = EditorInterface.getEditorUndoRedo() ?: return GridMapReplace.Refused("no-undo-manager")
    // Snapshot the cells that match before anything changes: this is both the filter and the undo side of the action.
    val matching = ArrayList<Triple<Vector3i, Long, Long>>()
    var skipped = 0L
    for (cell in selected) {
        val item = gridMap.getCellItem(cell)
        if (item != fromItem) {
            skipped += 1L
        } else {
            matching.add(Triple(cell, item, gridMap.getCellItemOrientation(cell)))
        }
    }
    if (matching.isEmpty()) return GridMapReplace.Refused("no-matching-cells")
    val setCellItem = StringName("set_cell_item")
    // The engine routes the action to the history of the object each op names (editor/editor_undo_redo_manager.cpp:158-161),
    // so no custom context is needed; `markUnsaved = false` keeps a probe run from dirtying the edited scene.
    undo.createAction(actionName, markUnsaved = false)
    for (entry in matching) {
        undo.addUndoMethod(gridMap, setCellItem, entry.first, entry.second, entry.third)
        undo.addDoMethod(gridMap, setCellItem, entry.first, toItem, orientation)
    }
    undo.commitAction()
    return GridMapReplace.Replaced(matching.size.toLong(), skipped)
}

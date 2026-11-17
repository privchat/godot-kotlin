// P1-9 acceptance for `@Tool`: the editor builds a real instance of this script and runs its lifecycle, where every
// other script in the project gets a placeholder. `addons/kotlin-editor-probe/probe.gd` (GODOT_KOTLIN_EDITOR_PROBE=tool)
// opens `scene/tool_preview.tscn` in a headless editor and reads the counters below back through the instance;
// `dev.py verify-editor` then requires the editor to exit with the instance freed and nothing leaked.
package test.project

import godot.api.call
import godot.scripting.AABB
import godot.scripting.Vector3
import godot.scripting.Vector3i
import godot.scripting.findGridMapEditorPlugin
import godot.scripting.Export
import godot.scripting.ExportToolButton
import godot.scripting.GodotScript
import godot.scripting.GridMapReplace
import godot.scripting.Tool
import godot.scripting.replaceSelectedGridMapCells

@Tool
class ToolStore : GodotScript() {
    @Export var label: String = "tool"

    var enterCount = 0L
    var readyCount = 0L

    fun _enter_tree() {
        enterCount += 1L
    }

    fun _ready() {
        readyCount += 1L
    }

    // P3-2b — a tool script's per-frame callback runs in the editor, which is what a tool script is for.
    var processed = 0L

    fun _process(delta: Double) {
        processed += 1L
    }

    fun kotlin_processed(): Long = processed

    // P5-36 — an Inspector button (GDScript's `@export_tool_button`) that runs this method in the editor.
    var bumped = 0L

    @ExportToolButton("Bump", "Add")
    fun kotlin_bump() {
        bumped += 1L
    }

    fun kotlin_bumped(): Long = bumped

    /**
     * P5-164 — the generated editor surface from a tool script, inside the real editor process: the selection (the
     * edited scene's root added, read back), the filesystem (this script found under res://scripts/), the editor
     * paths, and an undo/redo action on the root's `editor_description`, done and then undone through its history.
     * The selection is cleared again and the description restored, so the editor is left as it was found.
     */
    fun kotlin_editor_surface(): String {
        val root = requireNotNull(godot.api.EditorInterface.getEditedSceneRoot()) { "no edited scene" }
        val selection = requireNotNull(godot.api.EditorInterface.getSelection())
        selection.clear()
        selection.addNode(root)
        val selected = selection.getSelectedNodes().map { (it as godot.scripting.GodotObject).instanceId }
        val fs = requireNotNull(godot.api.EditorInterface.getResourceFilesystem())
        val scripts = fs.getFilesystemPath("res://scripts/")
        val files = scripts?.let { dir -> (0 until dir.getFileCount()).map { dir.getFile(it) } }.orEmpty()
        val configDir = godot.api.EditorInterface.getEditorPaths()?.getConfigDir().orEmpty()
        val undo = requireNotNull(godot.api.EditorInterface.getEditorUndoRedo())
        val property = godot.scripting.StringName("editor_description")
        val before = root.call(godot.scripting.StringName("get"), "editor_description")
        undo.createAction("Kotlin editor surface")
        undo.addDoProperty(root, property, "kotlin-do")
        undo.addUndoProperty(root, property, before)
        undo.commitAction()
        val done = root.call(godot.scripting.StringName("get"), "editor_description")
        val history = undo.getHistoryUndoRedo(undo.getObjectHistoryId(root))
        val undone = history?.undo()
        val after = root.call(godot.scripting.StringName("get"), "editor_description")
        val answer = "selected=${selected == listOf(root.instanceId)} scripts_dir=${scripts?.getPath()} files=${files.size}:${files.sorted().joinToString(",")} " +
            "config_dir=${configDir.isNotEmpty()} done=$done undone=$undone restored=${after == before}"
        selection.clear()
        return answer
    }

    fun kotlin_editor_services(): String {
        val inspector = requireNotNull(godot.api.EditorInterface.getInspector())
        val palette = requireNotNull(godot.api.EditorInterface.getCommandPalette())
        return "${inspector.instanceId}/${palette.instanceId}"
    }

    fun kotlin_editor_profile(profileId: Long, sliderId: Long): Boolean {
        val profile = godot.api.EditorFeatureProfile.wrap(profileId)
        val slider = godot.api.EditorSpinSlider.wrap(sliderId)
        val className = godot.scripting.StringName("Sprite2D")
        profile.setDisableClass(className, true)
        slider.label = "Kotlin gain"
        val previous = godot.api.EditorInspector.getPropertyClipboard()
        return try {
            godot.api.EditorInspector.setPropertyClipboard("Kotlin clipboard")
            profile.isClassDisabled(className) && slider.label == "Kotlin gain" &&
                godot.api.EditorInspector.getPropertyClipboard() == "Kotlin clipboard"
        } finally {
            godot.api.EditorInspector.setPropertyClipboard(previous)
        }
    }

    fun kotlin_grid_map_editor(gridId: Long): String {
        val plugin = findGridMapEditorPlugin() ?: return "missing"
        val active = plugin.getCurrentGridMap()?.instanceId == gridId
        if (!active || plugin.hasSelection()) return "unexpected initial state"
        val oldPalette = plugin.getSelectedPaletteItem()
        val begin = Vector3i(0, 0, 0)
        val end = Vector3i(1, 0, 0)
        return try {
            plugin.setSelection(begin, end)
            val selected = plugin.hasSelection() && plugin.getSelection() == AABB(Vector3(0.0, 0.0, 0.0), Vector3(1.0, 0.0, 0.0))
            val cells = plugin.getSelectedCells() == listOf(begin, end)
            plugin.setSelectedPaletteItem(0)
            "id=${plugin.instanceId} active=$active selection=$selected cells=$cells palette=${plugin.getSelectedPaletteItem() == 0L}"
        } finally {
            plugin.clearSelection()
            plugin.setSelectedPaletteItem(oldPalette)
        }
    }

    // P5-343 (matrix 1.2/1.3/3.9) — the replacement workflow Godot exposes no registration entry for, built from the
    // script-bound entries instead (`addons/kotlin-editor-probe/probe.gd` `_verify_grid_map_editor` drives it and
    // asserts the line below; docs/SPEC.md records the ruling). The fixture the driver builds holds `fromItem` in the
    // first `span - 1` cells of the x row and `toItem` in the last, so the expected counts are known up front.
    fun kotlin_grid_map_replace(gridId: Long, fromItem: Long, toItem: Long, unusedItem: Long, span: Long): String {
        val plugin = findGridMapEditorPlugin() ?: return "missing"
        val grid = plugin.getCurrentGridMap() ?: return "no-grid"
        if (grid.instanceId != gridId) return "unexpected grid"
        if (plugin.hasSelection()) return "unexpected initial selection"
        val guards = replaceSelectedGridMapCells(fromItem, toItem).let {
            if (it is GridMapReplace.Refused) it.reason else "none-selected-accepted"
        }
        plugin.setSelection(Vector3i(0, 0, 0), Vector3i(span.toInt() - 1, 0, 0))
        return try {
            if (plugin.getSelectedCells().size.toLong() != span) return "selection-mismatch"
            val outside = replaceSelectedGridMapCells(fromItem, 4098L).let {
                if (it is GridMapReplace.Refused) it.reason else "outside-accepted"
            }
            val unmatched = replaceSelectedGridMapCells(unusedItem, toItem).let {
                if (it is GridMapReplace.Refused) it.reason else "unmatched-accepted"
            }
            // A refusal must not have written anything: the guards all ran, so the counts still match the fixture.
            val untouched = selectedCellCounts(fromItem, toItem)
            val replaced = replaceSelectedGridMapCells(fromItem, toItem)
            if (replaced is GridMapReplace.Refused) return "refused=${replaced.reason}"
            if (replaced !is GridMapReplace.Replaced) return "unexpected replacement result"
            val manager = godot.api.EditorInterface.getEditorUndoRedo() ?: return "no-undo-manager"
            val history = manager.getHistoryUndoRedo(manager.getObjectHistoryId(grid)) ?: return "no-history"
            val named = history.getCurrentActionName() == "Kotlin GridMap replace"
            val after = selectedCellCounts(fromItem, toItem)
            val undone = history.undo()
            val undoneCounts = selectedCellCounts(fromItem, toItem)
            val redone = history.redo()
            val redoneCounts = selectedCellCounts(fromItem, toItem)
            val reverted = history.undo()
            val restored = selectedCellCounts(fromItem, toItem)
            "guards=$guards/$outside/$unmatched untouched=$untouched written=${replaced.written} " +
                "skipped=${replaced.skipped} named=$named after=$after undone=$undone/$undoneCounts " +
                "redone=$redone/$redoneCounts reverted=$reverted restored=$restored"
        } finally {
            plugin.clearSelection()
        }
    }

    /** How many of the editor's selected cells hold [fromItem], [toItem] or neither, as one comparable string. */
    private fun selectedCellCounts(fromItem: Long, toItem: Long): String {
        val plugin = findGridMapEditorPlugin() ?: return "?"
        val grid = plugin.getCurrentGridMap() ?: return "?"
        var from = 0L
        var to = 0L
        var other = 0L
        for (answer in plugin.getSelectedCells()) {
            val cell = answer as? Vector3i ?: continue
            val item = grid.getCellItem(cell)
            if (item == fromItem) {
                from += 1L
            } else if (item == toItem) {
                to += 1L
            } else {
                other += 1L
            }
        }
        return "from=$from,to=$to,other=$other"
    }

    fun kotlin_state(): String = "script=ToolStore enter=$enterCount ready=$readyCount label=$label"

    // Matrix 1.15 (P5-102) — `_get_configuration_warnings`, asked by the editor's scene tree dock (the engine's only
    // caller, SceneTreeEditor::_get_node_configuration_warnings); a `List<String>` converts to its Vector<String>.
    var warningAsks = 0L

    fun _get_configuration_warnings(): List<String> {
        warningAsks++
        return if (label == "edited") listOf("Kotlin warning: label is $label") else listOf()
    }

    fun kotlin_warning_asks(): Long = warningAsks
}

// P1-9 acceptance for `@Tool`: the editor builds a real instance of this script and runs its lifecycle, where every
// other script in the project gets a placeholder. `addons/kotlin-editor-probe/probe.gd` (GODOT_KOTLIN_EDITOR_PROBE=tool)
// opens `scene/tool_preview.tscn` in a headless editor and reads the counters below back through the instance;
// `dev.py verify-editor` then requires the editor to exit with the instance freed and nothing leaked.
package test.project

import godot.scripting.Export
import godot.scripting.ExportToolButton
import godot.scripting.GodotScript
import godot.scripting.Tool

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

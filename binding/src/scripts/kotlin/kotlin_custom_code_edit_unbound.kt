// Matrix 1.15 (P5-346b) — the rename-negative for the CodeEdit completion trio. Every name is renamed away, so the
// three engine entries take their own paths instead of the script's: `request_code_completion` falls through to the
// ignore heuristic and the `code_completion_requested` emission
// ([scene/gui/code_edit.cpp:2486-2521](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L2486)), `_filter_code_completion_candidates_impl`
// takes the internal branch that computes `code_completion_base` from the caret (:3956-4008), fuzzy-matches the
// sources against it (:4026-4137) and `sort_custom`s the survivors (:4151), and `confirm_code_completion` runs the
// insertion at :2609 onwards instead of asking. The counters here therefore stay at zero while the popup and the text
// move, which is the half of the pair that shows the answered fixture is the one deciding all three.
// Because the internal branch filters on what is typed, this twin is driven with a real word before the caret; the
// answered fixture needs none (the overridden branch only requires a caret inside the line, :3872).
// The filter twin keeps the *same* signature under the renamed name on purpose: the engine routes that virtual by name
// alone, so a negative that also changed the parameter type would prove nothing about the name — and the generator lets
// it, requiring the `CodeCompletionOptions` shape wherever the spelling appears rather than only under the routed name
// (see the P5-346b rule in binding/script-tables.gradle.kts).
package test.project

import godot.api.CodeEdit
import godot.scripting.CodeCompletionOptions

class KotlinCustomCodeEditUnbound : CodeEdit() {
    var requestReads = 0L
    var filterReads = 0L
    var confirmReads = 0L
    private var requestForces = mutableListOf<String>()
    private var confirmReplaces = mutableListOf<String>()
    private var filterSizes = mutableListOf<String>()

    fun _request_code_completion_unused(force: Boolean) {
        requestReads++
        requestForces.add(if (force) "1" else "0")
    }

    fun _filter_code_completion_candidates_unused(
        candidates: CodeCompletionOptions,
    ): CodeCompletionOptions {
        filterReads++
        filterSizes.add(candidates.size.toString())
        return candidates
    }

    fun _confirm_code_completion_unused(replace: Boolean) {
        confirmReads++
        confirmReplaces.add(if (replace) "1" else "0")
    }

    fun kotlin_state(): String = kotlin_code_edit_state()

    fun kotlin_code_edit_state(): String =
        "script=KotlinCustomCodeEditUnbound request=$requestReads req_force=${requestForces.joinToString(";")} " +
            "filter=$filterReads filt_sizes=${filterSizes.joinToString(";")} recv= sent= confirm=$confirmReads " +
            "conf_replace=${confirmReplaces.joinToString(";")}"
}

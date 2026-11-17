// Matrix 1.15 (P5-346b) — the three CodeEdit completion virtuals the P5-345 round left named-and-deferred. Each one
// sits behind a virtual-first engine entry, so answering here is what decides whether the engine runs its own
// completion at all:
//  * `_request_code_completion(force)` — `CodeEdit::request_code_completion`
//    ([:2481-2484](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L2481)) returns as soon as a script answers, *before* the
//    same-kind ignore heuristic and before `code_completion_requested` is emitted (:2510), which is why the driver
//    connects that signal and asserts it stayed silent.
//  * `_filter_code_completion_candidates(candidates)` — asked from `_filter_code_completion_candidates_impl`
//    ([:3897](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L3897)) only when `GDVIRTUAL_IS_OVERRIDDEN` (:3874) says so; the
//    engine then installs the answer in script order and never sorts it (`sort_custom` at :4151 belongs to the
//    internal branch this replaces). An answer with no candidate is a cancellation (:3900-3902), not an empty popup.
//  * `_confirm_code_completion(replace)` — asked at [:2604](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L2604), *after* the
//    `!is_editable() || !code_completion_active` guard at :2600-2602, so the counter can only move while a popup the
//    engine considers live is up; the insertion the guard protects is :2609 onwards.
// The candidates are seeded by the driver through the bound `add_code_completion_option` (:3203) so this file restates
// no table, and the promotion into `code_completion_option_sources` — which is what the filter is then asked about
// (:2537-2542) — is the engine's own `update_code_completion_options`, called from here the way a game's completer calls it.
// The one rule this fixture does own is the filter's: a candidate whose display text carries a `-` is dropped, a live
// popup therefore needs at least one survivor, and when nothing survives the answer is empty on purpose — that is the
// cell that proves a Kotlin answer can cancel, and it is the same rule for every other round of this driver.
package test.project

import godot.api.CodeEdit
import godot.scripting.CodeCompletionOptions
import godot.scripting.Color

class KotlinCustomCodeEdit : CodeEdit() {
    var requestReads = 0L
    var filterReads = 0L
    var confirmReads = 0L
    private var requestForces = mutableListOf<String>()
    private var confirmReplaces = mutableListOf<String>()
    private var filterSizes = mutableListOf<String>()
    private var received = mutableListOf<String>()
    private var answered = mutableListOf<String>()

    fun _request_code_completion(force: Boolean) {
        requestReads++
        requestForces.add(if (force) "1" else "0")
        updateCodeCompletionOptions(force)
    }

    fun _filter_code_completion_candidates(candidates: CodeCompletionOptions): CodeCompletionOptions {
        filterReads++
        filterSizes.add(candidates.size.toString())
        received.add(candidates.candidates.joinToString("+") { describe(it) })
        val kept = candidates.candidates.filterNot { it.displayText.contains("-") }
        val answer = if (kept.isEmpty()) emptyList() else listOf(added()) + kept.reversed()
        answered.add(answer.joinToString("+") { describe(it) })
        return CodeCompletionOptions(answer)
    }

    fun _confirm_code_completion(replace: Boolean) {
        confirmReads++
        confirmReplaces.add(if (replace) "1" else "0")
    }

    // The one candidate this script contributes, spelled from the generated engine enums rather than from numbers.
    private fun added(): CodeCompletionOptions.Candidate = CodeCompletionOptions.Candidate(
        kind = CodeEdit.CodeCompletionKind.FUNCTION.value,
        displayText = "zz_added",
        insertText = "zz_added()",
        fontColor = Color(0.0, 0.25, 0.5, 1.0),
        iconId = null,
        location = CodeEdit.CodeCompletionLocation.LOCAL.value,
        defaultValue = 42L,
    )

    // `~` between fields, `+` between candidates: the state string splits on spaces, so neither may appear in a value.
    // The seven fields are the seven Dictionary keys the engine writes, in its own order
    // (scene/gui/code_edit.cpp:3884-3890), so the driver can compare one token against one seeded row.
    private fun describe(candidate: CodeCompletionOptions.Candidate): String = candidate.kind.toString() +
        "~" + candidate.displayText + "~" + candidate.insertText +
        "~" + color(candidate.fontColor) + "~" +
        (if (candidate.iconId == null) "-" else "o" + candidate.iconId) + "~" + value(candidate.defaultValue) +
        "~" + candidate.location

    private fun color(color: Color): String =
        "c" + color.r + "," + color.g + "," + color.b + "," + color.a

    // Type-tagged on purpose: `42` as an INT and `42` as a STRING must not render the same token, and a nil default is
    // the engine's own `DEFVAL(Variant())` rather than a missing key.
    private fun value(value: Any?): String = when (value) {
        null -> "-"
        is Long -> "n" + value
        is Double -> "f" + value
        is Boolean -> "b" + (if (value) "1" else "0")
        is String -> "s" + value
        is Color -> color(value)
        else -> "?" + value
    }

    fun kotlin_state(): String = kotlin_code_edit_state()

    fun kotlin_code_edit_state(): String =
        "script=KotlinCustomCodeEdit request=$requestReads req_force=${requestForces.joinToString(";")} " +
            "filter=$filterReads filt_sizes=${filterSizes.joinToString(";")} recv=${received.joinToString("/")} " +
            "sent=${answered.joinToString("/")} confirm=$confirmReads " +
            "conf_replace=${confirmReplaces.joinToString(";")}"
}

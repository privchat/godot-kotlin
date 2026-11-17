@file:OptIn(ExperimentalForeignApi::class)

package godot.binding

import godot.gdext.*
import godot.scripting.CodeCompletionOptions
import godot.scripting.CodeCompletionOptions.Candidate
import kotlinx.cinterop.*

/**
 * A refusal is the whole argument, as for every other container parameter, and it carries the reason: `container_fail`
 * says an `Array[Dictionary]` this boundary cannot spell reached the virtual, which is what the driver holds against a
 * candidate whose `default_value` carries a RefCounted.
 */
private fun refusedCandidates(): Nothing? {
    KotlinScriptType.count("container_fail")
    return null
}

/**
 * P5-346b — `CodeEdit._filter_code_completion_candidates`'s `TypedArray[Dictionary]`, in both directions.
 *
 * The argument is the engine's own construction, one Dictionary per candidate
 * ([scene/gui/code_edit.cpp:3882-3892](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L3882)), and the answer is read back key by key at
 * [:3909-3915](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L3909). Nothing about that layout is assumed here: the array is walked with
 * [walkIndexed] — the same `variant_get_indexed` walk every container argument on this boundary uses, with
 * [ContainerNesting] opened one level so the candidate Dictionaries arrive as [CValue.Entries] — and each of the
 * seven keys is then matched by **name and Variant kind**, which is what lets a record the binding cannot spell be
 * refused instead of quietly re-written with a missing key.
 *
 * The answer is built as a **typed** `Array[Dictionary]` (`elementBuiltin` = DICTIONARY, the precedent being
 * [audioStreamParameterItems]'s return). That is not cosmetic: the engine's `GDVIRTUAL1RC` assigns the answer Variant
 * into a `TypedArray<Dictionary>`, and an untyped array there is a conversion the engine refuses — which would leave
 * the list empty and take the completion popup down, the same silent-wrong shape [packedRowsSArg] avoids for an
 * `Array[PackedXArray]` argument.
 */
internal fun readCodeCompletionOptions(source: GDExtensionConstVariantPtr?): CodeCompletionOptions? {
    if (source == null || variantTypeOf(source) != GDEXTENSION_VARIANT_TYPE_ARRAY) return refusedCandidates()
    // A walk that fails on an element has already counted `container_fail` itself, so this branch must not add one.
    val items = ContainerNesting.allowing { memScoped { walkIndexed(this, source) } } ?: return null
    val candidates = items.map { element ->
        val entries = (element as? CValue.Entries)?.entries ?: return refusedCandidates()
        candidateFrom(entries) ?: return refusedCandidates()
    }
    return CodeCompletionOptions(candidates)
}

/**
 * One candidate Dictionary as the record a script can name.
 *
 * Six of the seven keys are checked against the Variant kind the engine itself writes; `default_value` is open by
 * definition (`DEFVAL(Variant())` at [:3203](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L3203)), so it goes through [cvalueToKotlin] — the
 * same read a `Variant`-shaped parameter or return uses — and a value that rule refuses, a RefCounted inside the
 * Variant above all, is a refusal of the whole argument rather than a dropped field.
 */
private fun candidateFrom(entries: List<Pair<String, CValue>>): Candidate? {
    fun value(key: String): CValue? = entries.firstOrNull { it.first == key }?.second
    val kind = value("kind") as? CValue.Number ?: return null
    val displayText = value("display_text") as? CValue.Text ?: return null
    val insertText = value("insert_text") as? CValue.Text ?: return null
    val fontColor = (value("font_color") as? CValue.Prop)?.value as? ColorValue ?: return null
    val icon = when (val item = value("icon")) {
        null -> return null
        CValue.Nil -> null
        is CValue.Instance -> item.value
        else -> return null
    }
    val location = value("location") as? CValue.Number ?: return null
    val carried = value("default_value") ?: return null
    // A NIL `default_value` is the engine's own empty `DEFVAL(Variant())`, so the null answer has to stay legal here;
    // `cvalueToKotlin` also answers null for a Prop it does not know, and *that* is the refusal.
    val mapped = if (carried is CValue.Nil) null else runCatching {
        cvalueToKotlin(carried) { "CodeEdit._filter_code_completion_candidates" }
    }.getOrNull() ?: return null
    return Candidate(kind.value, displayText.value, insertText.value, fontColor.value, icon, location.value, mapped)
}

/**
 * The generated CodeEdit getter preserves its list-of-maps signature. The icon is an instance ID, as in the
 * virtual's candidate snapshot. The getter reads it while the engine's returned Variant is still alive.
 */
internal fun codeCompletionOptionMaps(answer: SArg): List<Map<String, Any?>> {
    val site = "CodeEdit.get_code_completion_options"
    val items = (answer as? SArg.Items)?.values ?: error("$site did not return an Array")
    return items.map { item ->
        val entries = (item as? CValue.Entries)?.entries
        val candidate = entries?.let(::candidateFrom) ?: error("$site returned an invalid completion candidate")
        mapOf(
            "kind" to candidate.kind,
            "display_text" to candidate.displayText,
            "insert_text" to candidate.insertText,
            "font_color" to candidate.fontColor,
            "icon" to candidate.iconId,
            "location" to candidate.location,
            "default_value" to candidate.defaultValue,
        )
    }
}

/** The answer's records as the engine's Dictionaries, or null when one of them cannot be written. */
internal fun codeCompletionCandidateItems(value: CodeCompletionOptions): List<CValue.Entries>? =
    value.candidates.map { candidate -> candidateEntries(candidate) ?: return null }

private fun candidateEntries(candidate: Candidate): CValue.Entries? {
    val defaultValue = containerValue(candidate.defaultValue) ?: return null
    val icon = candidate.iconId?.let { CValue.Instance(it) } ?: CValue.Nil
    return CValue.Entries(listOf(
        "kind" to CValue.Number(candidate.kind),
        "display_text" to CValue.Text(candidate.displayText),
        "insert_text" to CValue.Text(candidate.insertText),
        "font_color" to CValue.Prop(ColorValue(candidate.fontColor)),
        "icon" to icon,
        "location" to CValue.Number(candidate.location),
        "default_value" to defaultValue,
    ))
}

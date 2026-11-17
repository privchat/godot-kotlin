package godot.scripting

/**
 * P5-346b — the `TypedArray[Dictionary]` `CodeEdit._filter_code_completion_candidates(candidates)` is handed, and the
 * shape the same virtual answers with.
 *
 * A snapshot, like every other container argument on this boundary: the candidates are walked out of the caller's
 * Variant during the call, so what a script keeps afterwards is its own list, not a live view of the engine's
 * `code_completion_option_sources`. Filtering is a plain list operation — an answer that keeps no candidate is an
 * empty typed array, which the engine reads as "nothing to complete" and turns into `cancel_code_completion()`
 * ([scene/gui/code_edit.cpp:3900-3902](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L3900)); the order a script answers in **is**
 * the order the popup lists, because the overridden branch of the filter skips the engine's own `sort_custom`
 * ([:4151](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L4151) sits in the internal branch this virtual replaces).
 */
class CodeCompletionOptions(val candidates: List<Candidate>) {
    val size: Int get() = candidates.size

    operator fun get(index: Int): Candidate? = candidates.getOrNull(index)

    /**
     * One candidate, as the engine's own Dictionary spells it.
     *
     * The engine writes exactly these seven keys, in this order, per candidate
     * ([:3884-3890](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L3884) for the argument a filtering script receives,
     * [:2554-2560](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L2554) for the same records read back through
     * `get_code_completion_options`) and reads them back with `Dictionary::get`
     * ([:3909-3915](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L3909)), so a key this type cannot name is not
     * silently dropped on the way back: an answer record with a missing or wrong-typed key is refused as a whole.
     *
     *  * [kind] and [location] are the engine's `CodeCompletionKind` / `CodeCompletionLocation` integers, kept as
     *    `Long` rather than the generated enum wrappers because a record is a payload, not a call —
     *    `add_code_completion_option` (bound at [:3203](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L3203)) takes the typed enum,
     *    and this channel has to accept whatever the engine put in the Dictionary.
     *  * [displayText] and [insertText] are the engine's `String` fields, so a STRING element; a StringName arrives as
     *    NAME and is refused, because the Dictionary the engine builds for the *answer* has to round-trip the same kind
     *    it was handed.
     *  * [fontColor] is not nullable because the engine always writes a COLOR — `Color(1, 1, 1)` is that same bind's
     *    own default — and the record's row height depends on it (`default_value` of `Variant::COLOR` adds a line
     *    height in the filter, [:3917-3920](file:///Users/brian/projects/MMORPG/godot/scene/gui/code_edit.cpp#L3917)).
     *  * [iconId] is the **instance id** of the candidate's `Ref<Resource>` icon, or null when the engine sent NIL. No
     *    wrapper is built here on purpose: a RefCounted that arrives inside a Variant has no owner to take its
     *    reference (see [godot.binding.borrowedObject]), and a filtering script needs the id only to hand the same icon back.
     *  * [defaultValue] is whatever Variant `add_code_completion_option` was handed (`DEFVAL(Variant())`, so often
     *    NIL). It crosses by the same rules as any other Variant on this boundary, which makes an object-valued
     *    default the engine answers as a RefCounted a named refusal rather than a lossy copy.
     */
    class Candidate(
        val kind: Long,
        val displayText: String,
        val insertText: String,
        val fontColor: Color,
        val iconId: Long?,
        val location: Long,
        val defaultValue: Any?,
    )
}

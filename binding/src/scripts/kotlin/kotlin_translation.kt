// P5-306 (matrix 1.15) — Translation virtuals through the engine's public callers. `Translation.get_message` runs
// `GDVIRTUAL_CALL(_get_message, …)` (core/string/translation.cpp:166) and `get_plural_message` runs `_get_plural_message`
// (:181); `TranslationServer.translate`/`translate_plural` and `Object.tr` reach the same virtuals through the domain.
// A user script answers them through the generic script-table dispatch and returns a StringName the engine adopts.
// With the override renamed the engine falls back to the translation_map (translation.cpp:170-176), which is empty
// here, so the answer goes empty — the rename-negative the driver proves separately. This is distinct from the
// `Translation.messages` Dictionary property (P5-303): that is the map fallback, this is the virtual override.
package test.project

import godot.api.Translation
import godot.scripting.StringName

class KotlinTranslation : Translation() {
    var messageCalls = 0L
    var pluralCalls = 0L
    var lastContext = ""
    var lastPluralN = -1L
    var lastPluralSrc = ""

    fun kotlin_state(): String =
        "script=KotlinTranslation messages=$messageCalls plurals=$pluralCalls " +
            "context=$lastContext plural_n=$lastPluralN plural_src=$lastPluralSrc"

    fun _get_message(srcMessage: StringName, context: StringName): StringName {
        messageCalls++
        lastContext = context.text
        return StringName("K:" + srcMessage.text)
    }

    fun _get_plural_message(
        srcMessage: StringName,
        srcPluralMessage: StringName,
        n: Int,
        context: StringName,
    ): StringName {
        pluralCalls++
        lastPluralN = n.toLong()
        lastPluralSrc = srcPluralMessage.text
        lastContext = context.text
        return StringName("K$n:" + srcMessage.text)
    }
}
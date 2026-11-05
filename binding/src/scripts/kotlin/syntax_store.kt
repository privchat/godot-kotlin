// B5/#50 acceptance for the *source side*: a script written the way a game script is actually written.
//
// Every method below is a shape the previous line-by-line reader refused, not because the declaration asks anything
// of the engine it cannot answer, but because the reader could not find the end of it:
//
//  * `kotlin_spanned` — a signature whose parameters sit on one line each. The line rule ("a multi-line signature
//    is outside the subset") existed because `substringBefore("(")` had no way to know where the list ended.
//  * `kotlin_lambdas` — inline lambdas, a lambda returning a lambda, a `when` with braces and an interpolated
//    `else` branch. Two braces on a line used to be a refusal, and the brace counter that tracked the body would
//    have been moved by any of them.
//  * `kotlin_text` — a character literal, an escaped quote inside interpolation, and a triple-quoted string. The
//    old scanner reported a quote inside interpolation as outside the subset and rejected `'x'` outright, because
//    a single `'` desynchronised it.
//  * `kotlin_brace` — an expression body whose *value* is `{`. The comment in the old `parseMethod` named this
//    exact case as the reason `substringBefore("{")` could not be used; the body is now a token group.
//  * `kotlin_try` — a `for`, a one-line `try`/`catch` expression, a call to a `private` helper and a call to a
//    top-level helper. Both helpers used to be refused as declarations ("top-level functions or properties",
//    "a nested declaration at brace depth N"); they are compiled with the file and mount nothing, so the parser
//    now recognises them and steps over them.
//  * `kotlin_spanned_signal` — a `@Signal` whose parameter list spans lines, which the reader required on the
//    annotation line itself.
//
// What is deliberately *absent* is also a test: `kotlin_hidden` is private and `syntaxTag` is top-level, so neither
// may appear in the engine's method list, and `scene/syntax_probe.gd` asserts their absence as well as the values.
package test.project

import godot.scripting.Export
import godot.scripting.GlobalClass
import godot.scripting.GodotScript
import godot.scripting.Icon
import godot.scripting.Signal

/** A top-level helper: shared code, no engine meaning. The parser reads the declaration and skips the body. */
fun syntaxTag(): String = "top-level-helper"

private val syntaxPairs = mapOf("a" to 1L, "b" to 2L)

/** P1-8 — published as a global class with an icon; `syntax_probe.gd` group L reads both back. */
@GlobalClass
@Icon("res://icon.svg")
class SyntaxStore : GodotScript() {
    @Export var label: String = "syntax"

    /** The annotation, its argument list and the property each on their own lines. */
    @Export(
        range = "0.0,10.0,0.5"
    )
    var ratio: Double = 1.5

    @Export var emissions: Long = 0

    private var secret: Long = 41

    // P1-7 — exports with their own accessors, the way C#'s `[Export]` property and GDScript's `set(v):` are written.
    // The generated read/write go through the Kotlin property, so these run on every Inspector read and engine write;
    // the construction seed is skipped for them, which `hpWrites == 0` at mount proves. Group K drives these.
    var hpWrites: Long = 0

    /** A clamping setter with a side effect. */
    @Export var hp: Long = 10
        set(value) {
            hpWrites += 1L
            field = value.coerceIn(0L, 100L)
        }

    /** A getter that transforms the stored value and a one-line setter that normalises it. */
    @Export var title: String = "Knight"
        get() = field.uppercase()
        set(value) { field = value.trim() }

    /** A read-only export whose getter derives from the stored default. */
    @Export val doubled: Long = 4
        get() = field * 2

    fun kotlin_spanned(
        first: Long,
        second: Long,
        third: Long,
    ): Long = first + second + third

    fun kotlin_lambdas(seed: Long): String {
        val doubled = listOf(1L, 2L, 3L).map { value -> value * seed }
        val chosen = doubled.filter { it > seed }.sorted().joinToString("/") { text -> text.toString() }
        val nested = { multiplier: Long -> { addend: Long -> multiplier * 10L + addend } }
        val name = when (seed) {
            1L -> "one"
            2L -> "two"
            else -> "${if (seed > 2L) "many" else "none"}"
        }
        return "sum=${doubled.sum()} chosen=$chosen nested=${nested(3L)(4L)} name=$name"
    }

    fun kotlin_text(): String {
        val delimiter = ','
        val quoted = "value=\"${secret}\""
        val banner = """
            line one
            she said "hi"
        """.trimIndent()
        val brace = "{"
        return "delimiter=$delimiter quoted=$quoted lines=${banner.split("\n").size} brace=$brace"
    }

    fun kotlin_brace(): String = "{"

    fun kotlin_try(codes: List<Long>): String {
        var total = 0L
        for (code in codes) total += code
        val answer = try { (total * 2L).toString() } catch (failure: RuntimeException) { "caught" }
        return "total=$total answer=$answer lifted=${secretPlus()} tag=${syntaxTag()} pairs=${syntaxPairs.size}"
    }

    /**
     * The signal the driver connects to. Its body both counts the emission and emits, so one call is one heard
     * signal — the counting is what the ledger-free case needs an answer for.
     */
    @Signal fun kotlin_spanned_signal(
        amount: Long,
        note: String,
    ) {
        emissions += 1L
        emitSignal(::kotlin_spanned_signal, amount, note)
    }

    /** A private helper: compiled with the class, never mounted. */
    private fun kotlin_hidden(): String = "hidden"

    private fun secretPlus(): Long = secret + 1L

    fun kotlin_accessors(): String = "hp=$hp writes=$hpWrites title=$title doubled=$doubled"

    fun kotlin_state(): String =
        "script=SyntaxStore label=$label ratio=$ratio emissions=$emissions secret=$secret tag=${syntaxTag()}"
}

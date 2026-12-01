// P5-25 — the target of `dev.py verify-debugger-break`: Godot's own debugger (the terminal debugger under `-d`)
// stops at a breakpoint on `kotlin_outer`'s declaration line, and a "step" from there stops at the next Kotlin
// method the engine calls — `kotlin_inner`, reached through a GDScript callable while `kotlin_outer` is still on the
// stack. Line numbers matter: the driver reads them from this file rather than hard-coding them.
package test.project

import godot.api.asTranslation
import godot.scripting.Callable
import godot.scripting.Export
import godot.scripting.GodotScript

private var detachedDebugCallback: ((Long) -> Long)? = null

private var detachedMultiCallback: ((Long, String?, Boolean) -> Long)? = null

private var detachedObjectCallback: ((Long, godot.scripting.Node?, godot.scripting.RefCounted?) -> Long)? = null

class BreakStore : GodotScript() {
    @Export var label: String = "breakstore"

    @Export var hits: Long = 0

    fun kotlin_outer(note: String, times: Long, hook: Callable): String {
        hits += times
        val inner = hook.callWith(times)
        return "outer:$note:$times:$inner"
    }

    fun kotlin_inner(value: Long): String {
        hits += value
        return "inner:$value" + (if (warm == 42L) "" else "!")
    }

    fun kotlin_state(): String = "script=BreakStore label=$label hits=$hits"

    // Matrix 5.7 — a body that throws: the editor's Debugger → Errors page must list it as a Kotlin error at this
    // declaration (after every method above, so their breakpoint lines stay where the drivers read them).
    fun kotlin_fail(note: String): String {
        hits += 100
        error("panel-fail:$note")
    }

    // Matrix 5.4 (P5-119) — locals the debugger lists in a body: a destructuring declaration, a loop variable, a
    // lambda parameter. For n = 3: (first, second) = (3, 2), the loop adds Σ(step·3 − 2) over 1..3 = 12, the lambdas 1 and 2 (the second through the implicit `it`, P5-125).
    fun kotlin_tally(n: Long): Long {
        val (first, second) = Pair(n, n - 1)
        var total = 0L
        for (step in 1..n) {
            total += step * first - second
        }
        listOf(1L).forEach { unit ->
            total += unit
        }
        listOf(2L).forEach {
            total += it
        }
        return total
    }

    // Matrix 5.1/5.2 (P5-127) — brace-less bodies and `when` branch bodies on lines of their own: each becomes a
    // breakpoint/step site, and the answer must be the same with and without the hooks (control flow and values kept:
    // `if`/`when` as expressions, `continue`/`break` reaching the loop, a non-local `return`). n = 5 → "big:4:33".
    fun kotlin_branches(n: Long): String {
        var acc = 0L
        for (i in 0 until n)
            if (i % 2L == 0L)
                acc += i
            else
                acc -= 1
        val kind = when {
            acc > 3 ->
                "big"
            else ->
                "small"
        }
        var k = 0L
        while (k < 3)
            k++
        for (i in 0 until 10) {
            if (i == 2)
                continue
            if (i == 4)
                break
            k += 10
        }
        if (n < 0)
            return "negative"
        return "$kind:$acc:$k"
    }

    // Matrix 5.5 (P5-114) — fields whose type the table cannot name statically, listed by a dynamic read: an
    // inferred `MutableList<String>`, a private `Pair` (no Variant form: its toString()), and a `lateinit` that is
    // left out (reading it unassigned would throw). Declared last so the breakpoint lines above do not move.
    var recent = mutableListOf("first")
    private val origin = Pair("spawn", 7)
    lateinit var later: String

    // Matrix 5.5 (P5-115) — `by lazy` fields: `warm` is initialized by kotlin_inner, `heavy` never; the debugger shows
    // the first's value and a marker for the second, without running its initializer.
    val warm by lazy { 42L }
    private val heavy by lazy { "computed" }

    // Matrix 5.4 (P5-140) — locals declared without an initializer: `base` is listed from the statement after its
    // first assignment in the declaring block; `pending` is assigned inside both if/else bodies, which P5-140 left out
    // and P5-148 lists after the `if` (the compiler counts it definitely assigned there). n = 4 → 41.
    fun kotlin_deferred(n: Long): Long {
        val base: Long
        var pending: Long
        base = n * 10
        if (n > 0) pending = 1 else pending = 2
        val sum = base + pending
        return sum
    }

    // Matrix 5.1/5.2 (P5-147) — a brace-less body spanning lines (its call's arguments continue on the next line) is
    // a breakpoint and step site; the wrap closes after the whole statement, so the answer is unchanged. n = 4 → 12.
    fun kotlin_wrapped(n: Long): Long {
        var total = 0L
        if (n > 0)
            total += listOf(n,
                n * 2).sum()
        return total
    }

    // Matrix 5.4 (P5-148) — locals declared without an initializer and assigned in every branch of an if/else chain:
    // listed from the statement after it — `sign` (one-line branches) and `size` (blocks, through `else if`). `maybe`
    // is assigned only by an `if` with no `else`, so it is not definitely assigned there and stays out until the plain
    // `maybe = 1000` (P5-140). n = 7 → 1007.
    fun kotlin_branch_assigned(n: Long): Long {
        val sign: Long
        val size: Long
        var maybe: Long
        if (n >= 0) sign = 1 else sign = -1
        if (n > 100) {
            size = 3
        } else if (n > 5) {
            size = 2
        } else {
            size = 1
        }
        if (n > 1) maybe = n
        maybe = 1000
        return sign * (maybe + n) + size - 2
    }

    // Matrix 5.4 (P5-152) — a local every branch of a `when` with an explicit `else` assigns (`tier`) is listed after
    // the `when`; `parity`, assigned by a `when` without `else`, is not definitely assigned there and stays out until
    // its plain assignment. n = 7 → 101.
    fun kotlin_when_assigned(n: Long): Long {
        val tier: Long
        var parity: Long
        when {
            n > 10 -> tier = 2
            n > 3 -> {
                tier = 1
            }
            else -> tier = 0
        }
        when (n % 2L) {
            0L -> parity = 0
            1L -> parity = 1
        }
        parity = n % 2L
        return tier * 100 + parity
    }

    // Matrix 5.1/5.2 (P5-161) — a loop as a brace-less body is a breakpoint and step site; the loop's own break/continue
    // still bind to it. n = 4: 1+2+3+4 = 10, doubled past 100 → 160; the labelled outer loop is left by `break@outer`.
    fun kotlin_compound(n: Long): Long {
        var total = 0L
        if (n > 0)
            for (i in 1..n) total += i
        if (n > 2)
            while (total < 100) total *= 2
        outer@ for (round in 0 until 3) {
            if (round == 1)
                for (k in 0 until 5) if (k == 2) break@outer
        }
        return total
    }

    fun kotlin_structured_body(n: Long): Long {
        var total = 0L
        val lazyLocal by lazy { total += 100_000; total }
        if (n >= 0)
            if (n == 4L) {
                total += 1
            } else if (n == 2L) {
                total += 2
            } else {
                total += 3
            }
        else
            total -= 1
        if (n > 0)
            when (n) {
                4L -> total += 10
                2L -> total += 20
            }
        if (n > 0)
            try {
                if (n == 4L) throw BreakProbeException { total += 100_000 }
                total += 100
            } catch (problem: IllegalArgumentException) {
                total += problem.message?.length?.toLong() ?: 0L
            } finally {
                total += 30
            }
        if (n > 0)
            do {
                total += 1
            }
            while (total < 48)
        // The unbraced inner if must still own its else.
        if (n > 0)
            if (n == 4L)
                total += 2
            else
                total += 4
        return total + 1000
    }

    fun kotlin_condition_sites(n: Long, text: String?): Long {
        var total = 0L
        if (
            0L < n &&
            text != null &&
            2L < n
        ) {
            total += text.length
        }
        if (n >= 0)
            if (n == 4L)
                total += 10L
            else
                total += 20L
        else
            total -= 1L
        when (n) {
            4L,
            5L -> total += 100L
            else -> total += 1000L
        }
        var rounds = 0L
        if (n == 4L) {
            while (
                1L > rounds
            ) {
                rounds += 1L
            }
        }
        return total + rounds
    }

    @Export var continuationTrace: String = ""

    private fun continuationPart(tag: String, value: Byte): Byte {
        continuationTrace += tag
        return value
    }

    private fun continuationPair(first: Byte, second: Byte): Int = first * 10 + second

    private fun continuationReceiver(value: String?): String? {
        continuationTrace += "r"
        return value
    }

    private fun continuationFallback(): String {
        continuationTrace += "e"
        return "fallback"
    }

    fun kotlin_continuation_sites(value: String?): String {
        continuationTrace = ""
        val starting: Byte =
            5
        val positional = continuationPair(
            7,
            continuationPart("p", 2),
        )
        val named = continuationPair(
            second = continuationPart("s", 4),
            first = continuationPart("f", 1),
        )
        val chain = continuationReceiver(value)
            ?.drop(1)
            ?.uppercase()
            ?: continuationFallback()
        return "$starting:$positional:$named:$chain:$continuationTrace"
    }

    private inline fun continuationInline(enter: Boolean, block: () -> Byte): Byte = if (enter) block() else 0

    private fun continuationExit(): String {
        continuationTrace += "n"
        return "early:$continuationTrace"
    }

    private fun continuationCondition(): Boolean {
        continuationTrace += "b"
        return true
    }

    private fun continuationOr(): Boolean {
        continuationTrace += "o"
        return true
    }

    private fun continuationArray(): IntArray {
        continuationTrace += "a"
        return intArrayOf(2, 3)
    }

    private fun continuationSpread(vararg values: Int): Int = values.sum()

    fun kotlin_inline_continuation(mode: Long): String {
        continuationTrace = ""
        val selected = continuationInline(
            mode != 0L,
            {
                continuationTrace += "i"
                if (mode == 1L) return (
                    continuationExit()
                )
                return@continuationInline (
                    continuationPart("l", 4)
                )
            },
        )
        val evaluated = mode == 2L &&
            continuationCondition()
        val alternative = mode != 2L ||
            continuationOr()
        val spread = continuationSpread(
            *continuationArray(),
        )
        return "$selected:$evaluated:$alternative:$spread:$continuationTrace"
    }
    private fun continuationReference(): Byte = continuationPart("r", 6)

    private fun continuationBoundReceiver(value: String): String {
        continuationTrace += "b"
        return value
    }

    private fun continuationUseSam(callback: ContinuationSam): Boolean {
        continuationTrace += "s"
        return callback.read() == 6.toByte()
    }

    fun kotlin_callable_continuations(mode: Long): String {
        continuationTrace = ""
        val bound =
            continuationBoundReceiver(
                "bound",
            )::length
        val unbound =
            String::length
        val inline = continuationInline(
            true,
            ::continuationReference,
        )
        val converted = mode != 0L && continuationUseSam(
            { continuationPart("l", 6) },
        )
        val adapted = continuationUseSam(
            ::continuationReference,
        )
        return "${bound.name}:${bound.get()}:${unbound.get("text")}:$inline:$converted:$adapted:$continuationTrace"
    }
    private fun continuationTypeValue(tag: String, value: Any): Any {
        continuationTrace += tag
        return value
    }

    fun kotlin_type_continuations(text: Boolean): String {
        continuationTrace = ""
        val value: Any = if (text) "abc" else 12L
        val safe =
            continuationTypeValue("c", value) as? String
        val matches =
            continuationTypeValue("i", value) is String
        val differs =
            continuationTypeValue("n", value) !is String
        val strict = if (matches) {
            val cast =
                continuationTypeValue("s", value) as String
            cast.length
        } else -1
        return "$safe:$matches:$differs:$strict:$continuationTrace"
    }

    private fun continuationSyntheticPair(): ContinuationPair {
        continuationTrace += "p"
        return ContinuationPair { continuationTrace += it }
    }

    private fun continuationInterpolation(): String {
        continuationTrace += "i"
        return "interpolated"
    }

    fun kotlin_synthetic_continuations(evaluate: Boolean): String {
        continuationTrace = ""
        if (!evaluate) return "skipped"
        val (
            left,
            right,
        ) =
            continuationSyntheticPair()
        val label =
            "$left/$right"
        val description = """${
            continuationInterpolation()
        }:$label"""
        return "$description:$continuationTrace"
    }
    private fun continuationIndex(): Int {
        continuationTrace += "x"
        return 0
    }

    private fun continuationIncrement(): Int {
        continuationTrace += "v"
        return 2
    }

    fun kotlin_indexed_continuations(evaluate: Boolean): String {
        continuationTrace = ""
        val values = mutableListOf(4, 5)
        if (evaluate) {
            values[
                continuationIndex()
            ] +=
                continuationIncrement()
        }
        return "${values[0]}:$continuationTrace"
    }

    fun kotlin_grouped_index_operands(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var observed = 1L
        val board = ContinuationGroupedBoard { continuationTrace += it }
        fun target(mark: String): ContinuationGroupedBoard {
            observed += 4L
            continuationTrace += mark
            return board
        }
        fun index(mark: String, value: Int): Int {
            observed += 2L
            continuationTrace += mark
            return value
        }
        fun delta(): Long {
            observed += 8L
            continuationTrace += "v"
            return 5L
        }
        val read = target("t")[
            /* read row opener */ (
                run { index("r", 1) }
            ),
            /* read column opener */ (index("c", 2)),
        ]
        target("T")[
            /* update row opener */ (
                run { index("R", 1) }
            ),
            /* update column opener */ (index("C", 2)),
        ] += delta()
        val explicit = target("x").get(
            /* explicit row group */ (index("y", 1)),
            /* explicit column group */ (index("z", 2)),
        )
        return "$read:$explicit:${board.stored}:$observed:$continuationTrace"
    }

    fun kotlin_grouped_index_assignments(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var observed = 1L
        val board = ContinuationGroupedBoard { continuationTrace += it }
        fun target(mark: String): ContinuationGroupedBoard {
            observed += 4L
            continuationTrace += mark
            return board
        }
        fun index(mark: String, position: Int): Int {
            observed += 2L
            continuationTrace += mark
            return position
        }
        fun value(mark: String, assigned: Long): Long {
            observed += 8L
            continuationTrace += mark
            return assigned
        }
        target("a")[
            /* setter row opener */ (
                run { index("r", 1) }
            ),
            /* setter column opener */ (index("c", 2)),
        ] =
            /* assigned value group */ (value("v", 17L))
        val first = board.stored
        target("x").set(
            /* explicit setter row */ (index("y", 1)),
            /* explicit setter column */ (index("z", 2)),
            /* explicit setter value */ (value("w", 37L)),
        )
        return "$first:${board.stored}:$observed:$continuationTrace"
    }

    private fun continuationUpdateIndex(tag: String): Int {
        continuationTrace += tag
        return 0
    }

    private fun continuationUpdateValue(tag: String, value: Int): Int {
        continuationTrace += tag
        return value
    }

    fun kotlin_indexed_updates(apply: Boolean): String {
        continuationTrace = ""
        val values = mutableListOf(20)
        var prefix = -1
        var postfix = -1
        var predec = -1
        var postinc = -1
        if (apply) {
            values[
                continuationUpdateIndex("a")
            ] -=
                continuationUpdateValue("b", 2)
            values[
                continuationUpdateIndex("c")
            ] *=
                continuationUpdateValue("d", 3)
            values[
                continuationUpdateIndex("e")
            ] /=
                continuationUpdateValue("f", 2)
            values[
                continuationUpdateIndex("g")
            ] %=
                continuationUpdateValue("h", 5)
            prefix = ++values[
                continuationUpdateIndex("i")
            ]
            postfix = values[
                continuationUpdateIndex("j")
            ]--
            predec = --values[
                continuationUpdateIndex("k")
            ]
            postinc = values[
                continuationUpdateIndex("l")
            ]++
        }
        return "${values[0]}:$prefix:$postfix:$predec:$postinc:$continuationTrace"
    }

    private fun continuationElvisSubject(missing: Boolean): String? {
        continuationTrace += "s"
        return if (missing) null else "present"
    }

    private fun continuationElvisFallback(): String {
        continuationTrace += "f"
        return "replacement"
    }

    fun kotlin_split_elvis(missing: Boolean): String {
        continuationTrace = ""
        val value = continuationElvisSubject(missing)
            ?:
            continuationElvisFallback()
        return "$value:$continuationTrace"
    }

    private fun continuationBoolean(tag: String, value: Boolean): Boolean {
        continuationTrace += tag
        return value
    }

    fun kotlin_split_operators(enabled: Boolean): String {
        continuationTrace = ""
        val and = (
            continuationBoolean("a", enabled)
        ) &&
            continuationBoolean("b", true)
        val or = (
            continuationBoolean("c", !enabled)
        ) ||
            continuationBoolean("d", true)
        val chain = continuationReceiver(if (enabled) "text" else null)
            ?.
            drop(1)
            ?.
            uppercase()
        val size = (chain ?: "fallback")
            .
            length
        return "$and:$or:$chain:$size:$continuationTrace"
    }

    fun kotlin_operator_trivia(present: Boolean): String {
        continuationTrace = ""
        val chain = continuationReceiver(if (present) "text" else null)
            ?.
            // This ?. is comment text.

            drop(1)
        val label = chain
            ?:
            /* Ignore a nested comment with another operator.
                /* ?. */
            */

            continuationElvisFallback()
        val size = continuationReceiver(label)!!
            .

            // Ignore this comment before the getter.
            length
        return "$label:$size:$continuationTrace"
    }

    fun kotlin_trailing_operators(present: Boolean): String {
        continuationTrace = ""
        val chain = continuationReceiver(if (present) "text" else null)?.
            /* The ?. in this comment is trivia. */ drop(1)
        val label = chain ?:
            /* The ?: in this comment is trivia. */ continuationElvisFallback()
        val size = continuationReceiver(label)!!.
            /* The . in this comment is trivia. */ length
        return "$label:$size:$continuationTrace"
    }

    fun kotlin_unbraced_operators(positive: Boolean): String {
        continuationTrace = ""
        val signed = if (positive)
            -continuationPart("a", 2)
        else
            +continuationPart("b", 3)
        val grouped = when (signed) {
            -2 -> (
                continuationPart("c", 4)
            )
            else -> (
                continuationPart("d", 5)
            )
        }
        return "$signed:$grouped:$continuationTrace"
    }

    private fun continuationMembershipInput(tag: String, value: Int): Int {
        continuationTrace += tag
        return value
    }

    private fun continuationMembershipMember(tag: String, limit: Int): ContinuationMembership {
        continuationTrace += tag
        return ContinuationMembership(limit) { continuationTrace += "c" }
    }

    private fun continuationMembershipExtension(tag: String, limit: Int): ContinuationExtensionMembership {
        continuationTrace += tag
        return ContinuationExtensionMembership(limit)
    }

    private operator fun ContinuationExtensionMembership.contains(value: Int): Boolean {
        continuationTrace += "z"
        return value < limit
    }

    fun kotlin_membership_continuations(enabled: Boolean): String {
        continuationTrace = ""
        val permitted = enabled &&
            (continuationMembershipInput("a", 2) in
                continuationMembershipMember("b", 4))
        val rejected = !enabled &&
            (continuationMembershipInput("x", 7) !in
                /* !in and in are trivia here. */ continuationMembershipExtension("y", 4))
        val selected = when (continuationMembershipInput("s", 2)) {
            in
                continuationMembershipMember("d", 4) -> 11
            else -> 13
        }
        return "$permitted:$rejected:$selected:$continuationTrace"
    }

    private fun continuationRangeStart(tag: String, value: Long): ContinuationRangeStart {
        continuationTrace += tag
        return ContinuationRangeStart(value) { continuationTrace += it }
    }

    private fun continuationRangeEnd(tag: String, value: Long): Long {
        continuationTrace += tag
        return value
    }

    fun kotlin_split_type_operands(enabled: Boolean): String {
        continuationTrace = ""
        var observed = 1L
        fun value(mark: String): Any {
            continuationTrace += mark
            observed += 2L
            return if (enabled) "ok" else 3L
        }
        val safe = value("s") as?
            /* safe cast type */ String
        val tested = value("i") is
            /* positive test type */ String
        val rejected = value("n") !is
            /* negative test type */ String
        val hard = try {
            value("h") as
                /* checked cast type */ String
        } catch (_: ClassCastException) {
            continuationTrace += "e"
            "caught"
        }
        val conditional = enabled && (value("t") is
            /* optional test type */ String)
        return "$safe:$tested:$rejected:$hard:$conditional:$observed:$continuationTrace"
    }

    fun kotlin_grouped_membership(enabled: Boolean): String {
        continuationTrace = ""
        var observed = 1L
        fun value(mark: String, number: Long): Long {
            continuationTrace += mark
            observed += 2L
            return number
        }
        fun bucket(mark: String, max: Long, checked: String): ContinuationMembershipBucket {
            continuationTrace += mark
            observed += 4L
            return ContinuationMembershipBucket(max) { continuationTrace += checked; observed += 8L }
        }
        val inside = value("l", 3L) in
            /* membership opener */ (
                run { bucket("r", 5L, "c") }
            )
        val outside = value("L", 9L) !in
            /* negated membership right */ (run { bucket("R", 5L, "C") })
        val conditional = enabled && (value("s", 2L) in
            /* conditional membership right */ (run { bucket("t", 2L, "u") }))
        val explicit = bucket("x", 1L, "z").contains(
            /* explicit contains argument */ (value("y", 0L))
        )
        return "$inside:$outside:$conditional:$explicit:$observed:$continuationTrace"
    }

    fun kotlin_custom_range_continuations(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:$continuationTrace"
        val closed = (continuationRangeStart("l", 2L) ..
            /* The inclusive upper endpoint runs after the lower endpoint. */ continuationRangeEnd("r", 5L)).contains(5L)
        val open = (continuationRangeStart("L", 2L) ..<
            /* .. and ..< are trivia here. */ continuationRangeEnd("R", 5L)).contains(5L)
        return "$closed:$open:$continuationTrace"
    }

    fun kotlin_grouped_custom_ranges(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var observed = 7L
        val closed = (continuationRangeStart("l", 2L) ..
            /* closed upper group */ (run { observed += 2L; continuationRangeEnd("r", 5L) })).contains(5L)
        val open = (continuationRangeStart("L", 2L) ..<
            /* half-open upper group */ (
                run { observed += 4L; continuationRangeEnd("R", 5L) }
            )).contains(5L)
        val explicit = continuationRangeStart("x", 2L).rangeTo(
            /* explicit range call group */ (continuationRangeEnd("y", 5L))
        ).contains(5L)
        return "$closed:$open:$explicit:$observed:$continuationTrace"
    }

    fun kotlin_explicit_range_call(): String {
        continuationTrace = ""
        val closed = continuationRangeStart("x", 2L).rangeTo(
            /* An explicit method call is not a source range token. */ continuationRangeEnd("y", 5L)
        ).contains(5L)
        return "$closed:$continuationTrace"
    }

    private fun continuationPropertyOwner(tag: String, enabled: Boolean,
                                          holder: ContinuationPropertyHolder): ContinuationPropertyHolder? {
        continuationTrace += tag
        return if (enabled) holder else null
    }

    private fun continuationPropertyDelta(): Int {
        continuationTrace += "r"
        return 4
    }

    fun kotlin_custom_property_updates(enabled: Boolean): String {
        continuationTrace = ""
        val holder = ContinuationPropertyHolder { continuationTrace += it }
        continuationPropertyOwner("a", enabled, holder)
            ?.
            observed +=
                continuationPropertyDelta()
        val prefix = ++continuationPropertyOwner("b", true, holder)!!
            .
            observed
        val postfix = continuationPropertyOwner("c", true, holder)!!
            .
            observed--
        return "${prefix.value}:${postfix.value}:${holder.result()}:$continuationTrace"
    }

    private fun continuationIndexedOwner(tag: String, board: ContinuationIndexedBoard): ContinuationIndexedBoard {
        continuationTrace += tag
        return board
    }

    private fun continuationIndexedAxis(tag: String, axis: Int): Int {
        continuationTrace += tag
        return axis
    }

    fun kotlin_custom_indexed_updates(enabled: Boolean): String {
        continuationTrace = ""
        val board = ContinuationIndexedBoard { continuationTrace += it }
        if (enabled) {
            continuationIndexedOwner("a", board)[ // This ] remains trivia.
                /* skip [ in comments */ continuationIndexedAxis("x", 1),
                continuationIndexedAxis("y", 2),
            ] +=
                continuationPropertyDelta()
        }
        val prior = continuationIndexedOwner("b", board)[ /* continuation begins after [ */
            /* first axis */ continuationIndexedAxis("m", 1),
            continuationIndexedAxis("n", 2),
        ]--
        val current = ++continuationIndexedOwner("c", board)[ // prefix update
            continuationIndexedAxis("v", 1),
            /* second axis */ continuationIndexedAxis("w", 2),
        ]
        return "${prior.value}:${current.value}:${board.result()}:$continuationTrace"
    }

    private fun continuationDecision(tag: String, value: Boolean): ContinuationDecision {
        continuationTrace += tag
        return ContinuationDecision(value) { continuationTrace += "!" }
    }

    fun kotlin_unbraced_negation(outer: Boolean, inner: Boolean): String {
        continuationTrace = ""
        val selected = if (continuationBoolean("o", outer))
            if (continuationBoolean("i", inner))
                /* ! in this comment is trivia. */ !continuationDecision("a", false)
            else
                !continuationDecision("b", true)
        else
            !continuationDecision("c", false)
        var remaining = 1L
        while (continuationBoolean("w", remaining-- > 0L))
            !continuationDecision("d", false)
        var doRemaining = 1L
        do
            !continuationDecision("t", true)
        while (continuationBoolean("q", --doRemaining > 0L))
        return "$selected:$continuationTrace"
    }

    fun kotlin_multiline_boolean_calls(flag: Boolean, alternative: Boolean): String {
        continuationTrace = ""
        var total = 0L
        if (
            /* condition trivia */ continuationBoolean("i", flag)
        ) {
            total += 1L
        }
        val branch = when {
            continuationBoolean("a", flag) -> 2L
            continuationBoolean("b", alternative) -> 4L
            else -> 8L
        }
        return "$total:$branch:$continuationTrace"
    }

    private fun continuationLoopCondition(tag: String, iteration: Long, limit: Long): Boolean {
        continuationTrace += tag
        return iteration < limit
    }

    fun kotlin_unbraced_loops(rounds: Long): String {
        continuationTrace = ""
        var entered = 0L
        while (continuationLoopCondition("w", entered++, rounds))
            -continuationPart("a", 2)
        var repeated = 0L
        do
            +continuationPart("b", 3)
        while (continuationLoopCondition("d", ++repeated, rounds))
        for (index in 0L until rounds)
            (
                continuationPart("c", 4)
            )
        return "$entered:$repeated:$continuationTrace"
    }

    fun kotlin_loop_header_and_destructuring(rounds: Long): String {
        continuationTrace = ""
        var entered = 0L
        while (
            continuationLoopCondition("x", entered++, rounds)
        ) {
            continuationPart("a", 2)
        }
        var repeated = 0L
        do {
            continuationPart("b", 3)
        } while (
            continuationLoopCondition("y", ++repeated, rounds)
        )
        val pairs = List(rounds.toInt()) { ContinuationPair { tag -> continuationTrace += tag } }
        for ((left, right) in pairs)
            (
                continuationPart("z", (left + right).toByte())
            )
        return "$entered:$repeated:$continuationTrace"
    }

    private fun continuationForRange(rounds: Long): LongRange {
        continuationTrace += "r"
        return 1L..rounds
    }

    private fun continuationForValues(rounds: Long): ContinuationIterable {
        continuationTrace += "v"
        return ContinuationIterable(rounds) { tag -> continuationTrace += tag }
    }

    fun kotlin_for_sources(rounds: Long): String {
        continuationTrace = ""
        var total = 0L
        for (value in
            continuationForRange(rounds)
        ) {
            total += value
        }
        for (value in
            (
                continuationForValues(rounds)
            )
        ) {
            total += value
        }
        return "$total:$continuationTrace"
    }

    private fun continuationThrowLabel(tag: String): String {
        continuationTrace += tag
        return tag
    }

    private fun continuationThrowValue(tag: String): IllegalArgumentException =
        IllegalArgumentException(continuationThrowLabel(tag))

    fun kotlin_throw_sources(mode: Long): String {
        continuationTrace = ""
        try {
            continuationTrace += "s"
            if (mode == 1L) {
                throw
                    continuationThrowValue("a")
            }
            if (mode == 2L) {
                throw (
                    IllegalArgumentException(continuationThrowLabel("b"))
                )
            }
            continuationTrace += "n"
        } catch (error: IllegalArgumentException) {
            continuationTrace += "c"
        } finally {
            continuationTrace += "f"
        }
        return continuationTrace
    }

    private fun continuationReturnPart(tag: String, value: Int): Int {
        continuationTrace += tag
        return value
    }

    fun kotlin_return_sources(mode: Long): godot.scripting.Vector2i {
        continuationTrace = ""
        try {
            continuationTrace += "s"
            if (mode == 1L) {
                return (
                    godot.scripting.Vector2i(continuationReturnPart("a", 1), continuationReturnPart("b", 2))
                )
            }
            val pair = run selected@{
                if (mode == 2L) {
                    return@selected (
                        godot.scripting.Vector2i(continuationReturnPart("c", 3), continuationReturnPart("d", 4))
                    )
                }
                godot.scripting.Vector2i(continuationReturnPart("n", 0), 0)
            }
            continuationTrace += "l"
            return pair
        } finally {
            continuationTrace += "f"
        }
    }

    private fun continuationLiveLocal(value: Long): Long = value

    fun kotlin_continuation_live_locals(n: Long): Long {
        var subtotal = n
        val fixed = 10L
        val result = listOf(
            run { subtotal += 4L; subtotal },
            continuationLiveLocal(subtotal),
        ).sum()
        return result + fixed
    }

    private fun continuationNestedScalar(value: Long): Long = value
    private fun continuationOuterScalar(value: Long): Long = value

    fun kotlin_continuation_scoped_locals(n: Long): Long {
        var subtotal = n
        var inherited = n + 1L
        var nestedResult = 0L
        if (n > 0L) {
            var subtotal = n + 10L
            val fixed = 10L
            val result = listOf(
                run { subtotal += 4L; inherited += 5L; subtotal },
                continuationNestedScalar(subtotal),
            ).sum()
            nestedResult = result + fixed
        }
        val tail = listOf(
            run { subtotal += 7L; subtotal },
            continuationOuterScalar(subtotal),
        ).sum()
        return nestedResult + tail + inherited
    }

    private fun continuationDelayedInit(value: Long): Long = value
    private fun continuationDelayedLive(value: Long): Long = value

    fun kotlin_continuation_delayed_locals(n: Long): Long {
        var subtotal: Long
        subtotal =
            continuationDelayedInit(n)
        var branchTotal: Long
        val fixed: Long
        when (n) {
            3L -> {
                branchTotal = n + 1L
                fixed = 11L
            }
            0L -> {
                branchTotal = 0L
                fixed = 19L
            }
            else -> return -10L
        }
        var cleanup = 0L
        var caught: Long
        try {
            when (n) {
                0L -> throw IllegalArgumentException("expected branch")
                else -> caught = n * 2L
            }
        } catch (_: IllegalArgumentException) {
            caught = 10L
        } finally {
            cleanup += 1L
        }
        var maybe: Long
        if (n < 2L) {
            maybe = n
            continuationTrace += maybe.toString()
        }
        val result = listOf(
            run { subtotal += 4L; branchTotal += 5L; caught += 7L; subtotal },
            continuationDelayedLive(subtotal + branchTotal + fixed + caught),
        ).sum()
        return result + cleanup
    }

    private fun continuationInlineCaptured(value: Long): Long = value
    private fun continuationOpaqueCaptured(value: Long): Long = value
    private fun continuationInvoke(body: () -> Long): Long = body()

    fun kotlin_continuation_captured_locals(n: Long): Long {
        var subtotal = n
        val inlined = run {
            var delta = n + 1L
            val result = listOf(
                run { subtotal += 4L; delta += 5L; subtotal },
                continuationInlineCaptured(subtotal + delta),
            ).sum()
            result
        }
        val opaque = continuationInvoke {
            val result = listOf(
                run { subtotal += 2L; subtotal },
                continuationOpaqueCaptured(subtotal),
            ).sum()
            result
        }
        return inlined + opaque
    }

    private fun continuationScopeLet(value: Long): Long = value
    private fun continuationScopeAlso(value: Long): Long = value
    private fun continuationScopeApply(value: Long): Long = value
    private fun continuationScopeWith(value: Long): Long = value

    fun kotlin_continuation_scope_function_locals(n: Long): Long {
        var subtotal = n
        var it = 100L
        val letResult = 11L.let { subtotal ->
            var delta = n
            val result = listOf(
                run { it += 5L; delta += 2L; subtotal },
                continuationScopeLet(subtotal + it + delta),
            ).sum()
            result
        }
        val alsoResult = 13L.also {
            val result = listOf(
                run { subtotal += 4L; it },
                continuationScopeAlso(subtotal + it),
            ).sum()
            continuationTrace += result.toString()
        }
        val applied = mutableListOf<Long>().apply {
            val result = listOf(
                run { subtotal += 6L; add(subtotal); subtotal },
                continuationScopeApply(subtotal + first()),
            ).sum()
            add(result)
        }
        val withResult = with(applied) {
            val result = listOf(
                run { subtotal += 8L; first() },
                continuationScopeWith(subtotal + last()),
            ).sum()
            result
        }
        return letResult + alsoResult + applied.sum() + withResult + subtotal + it
    }

    private inline fun continuationDirectInvoke(value: Long, body: (Long) -> Long): Long =
        continuationModuleBridge(value, body)
    private inline fun continuationCrossInvoke(value: Long, crossinline body: (Long) -> Long): Long = body(value)
    private fun continuationDirectInlineScalar(value: Long): Long = value
    private fun continuationCrossInlineScalar(value: Long): Long = value

    fun kotlin_continuation_custom_inline_locals(n: Long): Long {
        var total = n
        var shared = n + 1L
        val direct = continuationDirectInvoke(10L) { total ->
            var delta = n
            val result = listOf(
                run { shared += 5L; delta += 4L; total },
                continuationDirectInlineScalar(total + shared + delta),
            ).sum()
            result
        }
        val cross = continuationCrossInvoke(12L) { value ->
            val result = listOf(
                run { total += 2L; value },
                continuationCrossInlineScalar(total + value),
            ).sum()
            result
        }
        return direct + cross + total + shared
    }

    private fun continuationCrossFileInlineScalar(value: Long): Long = value
    private fun continuationCrossFileFallbackScalar(value: Long): Long = value

    fun kotlin_continuation_cross_file_locals(n: Long): Long {
        var total = n
        var tally = n + 1L
        val fresh = continuationModuleInvoke(11L) { total ->
            var local = n + 2L
            val result = listOf(
                run { tally += 5L; local += 6L; total },
                continuationCrossFileInlineScalar(total + tally + local),
            ).sum()
            result
        }
        var order = "start"
        val fallback = 1L + continuationModuleTransformed(13L, { order += ":before" }) { value ->
            val result = listOf(
                run { order += ":body"; total += 7L; value },
                continuationCrossFileFallbackScalar(total + value),
            ).sum()
            result
        }
        return if (order == "start:before:body") fresh + fallback + total + tally else -1L
    }

    private fun continuationBranchInlineScalar(value: Long): Long = value

    fun kotlin_continuation_branch_inline_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val result = continuationModuleBranch(n > 0L, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationBranchInlineScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return result + calls + count
    }

    private fun continuationNestedBranchInlineScalar(value: Long): Long = value

    fun kotlin_continuation_nested_branch_inline_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val result = continuationModuleNested(n > 0L, n == 0L, 11L, 13L, 17L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationNestedBranchInlineScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return result + calls + count
    }

    private fun continuationComputedGuardScalar(value: Long): Long = value

    fun kotlin_continuation_computed_guard_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val result = continuationModuleComputed(n > 0L, n == 0L, n == -1L, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationComputedGuardScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return result + calls + count
    }

    private fun continuationSubjectGuardScalar(value: Long): Long = value

    fun kotlin_continuation_subject_guard_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val result = continuationModuleSubject(n, 11L, 13L, 17L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationSubjectGuardScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return result + calls + count
    }

    private fun continuationIntSubjectScalar(value: Long): Long = value
    private fun continuationCharSubjectScalar(value: Long): Long = value

    fun kotlin_continuation_grouped_subject_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleIntSubject(n.toInt(), 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleCharSubject(('a'.code + n.toInt()).toChar(), 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationCharSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + calls + count
    }

    private fun continuationRangeSubjectScalar(value: Long): Long = value

    fun kotlin_continuation_range_subject_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val result = continuationModuleRangeSubject(n, 11L, 13L, 17L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationRangeSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return result + calls + count
    }

    private fun continuationIntRangeScalar(value: Long): Long = value
    private fun continuationCharRangeScalar(value: Long): Long = value
    private fun continuationLongRangeScalar(value: Long): Long = value

    fun kotlin_continuation_builtin_range_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleIntRange(n.toInt(), 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleCharRange(('a'.code + n.toInt()).toChar(), 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationCharRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val third = continuationModuleLongRange(n, 23L, 29L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationLongRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + count
    }

    private fun continuationParameterRangeScalar(value: Long): Long = value

    fun kotlin_continuation_parameter_range_locals(n: Long): Long {
        var count = n
        var calls = 0L
        var bounds = 0L
        val result = continuationModuleParameterRange(
            n,
            run { bounds = bounds * 10L + 1L; 1L },
            run { bounds = bounds * 10L + 2L; 3L },
            run { bounds = bounds * 10L + 3L; 8L },
            11L, 13L, 17L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationParameterRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return result + calls + count + bounds
    }

    private fun continuationTypeSubjectScalar(value: Long): Long = value

    fun kotlin_continuation_type_subject_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val result = continuationModuleTypeSubject(
            when (n) {
                1L -> "text"
                2L -> 42L
                3L -> true
                else -> null
            },
            11L, 13L, 17L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationTypeSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return result + calls + count
    }

    private fun continuationComputedRangeScalar(value: Long): Long = value

    fun kotlin_continuation_computed_range_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val result = continuationModuleComputedRange(n, 0L, 4L, 8L, 11L, 13L, 17L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationComputedRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return result + calls + count
    }

    private fun continuationReifiedSubjectScalar(value: Long): Long = value

    fun kotlin_continuation_reified_subject_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val result = continuationModuleReifiedSubject<String?>(
            when (n) {
                1L -> "text"
                2L -> 42L
                3L -> true
                else -> null
            },
            n != 4L, 11L, 13L, 17L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationReifiedSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return result + calls + count
    }

    private fun continuationIntProductRangeScalar(value: Long): Long = value
    private fun continuationLongProductRangeScalar(value: Long): Long = value

    fun kotlin_continuation_product_range_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleIntProductRange(n.toInt(), Int.MAX_VALUE, 2, 1, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntProductRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleLongProductRange(n, Long.MAX_VALUE, 2L, 1L, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationLongProductRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + calls + count
    }

    private fun continuationIntDivisionRangeScalar(value: Long): Long = value
    private fun continuationLongDivisionRangeScalar(value: Long): Long = value
    private fun continuationDynamicDivisionRangeScalar(value: Long): Long = value

    fun kotlin_continuation_division_range_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleIntDivisionRange(n.toInt(), Int.MIN_VALUE, -3, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntDivisionRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleLongDivisionRange(n, Long.MIN_VALUE, -8L, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationLongDivisionRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val third = continuationModuleDynamicDivisionRange(n, -6L, 2L, -1L, 23L, 29L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationDynamicDivisionRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + count
    }

    private fun continuationIntBitwiseRangeScalar(value: Long): Long = value
    private fun continuationLongBitwiseRangeScalar(value: Long): Long = value

    fun kotlin_continuation_bitwise_range_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleIntBitwiseRange(n.toInt(), Int.MIN_VALUE, 0x55, 4, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntBitwiseRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleLongBitwiseRange(n, 0L, 1L, 4L, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationLongBitwiseRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + calls + count
    }

    private fun continuationIntShiftRangeScalar(value: Long): Long = value
    private fun continuationLongShiftRangeScalar(value: Long): Long = value
    private fun continuationOpaqueShiftRangeScalar(value: Long): Long = value

    fun kotlin_continuation_shift_range_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleIntShiftRange(n.toInt(), -1, 33, -16, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntShiftRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleLongShiftRange(n, -16L, 65, Long.MIN_VALUE, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationLongShiftRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueShiftRange(n, -4L, 6L, 23L, 29L, { reads += 1L; 1 }) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueShiftRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationNarrowedRangeScalar(value: Long): Long = value
    private fun continuationWidenedRangeScalar(value: Long): Long = value
    private fun continuationOpaqueConversionRangeScalar(value: Long): Long = value

    fun kotlin_continuation_conversion_range_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleNarrowedRange(n.toInt(), Long.MIN_VALUE + 0xffff_fffcL, 0x1_0000_0002L, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationNarrowedRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleWidenedRange(n, -5, 5, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationWidenedRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueConversionRange(n, 6L, 23L, 29L, { reads += 1L; -6 }) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueConversionRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationIntRelationScalar(value: Long): Long = value
    private fun continuationLongRelationScalar(value: Long): Long = value
    private fun continuationOpaqueRelationScalar(value: Long): Long = value

    fun kotlin_continuation_relation_guard_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleIntRelation(n.toInt(), -3, 2, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntRelationScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleLongRelation(n, -5L, 5L, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationLongRelationScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueRelation(n, 4L, 23L, 29L, { reads += 1L; true }) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueRelationScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationIntEqualityScalar(value: Long): Long = value
    private fun continuationLongEqualityScalar(value: Long): Long = value
    private fun continuationOpaqueEqualityScalar(value: Long): Long = value

    fun kotlin_continuation_equality_guard_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleIntEquality(n.toInt(), -3, 2, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntEqualityScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleLongEquality(n, -5L, 5L, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationLongEqualityScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueEquality(
            n, 5L, ContinuationEqualitySubject(42) { reads += 1L }, ContinuationEqualitySubject(42) {}, 23L, 29L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueEqualityScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationBooleanEqualityScalar(value: Long): Long = value
    private fun continuationCharEqualityScalar(value: Long): Long = value
    private fun continuationOpaqueBooleanEqualityScalar(value: Long): Long = value

    fun kotlin_continuation_boolean_char_guard_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleBooleanEquality(n > 0L, n % 2L == 0L, true, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationBooleanEqualityScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleCharEquality(
            when (n) {
                -2L, 3L -> 'a'
                -1L, 1L, 4L -> 'β'
                0L -> '\u0000'
                else -> '\uffff'
            },
            'a', 'β', 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationCharEqualityScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueBooleanEquality(n != 4L, false, 23L, 29L, { reads += 1L; true }) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueBooleanEqualityScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationNumericNullScalar(value: Long): Long = value
    private fun continuationBooleanCharNullScalar(value: Long): Long = value
    private fun continuationOpaqueNullScalar(value: Long): Long = value

    fun kotlin_continuation_primitive_null_guard_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleNumericNull(
            if (n % 2L == 0L) null else n.toInt(), if (n % 3L == 0L) null else n, 11L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationNumericNullScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleBooleanCharNull(
            if (n % 2L == 0L) null else n % 3L != 0L, if (n % 3L == 0L) null else '\u0000', 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationBooleanCharNullScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueNull(n != 6L, 23L, 29L, { reads += 1L; null }) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueNullScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationIntComputedSubjectScalar(value: Long): Long = value
    private fun continuationLongComputedSubjectScalar(value: Long): Long = value
    private fun continuationOpaqueComputedSubjectScalar(value: Long): Long = value

    fun kotlin_continuation_computed_subject_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleIntComputedSubject(n.toInt(), 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntComputedSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleLongComputedSubject(n.toInt(), -4L, 4L, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationLongComputedSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueSubject(n != 3L, 23L, 29L, { reads += 1L; 2L }) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueComputedSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationIntComputedLabelScalar(value: Long): Long = value
    private fun continuationLongComputedLabelScalar(value: Long): Long = value
    private fun continuationOpaqueComputedLabelScalar(value: Long): Long = value

    fun kotlin_continuation_computed_label_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleIntComputedLabel(n.toInt(), -3, 1, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntComputedLabelScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleLongComputedLabel(n, -1, 2, 17L, 21L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationLongComputedLabelScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueLabel(n, 3L, 23L, 29L, { reads += 1L; 0L }) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueComputedLabelScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationStarReifiedScalar(value: Long): Long = value
    private fun continuationNestedReifiedScalar(value: Long): Long = value
    private fun continuationOpaqueReifiedScalar(value: Long): Long = value

    fun kotlin_continuation_parameterized_reified_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val payload: Any? = when (n) {
            -3L -> listOf("text")
            -2L -> listOf(42L)
            -1L -> mapOf("key" to listOf(8L))
            0L -> null
            1L -> mapOf(1 to listOf("text"))
            2L -> 42L
            else -> "text"
        }
        val first = continuationModuleReifiedSubject<List<*>>(payload, n != 0L, 11L, 13L, 17L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationStarReifiedScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleReifiedMap<Long>(payload, n != 0L, 23L, 29L, 31L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationNestedReifiedScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueReifiedSubject<List<String>>(
            n != 3L, 37L, 41L, { reads += 1L; listOf(0L) },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueReifiedScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationLongIntRangeScalar(value: Long): Long = value
    private fun continuationIntLongRangeScalar(value: Long): Long = value
    private fun continuationOpaqueMixedRangeScalar(value: Long): Long = value

    fun kotlin_continuation_mixed_integer_range_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleLongIntRange(n, Long.MAX_VALUE, 3L, 1, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationLongIntRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleIntLongRange(n, -2, 1L, 1, 2L, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntLongRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueMixedRange(n, -6L, 2L, 23L, 29L, { reads += 1L; 2 }) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueMixedRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationLongIntQuotientRangeScalar(value: Long): Long = value
    private fun continuationIntLongQuotientRangeScalar(value: Long): Long = value
    private fun continuationOpaqueQuotientRangeScalar(value: Long): Long = value

    fun kotlin_continuation_mixed_quotient_range_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleLongIntQuotientRange(n, Long.MIN_VALUE, 6L, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationLongIntQuotientRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleIntLongQuotientRange(n, -13, -7, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntLongQuotientRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueQuotientRange(n, -8L, 2L, 23L, 29L, { reads += 1L; 2 }) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueQuotientRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationComputedCharRangeScalar(value: Long): Long = value
    private fun continuationWrappedCharRangeScalar(value: Long): Long = value
    private fun continuationOpaqueCharRangeScalar(value: Long): Long = value

    private fun continuationCharRangeSelector(n: Long): Char = when (n) {
        0L -> '\u0000'
        1L -> 'a'
        2L -> 'b'
        3L -> 'c'
        4L -> 'd'
        5L -> 'β'
        else -> '\uffff'
    }

    fun kotlin_continuation_computed_char_range_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleComputedCharRange(continuationCharRangeSelector(n), 'a', 'e', 1, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationComputedCharRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleWrappedCharRange(continuationCharRangeSelector(n), '\uffff', 'b', 1, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationWrappedCharRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueCharRange(continuationCharRangeSelector(n), 'a', 'd', 23L, 29L, { reads += 1L; 0 }) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueCharRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationComputedCharSubjectScalar(value: Long): Long = value
    private fun continuationComputedCharLabelScalar(value: Long): Long = value
    private fun continuationOpaqueCharLabelScalar(value: Long): Long = value

    fun kotlin_continuation_computed_char_cases_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleComputedCharSubject(continuationCharRangeSelector(n), 1, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationComputedCharSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleComputedCharLabel(
            continuationCharRangeSelector(n), '\uffff', 'd', 1, 17L, 21L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationComputedCharLabelScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueCharLabel(
            continuationCharRangeSelector(n), 'a', 23L, 29L, { reads += 1L; 1 },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueCharLabelScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationComputedBooleanSubjectScalar(value: Long): Long = value
    private fun continuationComputedBooleanLabelScalar(value: Long): Long = value
    private fun continuationOpaqueBooleanLabelScalar(value: Long): Long = value

    fun kotlin_continuation_computed_boolean_cases_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleComputedBooleanSubject(n % 2L == 0L, n % 3L == 0L, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationComputedBooleanSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleComputedBooleanLabel(n % 2L == 0L, n % 3L == 0L, n >= 3L, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationComputedBooleanLabelScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueBooleanLabel(n % 2L == 0L, 23L, 29L, { reads += 1L; n % 3L == 0L }) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueBooleanLabelScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationDirectTypeGuardScalar(value: Long): Long = value
    private fun continuationReifiedTypeGuardScalar(value: Long): Long = value
    private fun continuationOpaqueTypeGuardScalar(value: Long): Long = value

    private fun continuationTypeGuardPayload(n: Long): Any? = when (n) {
        0L, 6L -> "text"
        1L -> 42L
        2L -> listOf("text")
        3L -> null
        4L -> true
        else -> mapOf("text" to 1L)
    }

    fun kotlin_continuation_subjectless_type_guard_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleDirectTypeGuard(continuationTypeGuardPayload(n), 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationDirectTypeGuardScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleReifiedTypeGuard<List<Long>?>(
            continuationTypeGuardPayload(n), n != 3L, n != 4L, 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationReifiedTypeGuardScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueTypeGuard(n != 6L, 23L, 29L, { reads += 1L; continuationTypeGuardPayload(n % 2L) }) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueTypeGuardScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationStarSubjectScalar(value: Long): Long = value
    private fun continuationStarGuardScalar(value: Long): Long = value
    private fun continuationOpaqueStarGuardScalar(value: Long): Long = value

    fun kotlin_continuation_star_type_locals(n: Long): Long {
        val payload: Any? = when (n) {
            0L -> listOf("entry")
            1L -> mapOf("key" to 7L)
            2L -> null
            3L -> "plain"
            4L -> 8L
            else -> listOf(5L)
        }
        var count = n
        var calls = 0L
        val first = continuationModuleStarSubject(payload, n != 2L, 11L, 13L) { count ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; count },
                continuationStarSubjectScalar(count + calls + delta),
            ).sum()
        }
        val second = continuationModuleStarGuard(payload, n != 5L, 17L, 19L) { count ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; count },
                continuationStarGuardScalar(count + calls + delta),
            ).sum()
        }
        var reads = 0L
        val third = continuationModuleOpaqueStarGuard(n != 5L, 23L, 29L, { reads += 1L; payload }) { count ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueStarGuardScalar(count + calls + delta),
            ).sum()
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationBooleanAndXorScalar(value: Long): Long = value
    private fun continuationBooleanOrAndScalar(value: Long): Long = value
    private fun continuationOpaqueBooleanOpsScalar(value: Long): Long = value

    fun kotlin_continuation_eager_boolean_guard_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleBooleanAndXor(n % 2L == 0L, n % 3L == 0L, n >= 4L, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationBooleanAndXorScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleBooleanOrAnd(n % 2L == 0L, n % 3L == 0L, n >= 5L, 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationBooleanOrAndScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueBooleanOps(
            n % 2L == 0L, 23L, 29L, { reads = reads * 10L + 1L; n % 3L == 0L }, { reads = reads * 10L + 2L; n >= 4L },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueBooleanOpsScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationCharIntervalScalar(value: Long): Long = value
    private fun continuationWrappedCharRelationScalar(value: Long): Long = value
    private fun continuationOpaqueCharRelationScalar(value: Long): Long = value

    fun kotlin_continuation_char_relation_guard_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleCharInterval(continuationCharRangeSelector(n), 'a', 'e', 1, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationCharIntervalScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleWrappedCharRelation(
            continuationCharRangeSelector(n), '\uffff', 'c', 1, 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationWrappedCharRelationScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueCharRelation(
            n != 6L, 'c', 23L, 29L, { reads += 1L; continuationCharRangeSelector(n) },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueCharRelationScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationCharConversionRangeScalar(value: Long): Long = value
    private fun continuationCharCodeGuardScalar(value: Long): Long = value
    private fun continuationOpaqueCharCodeGuardScalar(value: Long): Long = value

    fun kotlin_continuation_char_conversion_locals(n: Long): Long {
        var count = n
        var calls = 0L
        val first = continuationModuleCharConversionRange(continuationCharRangeSelector(n), '\uffff', 'd'.code, 1, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationCharConversionRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleCharCodeGuard(
            continuationCharRangeSelector(n), 'b'.code, 'β'.code, 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationCharCodeGuardScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueCharCodeGuard(
            n != 6L, 'b'.code, 23L, 29L, { reads += 1L; continuationCharRangeSelector(n) },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueCharCodeGuardScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationFloatGuardScalar(value: Long): Long = value
    private fun continuationDoubleGuardScalar(value: Long): Long = value
    private fun continuationOpaqueFloatGuardScalar(value: Long): Long = value

    fun kotlin_continuation_floating_guard_locals(n: Long): Long {
        val value = when (n) {
            0L -> Double.NEGATIVE_INFINITY
            1L -> -1.0
            2L -> -0.0
            3L -> 0.0
            4L -> 1.0
            5L -> Double.POSITIVE_INFINITY
            else -> Double.NaN
        }
        var count = n
        var calls = 0L
        val first = continuationModuleFloatGuard(value.toFloat(), -1.0f, 1.0f, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationFloatGuardScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleDoubleGuard(
            value, 0.0, 1.0, 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationDoubleGuardScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueFloatGuard(
            n != 6L, 0.0f, 23L, 29L, { reads += 1L; value.toFloat() },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueFloatGuardScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationFloatSubjectScalar(value: Long): Long = value
    private fun continuationDoubleSubjectScalar(value: Long): Long = value
    private fun continuationOpaqueDoubleLabelScalar(value: Long): Long = value

    fun kotlin_continuation_floating_subject_locals(n: Long): Long {
        val value = when (n) {
            0L -> Double.NEGATIVE_INFINITY
            1L -> -1.0
            2L -> -0.0
            3L -> 0.0
            4L -> 1.0
            5L -> Double.POSITIVE_INFINITY
            else -> Double.NaN
        }
        var count = n
        var calls = 0L
        val first = continuationModuleFloatSubject(
            value.toFloat(), 0.0f, 1.0f, Float.NaN, 11L, 15L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationFloatSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleDoubleSubject(
            value, 0.0, Double.POSITIVE_INFINITY, Double.NaN, 17L, 21L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationDoubleSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueDoubleLabel(
            value, 0.0, 23L, 29L, { reads += 1L; Double.POSITIVE_INFINITY },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueDoubleLabelScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationFloatArithmeticScalar(value: Long): Long = value
    private fun continuationDoubleArithmeticScalar(value: Long): Long = value
    private fun continuationOpaqueDoubleArithmeticScalar(value: Long): Long = value

    fun kotlin_continuation_floating_arithmetic_locals(n: Long): Long {
        val value = when (n) {
            0L -> Double.NEGATIVE_INFINITY
            1L -> -1.0
            2L -> -0.0
            3L -> 0.0
            4L -> 1.0
            5L -> Double.POSITIVE_INFINITY
            else -> Double.NaN
        }
        var count = n
        var calls = 0L
        val first = continuationModuleFloatArithmetic(
            value.toFloat(), 1.0f, -2.0f, if (n % 2L == 0L) 0.0f else -0.0f, 11L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationFloatArithmeticScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleDoubleArithmetic(
            value, 1.0, if (n == 4L) 0.0 else 2.0, 1.0, 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationDoubleArithmeticScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueDoubleArithmetic(
            n != 6L, 0.0, 2.0, 23L, 29L, { reads += 1L; value },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueDoubleArithmeticScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationNarrowFloatingSubjectScalar(value: Long): Long = value
    private fun continuationMixedFloatingGuardScalar(value: Long): Long = value
    private fun continuationOpaqueFloatingConversionScalar(value: Long): Long = value

    fun kotlin_continuation_floating_conversion_locals(n: Long): Long {
        val value = when (n) {
            0L -> Double.NEGATIVE_INFINITY
            1L -> -1.0
            2L -> -0.0
            3L -> 0.0
            4L -> 1.00000002
            5L -> Double.POSITIVE_INFINITY
            else -> Double.NaN
        }
        var count = n
        var calls = 0L
        val first = continuationModuleNarrowFloatingSubject(
            value, 0.0f, 1.0f, 11L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationNarrowFloatingSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleMixedFloatingGuard(
            value, -1.0f, 1.0f, 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationMixedFloatingGuardScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueFloatingConversion(
            n != 6L, 0.0f, 23L, 29L, { reads += 1L; value },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueFloatingConversionScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationFloatingIntSubjectScalar(value: Long): Long = value
    private fun continuationFloatingLongSubjectScalar(value: Long): Long = value
    private fun continuationOpaqueFloatingIntScalar(value: Long): Long = value

    fun kotlin_continuation_floating_integer_locals(n: Long): Long {
        val value = when (n) {
            0L -> Double.NEGATIVE_INFINITY
            1L -> -2147483649.0
            2L -> -1.75
            3L -> 0.0
            4L -> 1.75
            5L -> Double.POSITIVE_INFINITY
            else -> Double.NaN
        }
        var count = n
        var calls = 0L
        val first = continuationModuleFloatingIntSubject(
            value, Double.NEGATIVE_INFINITY, Double.POSITIVE_INFINITY, 11L, 15L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationFloatingIntSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleFloatingLongSubject(
            value, Float.NEGATIVE_INFINITY, Float.POSITIVE_INFINITY, 17L, 21L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationFloatingLongSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueFloatingInt(
            n != 6L, 23L, 29L, { reads += 1L; value },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueFloatingIntScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationIntegerFloatSubjectScalar(value: Long): Long = value
    private fun continuationIntegerDoubleGuardScalar(value: Long): Long = value
    private fun continuationOpaqueIntegerFloatScalar(value: Long): Long = value

    fun kotlin_continuation_integer_floating_locals(n: Long): Long {
        val value = when (n) {
            0L -> Long.MIN_VALUE
            1L -> -9007199254740993L
            2L -> -1L
            3L -> 0L
            4L -> 1L
            5L -> 9007199254740993L
            else -> Long.MAX_VALUE
        }
        val small = when (n) {
            0L -> Int.MIN_VALUE
            1L -> -16777217
            2L -> -1
            3L -> 0
            4L -> 1
            5L -> 16777217
            else -> Int.MAX_VALUE
        }
        var count = n
        var calls = 0L
        val first = continuationModuleIntegerFloatSubject(
            small, -16777216L, 16777216L, 11L, 15L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntegerFloatSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleIntegerDoubleGuard(
            value, 9007199254740992.0, -1, 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationIntegerDoubleGuardScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueIntegerFloat(
            n != 6L, 23L, 29L, { reads += 1L; value },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueIntegerFloatScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationNarrowIntSubjectScalar(value: Long): Long = value
    private fun continuationNarrowLongSubjectScalar(value: Long): Long = value
    private fun continuationOpaqueNarrowIntegerScalar(value: Long): Long = value

    fun kotlin_continuation_narrow_integer_locals(n: Long): Long {
        val value = when (n) {
            0L -> Long.MIN_VALUE
            1L -> -32769L
            2L -> -32768L
            3L -> 32767L
            4L -> 32768L
            5L -> 65535L
            else -> Long.MAX_VALUE
        }
        val small = when (n) {
            0L -> Int.MIN_VALUE
            1L -> -129
            2L -> -128
            3L -> 127
            4L -> 128
            5L -> 65535
            else -> Int.MAX_VALUE
        }
        var count = n
        var calls = 0L
        val first = continuationModuleNarrowIntSubject(
            small, -128L, 127L, 11L, 15L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationNarrowIntSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleNarrowLongSubject(
            value, -1, 0, 17L, 21L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationNarrowLongSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueNarrowInteger(
            n != 6L, 23L, 29L, { reads += 1L; value },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueNarrowIntegerScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationSmallFloatSubjectScalar(value: Long): Long = value
    private fun continuationSmallDoubleGuardScalar(value: Long): Long = value
    private fun continuationOpaqueSmallFloatScalar(value: Long): Long = value

    fun kotlin_continuation_small_floating_locals(n: Long): Long {
        val value = when (n) {
            0L -> Long.MIN_VALUE
            1L -> -32769L
            2L -> -32768L
            3L -> 32767L
            4L -> 32768L
            5L -> 65535L
            else -> Long.MAX_VALUE
        }
        val small = when (n) {
            0L -> Int.MIN_VALUE
            1L -> -129
            2L -> -128
            3L -> 127
            4L -> 128
            5L -> 65535
            else -> Int.MAX_VALUE
        }
        var count = n
        var calls = 0L
        val first = continuationModuleSmallFloatSubject(
            value, -1, 0, 11L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationSmallFloatSubjectScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleSmallDoubleGuard(
            small, -128L, 0L, 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationSmallDoubleGuardScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueSmallFloat(
            n != 6L, 23L, 29L, { reads += 1L; value },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueSmallFloatScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + calls + reads + count
    }

    private fun continuationMaskedIntDivisionScalar(value: Long): Long = value
    private fun continuationMaskedLongRemainderScalar(value: Long): Long = value
    private fun continuationOpaqueMaskedDivisorScalar(value: Long): Long = value
    private fun continuationUnprovenMaskedDivisorScalar(value: Long): Long = value

    fun kotlin_continuation_masked_divisor_locals(n: Long): Long {
        val bits = when (n) {
            0L -> -1
            1L -> 0
            2L -> 2
            3L -> 3
            4L -> -2
            5L -> -3
            else -> 5
        }
        val value = n * 11L + 1L
        var count = n
        var calls = 0L
        val first = continuationModuleMaskedIntDivision(
            if (n <= 1L) Int.MIN_VALUE else n.toInt() * 9, bits, Int.MIN_VALUE, 11L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationMaskedIntDivisionScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleMaskedLongRemainder(
            value, bits, bits.toLong() + 2L, 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationMaskedLongRemainderScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueMaskedDivisor(
            n != 6L, value, 23L, 29L, { reads += 1L; bits },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueMaskedDivisorScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val fourth = continuationModuleUnprovenMaskedDivisor(
            n != 1L, value, bits, 31L, 37L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationUnprovenMaskedDivisorScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + fourth + calls + reads + count
    }

    private fun continuationGuardedIntDivisionScalar(value: Long): Long = value
    private fun continuationGuardedLongRemainderScalar(value: Long): Long = value
    private fun continuationOpaqueGuardedDivisorScalar(value: Long): Long = value
    private fun continuationUnprovenGuardedDivisorScalar(value: Long): Long = value

    fun kotlin_continuation_guarded_divisor_locals(n: Long): Long {
        val bits = when (n) { 0L -> -1; 1L -> 0; 2L -> 2; 3L -> -2; else -> 3 }
        val value = n * 4L + 17L
        var count = n
        var calls = 0L
        val first = continuationModuleGuardedIntDivision(
            if (n == 0L) Int.MIN_VALUE else 24, bits, Int.MIN_VALUE, 11L, 13L,
        ) { count ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; count },
                continuationGuardedIntDivisionScalar(count + calls + delta),
            ).sum()
        }
        val second = continuationModuleGuardedLongRemainder(
            value, bits.toLong(), Int.MIN_VALUE.toLong(), 17L, 19L,
        ) { count ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; count },
                continuationGuardedLongRemainderScalar(count + calls + delta),
            ).sum()
        }
        var reads = 0L
        val third = continuationModuleOpaqueGuardedDivisor(
            n != 4L, value, bits, 23L, 29L, { reads += 1L; 3 },
        ) { count ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueGuardedDivisorScalar(count + calls + delta),
            ).sum()
        }
        val fourth = continuationModuleUnprovenGuardedDivisor(
            n != 1L, value, bits, 31L, 37L,
        ) { count ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; count },
                continuationUnprovenGuardedDivisorScalar(count + calls + delta),
            ).sum()
        }
        return first + second + third + fourth + calls + reads + count
    }

    private fun continuationCompoundIntDivisionScalar(value: Long): Long = value
    private fun continuationCompoundLongRemainderScalar(value: Long): Long = value
    private fun continuationOpaqueCompoundDivisorScalar(value: Long): Long = value
    private fun continuationUnprovenCompoundDivisorScalar(value: Long): Long = value

    fun kotlin_continuation_compound_divisor_locals(n: Long): Long {
        val bits = when (n) { 0L -> -1; 1L -> 0; 2L -> 2; 3L -> -2; 4L -> 3; else -> Int.MIN_VALUE }
        val reserve = when (n) { 0L -> 2; 1L -> 1; 2L -> 0; 3L -> 5; 4L -> -1; else -> 7 }
        val value = n * 2L + 25L
        val enabled = n != 4L
        var count = n
        var calls = 0L
        val first = continuationModuleCompoundIntDivision(enabled, value.toInt(), bits, 11L, 13L) { count ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; count },
                continuationCompoundIntDivisionScalar(count + calls + delta),
            ).sum()
        }
        val second = continuationModuleCompoundLongRemainder(value, bits, reserve, 17L, 19L) { count ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; count },
                continuationCompoundLongRemainderScalar(count + calls + delta),
            ).sum()
        }
        var reads = 0L
        val third = continuationModuleOpaqueCompoundDivisor(enabled, value, bits, 23L, 29L, { reads += 1L; n != 2L }) { count ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueCompoundDivisorScalar(count + calls + delta),
            ).sum()
        }
        val fourth = continuationModuleUnprovenCompoundDivisor(n != 1L, enabled, value, bits, 31L, 37L) { count ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; count },
                continuationUnprovenCompoundDivisorScalar(count + calls + delta),
            ).sum()
        }
        return first + second + third + fourth + calls + reads + count
    }

    private fun continuationShiftIntDivisionScalar(value: Long): Long = value
    private fun continuationShiftLongRemainderScalar(value: Long): Long = value
    private fun continuationOpaqueShiftDivisorScalar(value: Long): Long = value
    private fun continuationUnprovenShiftDivisorScalar(value: Long): Long = value

    fun kotlin_continuation_shift_divisor_locals(n: Long): Long {
        val bits = when (n) {
            0L -> Int.MIN_VALUE
            1L -> -1
            2L -> 0
            3L -> 1
            4L -> 2
            5L -> Int.MAX_VALUE
            else -> -2
        }
        val value = n * 11L + 1L
        var count = n
        var calls = 0L
        val first = continuationModuleShiftIntDivision(
            Int.MIN_VALUE, bits, Int.MIN_VALUE, 11L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationShiftIntDivisionScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleShiftLongRemainder(
            value, bits, bits.toLong(), 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationShiftLongRemainderScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueShiftDivisor(
            n != 6L, value, 23L, 29L, { reads += 1L; bits },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueShiftDivisorScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val fourth = continuationModuleUnprovenShiftDivisor(
            n != 1L, value, bits, 31L, 37L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationUnprovenShiftDivisorScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + fourth + calls + reads + count
    }

    private fun continuationAndIntDivisionScalar(value: Long): Long = value
    private fun continuationAndLongRemainderScalar(value: Long): Long = value
    private fun continuationOpaqueAndDivisorScalar(value: Long): Long = value
    private fun continuationUnprovenAndDivisorScalar(value: Long): Long = value

    fun kotlin_continuation_and_divisor_locals(n: Long): Long {
        val bits = when (n) {
            0L -> Int.MIN_VALUE
            1L -> -1
            2L -> 0
            3L -> 1
            4L -> 2
            5L -> Int.MAX_VALUE
            else -> -2
        }
        val value = n * 11L + 1L
        var count = n
        var calls = 0L
        val first = continuationModuleAndIntDivision(
            Int.MIN_VALUE, bits, Int.MIN_VALUE, 11L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationAndIntDivisionScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleAndLongRemainder(
            value, bits, bits.toLong(), 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationAndLongRemainderScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueAndDivisor(
            n != 6L, value, 23L, 29L, { reads += 1L; bits },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueAndDivisorScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val fourth = continuationModuleUnprovenAndDivisor(
            n != 1L && n != 5L, value, bits, 31L, 37L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationUnprovenAndDivisorScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + fourth + calls + reads + count
    }

    private fun continuationConditionalIntRangeScalar(value: Long): Long = value
    private fun continuationConditionalCharCaseScalar(value: Long): Long = value
    private fun continuationOpaqueConditionalSelectorScalar(value: Long): Long = value
    private fun continuationOpaqueConditionalArmScalar(value: Long): Long = value

    fun kotlin_continuation_conditional_value_locals(n: Long): Long {
        val value = n.toInt()
        var count = n
        var calls = 0L
        val first = continuationModuleConditionalIntRange(
            value, n % 2L == 0L, 2, 4, 1, 11L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationConditionalIntRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleConditionalCharCase(
            'a' + value, n % 2L == 0L, 'c', n < 4L, 1, 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationConditionalCharCaseScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueConditionalSelector(
            n != 6L, value, 23L, 29L, { reads += 1L; n % 2L == 0L },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueConditionalSelectorScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var armReads = 0L
        val fourth = continuationModuleOpaqueConditionalArm(
            n % 2L == 0L, value, 31L, 37L, { armReads += 1L; value + 1 },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueConditionalArmScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + fourth + calls + reads + armReads + count
    }

    private fun continuationShortCircuitIntRangeScalar(value: Long): Long = value
    private fun continuationShortCircuitCharCaseScalar(value: Long): Long = value
    private fun continuationOpaqueShortCircuitSelectorScalar(value: Long): Long = value
    private fun continuationOpaqueShortCircuitArmScalar(value: Long): Long = value

    fun kotlin_continuation_short_circuit_value_locals(n: Long): Long {
        val value = n.toInt()
        var count = n
        var calls = 0L
        val first = continuationModuleShortCircuitIntRange(
            value, n % 2L == 0L, n < 3L, n == 4L, 2, 6, 1, 11L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationShortCircuitIntRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleShortCircuitCharCase(
            'a' + value, n % 2L == 0L, n >= 3L, n == 5L, 'c', n < 4L, n != 3L, 1, 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationShortCircuitCharCaseScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueShortCircuitSelector(
            n % 2L == 0L, value, 23L, 29L, { reads += 1L; n < 5L },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueShortCircuitSelectorScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var armReads = 0L
        val fourth = continuationModuleOpaqueShortCircuitArm(
            n % 2L == 0L, n == 3L, value, 31L, 37L, { armReads += 1L; value + 1 },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueShortCircuitArmScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + fourth + calls + reads + armReads + count
    }

    private fun continuationSubjectlessIntRangeScalar(value: Long): Long = value
    private fun continuationSubjectlessCharCaseScalar(value: Long): Long = value
    private fun continuationOpaqueSubjectlessSelectorScalar(value: Long): Long = value
    private fun continuationOpaqueSubjectlessArmScalar(value: Long): Long = value

    fun kotlin_continuation_subjectless_value_locals(n: Long): Long {
        val value = n.toInt()
        var count = n
        var calls = 0L
        val first = continuationModuleSubjectlessIntRange(
            value, n % 2L == 0L, n in 3L..4L, n == 1L, 2, 4, 1, 11L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationSubjectlessIntRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleSubjectlessCharCase(
            'a' + value, n % 2L == 0L, n >= 3L, 'c', n < 4L, n != 1L, 1, 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationSubjectlessCharCaseScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueSubjectlessSelector(
            n % 2L == 0L, value, 23L, 29L, { reads += 1L; n < 5L },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueSubjectlessSelectorScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var armReads = 0L
        val fourth = continuationModuleOpaqueSubjectlessArm(
            n % 2L == 0L, n >= 3L, value, 31L, 37L, { armReads += 1L; value - 2 },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueSubjectlessArmScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + fourth + calls + reads + armReads + count
    }

    private fun continuationComparisonIntRangeScalar(value: Long): Long = value
    private fun continuationComparisonCharCaseScalar(value: Long): Long = value
    private fun continuationOpaqueComparisonSelectorScalar(value: Long): Long = value
    private fun continuationOpaqueComparisonArmScalar(value: Long): Long = value

    fun kotlin_continuation_comparison_value_locals(n: Long): Long {
        val value = n.toInt()
        var count = n
        var calls = 0L
        val first = continuationModuleComparisonIntRange(
            value, 4L, 2, 6, 1, 11L, 13L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationComparisonIntRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleComparisonCharCase(
            'a' + value, 'c', n.toDouble(), 4.0, 'c', value, 4, 1, 17L, 19L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationComparisonCharCaseScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var reads = 0L
        val third = continuationModuleOpaqueComparisonSelector(
            n != 6L, value, ContinuationEqualitySubject(value) { reads += 1L },
            ContinuationEqualitySubject(2) {}, 23L, 29L,
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueComparisonSelectorScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var armReads = 0L
        val fourth = continuationModuleOpaqueComparisonArm(
            3, value, 31L, 37L, { armReads += 1L; value - 2 },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueComparisonArmScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return first + second + third + fourth + calls + reads + armReads + count
    }

    private fun continuationBooleanValueRangeScalar(value: Long): Long = value
    private fun continuationBooleanValueCaseScalar(value: Long): Long = value
    private fun continuationOpaqueBooleanValueScalar(value: Long): Long = value

    fun kotlin_continuation_boolean_value_locals(n: Long): String {
        val value = n.toInt()
        var calls = 0L
        val first = continuationModuleBooleanValueRange(value, 3, n % 2L == 1L, 2, 4, 1, 11L, 13L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationBooleanValueRangeScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        val second = continuationModuleBooleanValueCase('a' + value, 'b', n % 2L == 0L, n < 3L, 'c', 17L, 19L) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationBooleanValueCaseScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        var trace = ""
        val third = continuationModuleOpaqueBooleanValue(
            value, n % 2L == 0L, 23L, 29L,
            { trace += "L"; n < 3L }, { trace += "R"; n != 0L },
        ) { count ->
            var delta = 2L
            val subtotal = listOf(
                run { calls += 1L; delta += 5L; count },
                continuationOpaqueBooleanValueScalar(count + calls + delta),
            ).sum()
            subtotal
        }
        return "${first + second + third}:$trace"
    }

    fun kotlin_grouped_boolean_continuations(first: Boolean, second: Boolean, third: Boolean, fourth: Boolean): String {
        continuationTrace = ""
        val result = continuationBoolean("a", first) &&
            /* Only evaluated after a successful first condition. */ continuationBoolean("b", second) ||
            /* Enter this group only when the left conjunction is false. */ (
                continuationBoolean("c", third) &&
                    /* Even inside a group, && skips this argument when c is false. */ continuationBoolean("d", fourth)
            )
        return "$result:$continuationTrace"
    }

    fun kotlin_explicit_boolean_call(): String {
        continuationTrace = ""
        val result = continuationBoolean("x", false).and(
            /* A call argument is not a source short-circuit token. */ continuationBoolean("y", true)
        )
        return "$result:$continuationTrace"
    }

    private fun continuationAssignmentRhs(tag: String, value: Long): Long {
        continuationTrace += tag
        return value
    }

    fun kotlin_authored_local_updates(): String {
        continuationTrace = ""
        var n = 10L
        n +=
            /* Read the previous value before evaluating this operand. */ continuationAssignmentRhs("a", 2L)
        n =
            /* Apply the plain assignment only after evaluating its RHS. */ continuationAssignmentRhs("b", n * 2L)
        val sum = continuationAssignmentRhs("l", n) +
            /* The left callback has already run. */ continuationAssignmentRhs("r", 5L)
        var replacement = ContinuationAssignmentBox(3L) { continuationTrace += it }
        replacement -=
            /* A replacement-producing operator. */ continuationAssignmentRhs("m", 2L)
        val mutable = ContinuationAssignmentBox(4L) { continuationTrace += it }
        mutable +=
            /* An in-place operator on a stable local. */ continuationAssignmentRhs("u", 1L)
        val scaled = ContinuationAssignmentBox(continuationAssignmentRhs("s", 2L)) { continuationTrace += it } *
            /* A custom binary operator after both operand effects. */ continuationAssignmentRhs("t", 3L)
        val explicit = n.plus(
            /* An explicit call is not an authored binary operator. */ continuationAssignmentRhs("e", 7L)
        )
        return "$n:$sum:${replacement.value}:${mutable.value}:${scaled.value}:$explicit:$continuationTrace"
    }

    private fun continuationOddIntDivisionScalar(value: Long): Long = value
    private fun continuationOddLongRemainderScalar(value: Long): Long = value
    private fun continuationOpaqueOddDivisorScalar(value: Long): Long = value
    private fun continuationUnprovenOddDivisorScalar(value: Long): Long = value

    fun kotlin_odd_divisor_continuations(input: String): String {
        val n = input.toLong()
        val bits = when (n) {
            0L -> Int.MIN_VALUE
            1L -> -1
            2L -> 0
            3L -> 1
            else -> Int.MAX_VALUE
        }
        val wideBits = if (n == 0L) Long.MIN_VALUE else bits.toLong()
        val value = n * 11L + 1L
        var calls = 0L
        var reads = 0L
        val first = continuationModuleOddIntDivision(
            Int.MIN_VALUE, bits, Int.MIN_VALUE, 11L, 13L,
        ) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; selected },
                continuationOddIntDivisionScalar(selected + calls + delta),
            ).sum()
        }
        val second = continuationModuleOddLongRemainder(value, wideBits, 17L, 19L) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; selected },
                continuationOddLongRemainderScalar(selected + calls + delta),
            ).sum()
        }
        val third = continuationModuleOpaqueOddDivisor(n != 4L, value, 23L, 29L, { reads += 1L; bits }) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; selected },
                continuationOpaqueOddDivisorScalar(selected + calls + delta),
            ).sum()
        }
        val fourth = continuationModuleUnprovenOddDivisor(n != 3L, value, bits, 32, 31L, 37L) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; selected },
                continuationUnprovenOddDivisorScalar(selected + calls + delta),
            ).sum()
        }
        return "$first:$second:$third:$fourth:$calls:$reads"
    }

    private fun continuationEarlierDirectScalar(value: Long): Long = value
    private fun continuationEarlierDefaultScalar(value: Long): Long = value
    private fun continuationEarlierReceiverScalar(value: Long): Long = value
    private fun continuationEarlierBridgeScalar(value: Long): Long = value
    private fun continuationEarlierRepeatedScalar(value: Long): Long = value
    private fun continuationEarlierDuplicateScalar(value: Long): Long = value

    private fun continuationParityQuotientScalar(value: Long): Long = value
    private fun continuationParityRemainderScalar(value: Long): Long = value
    private fun continuationParityProductScalar(value: Long): Long = value
    private fun continuationParityOpaqueScalar(value: Long): Long = value

    fun kotlin_parity_divisor_continuations(mode: String): String {
        continuationTrace = ""
        val bits = when (mode) {
            "1" -> 4L
            "2" -> -4L
            "3" -> Long.MAX_VALUE
            else -> 0L
        }
        val value = if (mode == "3") Long.MIN_VALUE else 11L
        var calls = 0L
        var reads = 0L
        val quotient = continuationModuleParityQuotient(value, bits, 3L, 5L) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; continuationTrace += "q"; selected },
                continuationParityQuotientScalar(selected + calls + delta),
            ).sum()
        }
        val remainder = continuationModuleParityNarrowRemainder(value, bits, 7L, 11L) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; continuationTrace += "r"; selected },
                continuationParityRemainderScalar(selected + calls + delta),
            ).sum()
        }
        val product = continuationModuleParityProduct(value, bits, 13L, 17L) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; continuationTrace += "p"; selected },
                continuationParityProductScalar(selected + calls + delta),
            ).sum()
        }
        val opaque = continuationModuleParityOpaque(mode != "3", value, 19L, 23L, { reads += 1L; bits }) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; continuationTrace += "o"; selected },
                continuationParityOpaqueScalar(selected + calls + delta),
            ).sum()
        }
        return "$quotient:$remainder:$product:$opaque:$calls:$reads:$continuationTrace"
    }

    fun kotlin_earlier_inline_callbacks(): String {
        continuationTrace = ""
        var calls = 0L
        val direct = continuationModuleEarlierBlock(
            { selected ->
                var delta = 2L
                listOf(
                    run { continuationTrace += "a"; calls += 1L; delta += 5L; selected },
                    continuationEarlierDirectScalar(selected + calls + delta),
                ).sum()
            },
            continuationRangeEnd("v", 11L),
        )
        val defaulted = continuationModuleEarlierDefault(block = { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "d"; calls += 1L; delta += 5L; selected },
                continuationEarlierDefaultScalar(selected + calls + delta),
            ).sum()
        })
        val receiver = continuationRangeEnd("r", 7L).continuationModuleEarlierReceiver(
            { selected ->
                var delta = 2L
                listOf(
                    run { continuationTrace += "e"; calls += 1L; delta += 5L; this + selected },
                    continuationEarlierReceiverScalar(this + selected + calls + delta),
                ).sum()
            },
            continuationRangeEnd("w", 17L),
        )
        val bridge = continuationModuleEarlierBridge(19L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "b"; calls += 1L; delta += 5L; selected },
                continuationEarlierBridgeScalar(selected + calls + delta),
            ).sum()
        }
        val repeated = continuationModuleEarlierRepeated(
            { selected ->
                var delta = 2L
                listOf(
                    run { continuationTrace += "t"; calls += 1L; delta += 5L; selected },
                    continuationEarlierRepeatedScalar(selected + calls + delta),
                ).sum()
            },
            23L,
        )
        val duplicate = continuationModuleEarlierDuplicate(29L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "u"; calls += 1L; delta += 5L; selected },
                continuationEarlierDuplicateScalar(selected + calls + delta),
            ).sum()
        }
        return "$direct:$defaulted:$receiver:$bridge:$repeated:$duplicate:$calls:$continuationTrace"
    }

    private fun continuationStandardTakeIfScalar(value: Long): Long = value
    private fun continuationStandardTakeUnlessScalar(value: Long): Long = value
    private fun continuationStandardCatchingScalar(value: Long): Long = value
    private fun continuationStandardReceiverCatchingScalar(value: Long): Long = value
    private fun continuationStandardRepeatScalar(value: Long): Long = value

    fun kotlin_standard_inline_callbacks(): String {
        continuationTrace = ""
        var calls = 0L
        val admitted = continuationRangeEnd("r", 11L).takeIf { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "a"; calls += 1L; delta += 5L; selected },
                continuationStandardTakeIfScalar(selected + calls + delta),
            ).sum() > 20L
        }
        val rejected = continuationRangeEnd("s", 13L).takeUnless { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "b"; calls += 1L; delta += 5L; selected },
                continuationStandardTakeUnlessScalar(selected + calls + delta),
            ).sum() > 20L
        }
        val success = runCatching {
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; 19L },
                continuationStandardCatchingScalar(19L + calls + delta),
            ).sum()
        }.getOrDefault(-1L)
        val caught = continuationRangeEnd("x", 17L).runCatching {
            var delta = 2L
            val total = listOf(
                run { continuationTrace += "d"; calls += 1L; delta += 5L; this },
                continuationStandardReceiverCatchingScalar(this + calls + delta),
            ).sum()
            throw IllegalStateException("failure-$total")
        }.exceptionOrNull()?.message
        var repeated = 0L
        repeat(2) { index ->
            var delta = 2L
            repeated += listOf(
                run { continuationTrace += "t"; calls += 1L; delta += 5L; index.toLong() },
                continuationStandardRepeatScalar(index.toLong() + calls + delta),
            ).sum()
        }
        return "$admitted:$rejected:$success:$caught:$repeated:$calls:$continuationTrace"
    }

    private fun continuationInfixValue(tag: String, value: Long): ContinuationInfixValue {
        continuationTrace += tag
        return ContinuationInfixValue(value) { continuationTrace += it }
    }

    fun kotlin_custom_infix_continuations(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var observed = 7L
        observed = continuationInfixValue("l", 10L) combine
            /* The infix receiver has already evaluated. */ continuationRangeEnd("r", 3L)
        val second = continuationInfixValue("L", 4L) `with offset`
            /* The backticked name is source syntax, not a dot selector. */ continuationRangeEnd("R", 5L)
        return "$observed:$second:$continuationTrace"
    }

    fun kotlin_grouped_infix_continuations(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var observed = 7L
        val first = continuationInfixValue("s", 10L) /* receiver trivia */ combine
            /* member right */ (run { observed += 2L; continuationRangeEnd("r", observed) })
        val second = continuationInfixValue("S", 30L) `with offset`
            /* extension opener */ (
                run { observed += 4L; continuationRangeEnd("R", observed) }
            )
        val explicit = continuationInfixValue("x", 2L).combine(
            /* explicit grouped argument */ (continuationRangeEnd("y", observed))
        )
        return "$first:$second:$explicit:$observed:$continuationTrace"
    }

    fun kotlin_explicit_infix_calls(): String {
        continuationTrace = ""
        val first = continuationInfixValue("x", 2L).combine(
            /* An explicit call of the same declaration is outside this proof. */ continuationRangeEnd("y", 9L)
        )
        val second = continuationInfixValue("X", 8L).`with offset`(
            /* An explicit call of the same extension is also distinct. */ continuationRangeEnd("Y", 9L)
        )
        return "$first:$second:$continuationTrace"
    }

    private fun continuationAssignmentTarget(tag: String, target: ContinuationAssignmentTarget?): ContinuationAssignmentTarget? {
        continuationTrace += tag
        return target
    }

    fun kotlin_setter_continuations(withOptional: Boolean): String {
        continuationTrace = ""
        val target = ContinuationAssignmentTarget { continuationTrace += it }
        var observed = 7L
        continuationAssignmentTarget("r", target)!!.value =
            /* Evaluate the property receiver before this RHS. */ continuationRangeEnd("v", 11L)
        observed = target.value
        continuationAssignmentTarget("R", target)!![continuationRangeEnd("x", 2L), continuationRangeEnd("y", 3L)] =
            /* Evaluate the receiver and both indices before the value. */ continuationRangeEnd("V", 4L)
        continuationAssignmentTarget("n", if (withOptional) target else null)?.value =
            /* The absent receiver skips this entire assignment. */ continuationRangeEnd("q", 17L)
        return "${target.value}:${target.indexed}:$observed:$continuationTrace"
    }

    fun kotlin_explicit_indexed_set_call(): String {
        continuationTrace = ""
        val target = ContinuationAssignmentTarget { continuationTrace += it }
        continuationAssignmentTarget("X", target)!!.set(
            7L, 8L,
            /* Explicit method syntax is separate from bracket assignment. */ continuationRangeEnd("Y", 9L)
        )
        return "${target.indexed}:$continuationTrace"
    }

    private fun continuationDestructuredSource(tag: String): ContinuationDestructuredSource {
        continuationTrace += tag
        return ContinuationDestructuredSource { continuationTrace += it }
    }

    fun kotlin_commented_destructuring(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var observed = 41L
        val /* Recognize the declaration despite trivia before its list. */ (
            /* First named component. */ first,
            _, // The second component is intentionally unused.
            /* Only component3 runs after component1. */ third,
        ) =
            /* The source expression runs before any component. */ continuationDestructuredSource("s")
        observed += first
        return "$first:$third:$observed:$continuationTrace"
    }

    fun kotlin_explicit_destructuring_component(): String {
        continuationTrace = ""
        val source = continuationDestructuredSource("t")
        val selected =
            /* An explicit method call has no destructuring temporary. */ source.component2()
        return "$selected:$continuationTrace"
    }

    fun kotlin_composite_control_conditions(enabled: Boolean, passGate: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var count = 0L
        val chosen = if (
            /* This first authored operand runs before branch selection. */ continuationBoolean("i", passGate) &&
                /* Its RHS is not always evaluated. */ continuationBoolean("j", true)
        ) {
            continuationTrace += "I"
            11L
        } else 13L
        val arm = when {
            /* The first subjectless guard is also authored here. */ continuationBoolean("a", passGate) &&
                /* This RHS follows a truthy first operand. */ continuationBoolean("b", true) -> 17L
            else -> 19L
        }
        while (
            /* Reevaluate the loop header before every iteration. */ continuationBoolean("w", count < 1L) &&
                /* Skip this gate when the count has already changed. */ continuationBoolean("v", passGate)
        ) {
            continuationTrace += "W"
            count += 1L
        }
        do {
            continuationTrace += "D"
            count += 1L
        } while (
            /* The tail condition sees effects from the loop body. */ continuationBoolean("d", count < 2L) &&
                /* This gate only runs after a truthy tail operand. */ continuationBoolean("e", passGate)
        )
        return "$chosen:$arm:$count:$continuationTrace"
    }

    fun kotlin_explicit_boolean_operator_call(): String {
        continuationTrace = ""
        val result = continuationBoolean("x", false).and(
            /* A method argument is not a control-flow condition. */ continuationBoolean("y", true),
        )
        return "$result:$continuationTrace"
    }

    private fun continuationTailInput(value: Long): Boolean {
        continuationTrace += value
        return false
    }

    fun kotlin_shadowed_tail_control(): String {
        continuationTrace = ""
        val count = 91L
        do {
            var count = 4L
            continuationTrace += "S"
            count += 1L
        } while (
            /* The tail now sees a local from the loop body. */ continuationTailInput(count)
        )
        return "$count:$continuationTrace"
    }

    private fun continuationScopedTail(count: Long, expected: Long, total: Long): Boolean {
        continuationTrace += "$count/$expected/$total;"
        return total < 2L
    }

    fun kotlin_scoped_tail_locals(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var count = 91L
        var total = 0L
        do {
            var count = 4L
            val expected = if (total == 0L) 7L else 9L
            continuationTrace += "S"
            count += expected
            total += 1L
        } while (
            /* Both declarations are initialized on every edge to the tail. */ continuationScopedTail(count, expected, total)
        )
        return "$count:$total:$continuationTrace"
    }

    fun kotlin_continue_tail_control(): String {
        continuationTrace = ""
        var total = 0L
        do {
            total += 1L
            if (total == 1L) continue
            var waiting = 7L
            waiting += 2L
            continuationTrace += "W$waiting;"
        } while (
            /* Continue may bypass waiting, so its value is unproven. */ continuationScopedTail(total, 0L, total)
        )
        return "$total:$continuationTrace"
    }

    private inline fun continuationEntryOnce(source: Long, block: (Long) -> Long): Long = block(source)

    private inline fun continuationEntryTwice(source: Long, block: (Long) -> Long): Long =
        block(source) + block(source)

    fun kotlin_commented_inline_entries(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var count = 1L
        val positional = continuationEntryOnce(
            run { count += 2L; continuationTrace += "a"; 11L },
            /* The earlier argument has already run. */ { selected ->
                count += 4L
                continuationTrace += "b"
                selected + count
            },
        )
        val named = continuationEntryOnce(
            source = run { count += 8L; continuationTrace += "c"; 13L },
            /* A named lambda still begins at this brace. */ block = /* before brace */ { selected ->
                count += 16L
                continuationTrace += "d"
                selected + count
            },
        )
        val shadow = continuationEntryOnce(
            run { count += 32L; continuationTrace += "s"; 101L },
            /* This parameter shadows the caller value. */ { count ->
                continuationTrace += "t"
                count
            },
        )
        val repeated = continuationEntryTwice(
            run { count += 64L; continuationTrace += "e"; 17L },
            /* The helper can invoke this more than once. */ { selected ->
                count += 1L
                continuationTrace += "f"
                selected + count
            },
        )
        return "$positional:$named:$shadow:$repeated:$count:$continuationTrace"
    }

    private fun continuationNullableInlineValue(value: Long): Long = value

    private fun continuationNullableInlineFallback(count: Long): Long {
        continuationTrace += "f"
        return 100L + count
    }

    fun kotlin_nullable_inline_continuations(present: Boolean): String {
        continuationTrace = ""
        var count = 1L
        val selected = run {
            count += 2L
            continuationTrace += "r"
            if (present) 11L else null
        }?.let(
            /* The receiver effects precede this non-null callback. */ { value ->
                var delta = 2L
                listOf(
                    run { count += 4L; delta += 3L; continuationTrace += "b"; value },
                    continuationNullableInlineValue(value + count + delta),
                ).sum()
            },
        ) ?:
            /* The null fallback sees the receiver effects without invoking the callback. */ continuationNullableInlineFallback(count)
        return "$selected:$count:$continuationTrace"
    }

    fun kotlin_nullable_inline_shadow_control(): String {
        continuationTrace = ""
        var count = 5L
        val receiver = run {
            count += 2L
            continuationTrace += "s"
            if (count == 7L) 23L else null
        }
        val selected = receiver?.let(
            /* The callback parameter shadows the caller count. */ { count ->
                continuationTrace += "t"
                count
            },
        )
        return "$selected:$count:$continuationTrace"
    }

    @Suppress("UNUSED_PARAMETER")
    private inline fun continuationReorderedInvoke(first: Long, later: Long, block: (Long) -> Long): Long = block(first)

    private fun continuationReorderedScalar(value: Long): Long = value

    fun kotlin_reordered_inline_locals(): String {
        continuationTrace = ""
        var count = 1L
        val result = continuationReorderedInvoke(
            later = run { continuationTrace += "l"; count += 2L; 9L },
            /* Authored named callback between first and last scalar effects. */ block = { selected ->
                var delta = 2L
                listOf(
                    run { continuationTrace += "b"; count += 8L; delta += 4L; selected },
                    continuationReorderedScalar(count + delta + selected),
                ).sum()
            },
            first = run { continuationTrace += "f"; count += 4L; 3L },
        )
        return "$result:$count:$continuationTrace"
    }

    fun kotlin_reordered_inline_shadow_control(): String {
        continuationTrace = ""
        var count = 10L
        val result = continuationReorderedInvoke(
            later = run { continuationTrace += "m"; count += 2L; 21L },
            /* The callback's parameter binds the caller scalar's name. */ block = { count ->
                continuationTrace += "s"
                count
            },
            first = run { continuationTrace += "n"; count += 4L; 71L },
        )
        return "$result:$count:$continuationTrace"
    }

    private fun continuationWhenScalar(value: Long): Long = value

    fun kotlin_when_inline_subject(value: Long): String {
        continuationTrace = ""
        var count = 1L
        val result = when (run { continuationTrace += "s"; count += 2L; value }) {
            0L -> run {
                continuationTrace += "z"
                count += 4L
                listOf(
                    continuationWhenScalar(count),
                ).sum()
            }
            else -> run {
                continuationTrace += "e"
                count += 8L
                listOf(
                    continuationWhenScalar(count),
                ).sum()
            }
        }
        return "$result:$count:$continuationTrace"
    }

    fun kotlin_when_inline_bound_subject(value: Long): String {
        continuationTrace = ""
        val outside = 5L
        val result = when (val chosen = run { continuationTrace += "s"; value }) {
            0L -> run {
                continuationTrace += "a"
                listOf(
                    continuationWhenScalar(outside + chosen),
                ).sum()
            }
            else -> run {
                continuationTrace += "b"
                listOf(
                    continuationWhenScalar(outside + chosen),
                ).sum()
            }
        }
        return "$result:$outside:$continuationTrace"
    }

    fun kotlin_when_inline_shadowed_subject(): String {
        continuationTrace = ""
        var count = 72L
        val result = when (val count = run { continuationTrace += "s"; 0L }) {
            0L -> run {
                continuationTrace += "x"
                listOf(
                    continuationWhenScalar(count),
                ).sum()
            }
            else -> 1L
        }
        val returnedCount = listOf(
            continuationWhenScalar(count),
        ).sum()
        return "$result:$returnedCount:$continuationTrace"
    }

    private fun continuationWideQuotientScalar(value: Long): Long = value
    private fun continuationWideRemainderScalar(value: Long): Long = value
    private fun continuationWideNarrowingScalar(value: Long): Long = value

    fun kotlin_cross_width_divisor_continuations(mode: String): String {
        continuationTrace = ""
        val input = when (mode) {
            "2" -> Long.MIN_VALUE
            "3" -> 1L
            else -> 8L
        }
        val bits = when (mode) {
            "1" -> 0
            "2" -> -1
            "3" -> Int.MIN_VALUE
            else -> 2
        }
        val wide = when (mode) {
            "1" -> 4_294_967_296L
            "2" -> -1L
            "3" -> Long.MIN_VALUE
            else -> 2L
        }
        var calls = 0L
        val first = continuationModuleWideSafeQuotient(input, bits, 3L, 5L) { hit ->
            var delta = 2L
            listOf(
                run { continuationTrace += "q"; calls += 1L; delta += 5L; hit },
                continuationWideQuotientScalar(hit + calls + delta),
            ).sum()
        }
        val second = continuationModuleWideSafeRemainder(input, bits, 7L, 11L) { hit ->
            var delta = 2L
            listOf(
                run { continuationTrace += "r"; calls += 1L; delta += 5L; hit },
                continuationWideRemainderScalar(hit + calls + delta),
            ).sum()
        }
        val third = continuationModuleWideNarrowingControl(input, wide, 13L, 17L) { hit ->
            var delta = 2L
            listOf(
                run { continuationTrace += "n"; calls += 1L; delta += 5L; hit },
                continuationWideNarrowingScalar(hit + calls + delta),
            ).sum()
        }
        return "$first:$second:$third:$calls:$continuationTrace"
    }

    fun kotlin_split_comparisons(mode: Long): String {
        continuationTrace = ""
        var count = 1L
        val ordered = run { count += 2L; continuationTrace += "l"; count } <
            (run { count += 4L; continuationTrace += "r"; count - mode })
        val equal = run { count += 8L; continuationTrace += "s"; count } ==
            /* equal right */ run { count += 16L; continuationTrace += "t"; count - 16L + mode }
        val different = run { count += 32L; continuationTrace += "u"; count } !=
            (run { count += 64L; continuationTrace += "v"; count })
        return "$ordered:$equal:$different:$count:$continuationTrace"
    }

    fun kotlin_split_custom_comparisons(mode: Long): String {
        continuationTrace = ""
        var count = 1L
        fun probe(tag: String, value: Long): ContinuationCompareOperand {
            continuationTrace += tag
            return ContinuationCompareOperand(value) { continuationTrace += it }
        }
        val ordered = run { count += 2L; probe("a", count) } >=
            (run { count += 4L; probe("b", count - mode) })
        val left: ContinuationCompareOperand? = if (mode < 0L) null else probe("l", count)
        val right: ContinuationCompareOperand? = if (mode < 0L) null else left
        val equal = left ==
            /* nullable right */ run { count += 8L; if (mode > 0L) probe("d", count - 8L) else right }
        val identical = left ===
            (run { count += 16L; continuationTrace += "i"; right })
        return "$ordered:$equal:$identical:$count:$continuationTrace"
    }

    fun kotlin_split_literal_null(mode: Long): String {
        continuationTrace = ""
        var count = 1L
        fun operand(tag: String, increment: Long): ContinuationCompareOperand? {
            count += increment
            continuationTrace += tag
            return if (mode == 0L) null else ContinuationCompareOperand(count) { continuationTrace += it }
        }
        val same = operand("l", 2L) ==
            /* literal null comparison */ null
        val different = operand("r", 4L) !==
            (null)
        return "$same:$different:$count:$continuationTrace"
    }

    fun kotlin_split_floating_comparisons(mode: Long): String {
        continuationTrace = ""
        var count = 1L
        val left = if (mode == 0L) Double.NaN else -0.0
        val right = if (mode == 0L) Double.NaN else 0.0
        val equal = run { count += 2L; continuationTrace += "a"; left } ==
            (run { count += 4L; continuationTrace += "b"; right })
        val greater = run { count += 8L; continuationTrace += "c"; left } >
            /* floating order */ run { count += 16L; continuationTrace += "d"; right }
        val lessOrEqual = run { count += 32L; continuationTrace += "e"; left } <=
            (
                run { count += 64L; continuationTrace += "f"; right }
            )
        return "$equal:$greater:$lessOrEqual:$count:$continuationTrace"
    }

    private inline fun <T> continuationComparisonGate(pivot: Long, action: (Long) -> T): T =
        if (pivot >=
            (0L)
        ) action(3L) else action(5L)

    fun kotlin_split_comparison_inline_guard(mode: Long): String {
        continuationTrace = ""
        var count = 1L
        val result = continuationComparisonGate(mode) { delivered ->
            var delta = 1L
            val parts = listOf(
                run { count += 4L; delta += 2L; continuationTrace += "m"; delivered },
                continuationSnapshotValue(count + delta),
            )
            parts.sum()
        }
        return "$result:$count:$continuationTrace"
    }

    fun kotlin_split_prefix_operands(enabled: Boolean): String {
        continuationTrace = ""
        var count = 1L
        fun operand(value: Long) = ContinuationPrefixOperand(value) { continuationTrace += it }
        val negative = -
            /* minus group */ (
                run { count += 2L; continuationTrace += "m"; operand(count) }
            )
        val positive = +
            /* plus right */ (run { count += 4L; continuationTrace += "p"; operand(count + negative.value) })
        val conditional = enabled && !
            /* Boolean not right */ run { count += 8L; continuationTrace += "b"; false }
        val customNot = !
            /* custom not right */ (run { count += 16L; continuationTrace += "c"; operand(0L) })
        val literal = -
            /* constant right */ (12L)
        val builtinMinus = -
            /* native number right */ (run { count += 32L; continuationTrace += "n"; count })
        return "${negative.value}:${positive.value}:$conditional:$customNot:$literal:$builtinMinus:$count:$continuationTrace"
    }

    fun kotlin_selector_chain_direct(): String {
        continuationTrace = ""
        var count = 1L
        val result = run { count += 2L; continuationTrace += "r"; 10L }
            .plus(run { count += 4L; continuationTrace += "a"; count })
            .minus(run { count += 8L; continuationTrace += "b"; 1L })
        return "$result:$count:$continuationTrace"
    }

    fun kotlin_selector_chain_nullable(present: Boolean): String {
        continuationTrace = ""
        var count = 1L
        val result = run { count += 2L; continuationTrace += "s"; if (present) 30L else null }
            ?.plus(run { count += 4L; continuationTrace += "n"; count })
            ?.minus(run { count += 8L; continuationTrace += "m"; 1L })
        return "$result:$count:$continuationTrace"
    }

    private fun continuationSnapshotValue(value: Long): Long = value

    fun kotlin_inline_scope_returns(): String {
        continuationTrace = ""
        var count = 1L
        val scopeLabel = "outer"
        val result = listOf(
            run {
                val scopeLabel = "inner"
                var retired = 91L
                count += 4L
                retired += 2L
                continuationTrace += scopeLabel.first()
                retired
            },
            continuationSnapshotValue(count),
        ).sum()
        return "$result:$count:$scopeLabel:$continuationTrace"
    }

    fun kotlin_inline_scope_throws(): String {
        continuationTrace = ""
        var count = 1L
        val scopeLabel = "outer"
        val result = listOf(
            runCatching {
                val scopeLabel = "throw"
                var retired = 9L
                count += 2L
                retired += 4L
                continuationTrace += scopeLabel.first()
                error(retired.toString())
            }.exceptionOrNull()?.message?.length?.toLong() ?: 0L,
            continuationSnapshotValue(count),
        ).sum()
        return "$result:$count:$scopeLabel:$continuationTrace"
    }

    fun kotlin_inline_scope_nonlocal_return(): String {
        continuationTrace = ""
        val scopeLabel = "outer"
        try {
            run {
                val scopeLabel = "return"
                val retired = 5L
                continuationTrace += "r"
                return "$retired:$scopeLabel:$continuationTrace"
            }
        } finally {
            continuationTrace += "f"
            check(scopeLabel == "outer" && continuationTrace == "rf")
        }
    }

    private fun continuationFinallyValue(value: Long): Long = value

    fun kotlin_finally_definite_assignment(input: Long): String {
        continuationTrace = ""
        val released: Long
        val pending: Long
        var count = 1L
        try {
            continuationTrace += "t"
            count += 2L
            if (input == 1L) error("handled")
        } catch (_: IllegalStateException) {
            continuationTrace += "c"
            count += 4L
        } finally {
            released =
                continuationFinallyValue(count + 5L)
            if (input == 2L) pending = 19L
            continuationTrace += "f"
        }
        val total = listOf(
            continuationFinallyValue(released + count),
        ).sum()
        return "$total:$count:$released:$continuationTrace"
    }

    private fun continuationIndexedLiveInput(value: Long): Long {
        continuationTrace += "r"
        return value
    }

    fun kotlin_indexed_live_setter(enabled: Boolean): String {
        continuationTrace = ""
        var count = 1L
        val board = ContinuationLiveSetterBoard { marker -> continuationTrace += marker; count += if (marker == "g") 8L else 16L }
        if (enabled) {
            run { count += 2L; continuationTrace += "o"; board }[
                run { count += 4L; continuationTrace += "i"; 0 },
            ] +=
                continuationIndexedLiveInput(count)
        }
        return "${board.result()}:$count:$continuationTrace"
    }

    fun kotlin_indexed_live_in_place(): String {
        continuationTrace = ""
        var count = 1L
        val board = ContinuationLiveMutatingBoard { marker -> continuationTrace += marker; count += if (marker == "g") 8L else 16L }
        run { count += 2L; continuationTrace += "o"; board }[
            run { count += 4L; continuationTrace += "i"; 0 },
        ] +=
            continuationIndexedLiveInput(count)
        return "${board.result()}:$count:$continuationTrace"
    }

    private fun continuationRepeatValue(value: Long): Long = value

    fun kotlin_repeat_inline_scope(limit: Long): String {
        continuationTrace = ""
        var count = 1L
        val scopeLabel = "outer"
        val result = listOf(
            run {
                repeat(limit.toInt()) { turn ->
                    val scopeLabel = "turn"
                    var delta = 2L
                    listOf(
                        run { continuationTrace += "$turn"; count += 3L; delta += 5L; count },
                        continuationRepeatValue(count + delta + scopeLabel.length),
                    ).sum()
                }
                count
            },
            continuationRepeatValue(count + scopeLabel.length),
        ).sum()
        return "$result:$count:$scopeLabel:$continuationTrace"
    }

    private fun continuationResultValue(value: Long): Long = value

    fun kotlin_result_inline_branches(success: Boolean): String {
        continuationTrace = ""
        var count = 1L
        val scopeLabel = "outer"
        val receiver = if (success) Result.success(19L) else Result.failure(IllegalStateException("failure"))
        val result = listOf(
            run {
                receiver.onSuccess { value ->
                    val scopeLabel = "success"
                    var delta = 2L
                    listOf(
                        run { continuationTrace += "s"; count += 3L; delta += 5L; value },
                        continuationResultValue(value + delta + count + scopeLabel.length),
                    ).sum()
                }.onFailure { problem ->
                    val scopeLabel = "failure"
                    var delta = 2L
                    listOf(
                        run { continuationTrace += "f"; count += 8L; delta += 6L; problem.message!!.length.toLong() },
                        continuationResultValue(count + delta + scopeLabel.length),
                    ).sum()
                }.getOrDefault(-1L)
            },
            continuationResultValue(count + scopeLabel.length),
        ).sum()
        return "$result:$count:$scopeLabel:$continuationTrace"
    }

    private fun continuationIterableValue(value: Long): Long = value

    private inline fun Long.forEach(action: (Long) -> Unit) {
        if (this > 0L) action(this)
    }

    fun kotlin_iterable_inline_scope(populate: Boolean): String {
        continuationTrace = ""
        var count = 1L
        val scopeLabel = "outer"
        val items: Iterable<Long> = if (populate) listOf(3L, 4L) else emptyList()
        val result = listOf(
            run {
                0L.forEach { item -> continuationTrace += "unreachable"; count += item }
                items.forEach { item ->
                    val scopeLabel = "item"
                    var delta = 2L
                    listOf(
                        run { continuationTrace += "$item"; count += item; delta += 5L; count },
                        continuationIterableValue(count + delta + scopeLabel.length),
                    ).sum()
                }
                count
            },
            continuationIterableValue(count + scopeLabel.length),
        ).sum()
        return "$result:$count:$scopeLabel:$continuationTrace"
    }

    private fun continuationFoldValue(value: Long): Long = value

    private inline fun Long.fold(initial: Long, operation: (Long, Long) -> Long): Long =
        if (this > 0L) operation(initial, this) else initial

    fun kotlin_fold_inline_scope(populate: Boolean): String {
        continuationTrace = ""
        var count = 1L
        val scopeLabel = "outer"
        val items: Iterable<Long> = if (populate) listOf(3L, 4L) else emptyList()
        0L.fold(100L) { accum, item -> continuationTrace += "unreachable"; accum + item }
        val folded = items.fold(
            run { continuationTrace += "I"; 10L },
        ) { accumulator, item ->
            val scopeLabel = "fold"
            var delta = 2L
            val next = listOf(
                run { continuationTrace += "$item"; count += item; delta += 5L; 0L },
                continuationFoldValue(accumulator + item + count + delta + scopeLabel.length),
            ).sum()
            val returned = next
            returned
        }
        val result = listOf(
            folded,
            continuationFoldValue(count + scopeLabel.length),
        ).sum()
        return "$result:$folded:$count:$scopeLabel:$continuationTrace"
    }

    private fun continuationMapValue(key: String, number: Long): Long {
        continuationTrace += key
        return number
    }

    private inline fun Long.map(transform: (Pair<String, Long>) -> String): List<String> =
        listOf(transform("foreign" to this))

    fun kotlin_iterable_map_expression(populate: Boolean): String {
        continuationTrace = ""
        var count = 1L
        val items: Iterable<Pair<String, Long>> = if (populate) listOf("a" to 3L, "b" to 4L) else emptyList()
        val foreign = 9L.map { (key, number) ->
            (key + "~") + number
        }
        val lazy = items.asSequence().map { (key, number) ->
            (key + "!") + error("Lazy map invoked with $number")
        }
        val mapped = items.map { (key, number) ->
            count += number
            (key + "=") + continuationMapValue(key, number + count)
        }
        val result = "$foreign:$mapped:$count:$continuationTrace"
        check(lazy.iterator().hasNext() == populate)
        return result
    }

    private inline fun Long.mapIndexed(transform: (Int, String) -> String): List<String> =
        listOf(transform(42, "custom"))

    fun kotlin_iterable_map_indexed(populate: Boolean): String {
        continuationTrace = ""
        var count = 1L
        val items: Iterable<Pair<String, Long>> = if (populate) listOf("a" to 3L, "b" to 4L) else emptyList()
        val foreign = 9L.mapIndexed { position, key ->
            (key + "~") + position
        }
        val lazy = items.asSequence().mapIndexed { position, (key, _) ->
            (key + "!") + error("Lazy indexed map invoked at $position")
        }
        val mapped = items.mapIndexed { position, (key, number) ->
            count += number
            (key + "=") + continuationMapValue(key, position + number + count)
        }
        val result = "$foreign:$mapped:$count:$continuationTrace"
        check(lazy.iterator().hasNext() == populate)
        return result
    }

    private fun continuationFilterValue(key: String, value: Long, chosen: String): Boolean {
        continuationTrace += key
        return key == chosen && value > 0L
    }

    private inline fun Long.filterIndexed(predicate: (Int, String) -> Boolean): List<Long> =
        if (predicate(7, "custom")) listOf(this) else emptyList()

    fun kotlin_iterable_filter_results(populate: Boolean): String {
        continuationTrace = ""
        val items: Iterable<Pair<String, Long>> = if (populate) listOf("a" to 3L, "b" to 4L) else emptyList()
        val foreign = 9L.filterIndexed { position, key ->
            (position == 7) && key == "custom"
        }
        val lazy = items.asSequence().filter { (key, value) ->
            (key == "a") && value > 0L
        }.toList()
        val filtered = items.filter { (key, value) ->
            (continuationFilterValue(key, value, "b"))
        }
        val indexed = items.filterIndexed { position, (key, value) ->
            (position == 0) && continuationFilterValue(key, value, "a")
        }
        val result = "$foreign:$lazy:$filtered:$indexed:$continuationTrace"
        return result
    }

    private inline fun Long.takeWhile(predicate: (String) -> Boolean): List<Long> =
        if (predicate("custom")) listOf(this) else emptyList()

    fun kotlin_collection_prefix_predicates(populate: Boolean): String {
        continuationTrace = ""
        val items: Iterable<Pair<String, Long>> = if (populate) listOf("a" to 3L, "b" to 4L, "c" to 5L) else emptyList()
        val custom = 9L.takeWhile { key ->
            (key == "custom") && populate
        }
        val lazy = items.asSequence().dropWhile { (key, value) ->
            (key == "a") && value > 0L
        }.toList()
        val rejected = items.filterNot { (key, value) ->
            (continuationFilterValue(key, value, "b"))
        }
        val front = items.takeWhile { (key, value) ->
            (value > 0L) && continuationFilterValue(key, value, "a")
        }
        val tail = items.dropWhile { (key, value) ->
            (key != "c") && continuationFilterValue(key, value, "a")
        }
        val entries = items.toMap()
        val keptEntries = entries.filter { (key, value) ->
            (continuationFilterValue(key, value, "b")) && value < 99L
        }
        val rejectedEntries = entries.filterNot { (key, value) ->
            (continuationFilterValue(key, value, "b")) || value < 0L
        }
        val result = "$custom:$lazy:$rejected:$front:$tail:$keptEntries:$rejectedEntries:$continuationTrace"
        return result
    }

    private inline fun Long.any(predicate: (String) -> Boolean): Boolean =
        predicate("custom")

    fun kotlin_collection_quantified_predicates(populate: Boolean): String {
        continuationTrace = ""
        val items: Iterable<Pair<String, Long>> = if (populate) listOf("a" to 3L, "b" to 4L, "c" to 5L) else emptyList()
        val custom = 9L.any { key ->
            (key == "custom") && populate
        }
        val lazy = items.asSequence().all { (key, value) ->
            (key != "b") && value > 0L
        }
        val any = items.any { (key, value) ->
            (continuationFilterValue(key, value, "b")) || value < 0L
        }
        val all = items.all { (key, value) ->
            (continuationFilterValue(key, value, "a")) && value < 99L
        }
        val none = items.none { (key, value) ->
            (continuationFilterValue(key, value, "b"))
        }
        val entries = items.toMap()
        val mapAny = entries.any { (key, value) ->
            (continuationFilterValue(key, value, "b"))
        }
        val mapAll = entries.all { (key, value) ->
            (continuationFilterValue(key, value, "a"))
        }
        val mapNone = entries.none { (key, value) ->
            (continuationFilterValue(key, value, "b"))
        }
        val result = "$custom:$lazy:$any:$all:$none:$mapAny:$mapAll:$mapNone:$continuationTrace"
        return result
    }

    fun kotlin_collection_selection_predicates(populate: Boolean): String {
        continuationTrace = ""
        val items: List<Pair<String, Long>> = if (populate) listOf("a" to 3L, "b" to 4L, "c" to 5L) else emptyList()
        val iterable: Iterable<Pair<String, Long>> = items
        val first = iterable.firstOrNull { (key, value) ->
            (continuationFilterValue(key, value, "b")) || value < 0L
        }
        val found = iterable.find { (key, value) ->
            (continuationFilterValue(key, value, "b"))
        }
        val iterableLast = iterable.lastOrNull { (key, value) ->
            (continuationFilterValue(key, value, "b"))
        }
        val listLast = items.lastOrNull { (key, value) ->
            (continuationFilterValue(key, value, "b"))
        }
        val foundLast = items.findLast { (key, value) ->
            (continuationFilterValue(key, value, "b"))
        }
        val single = iterable.singleOrNull { (key, value) ->
            (continuationFilterValue(key, value, "b"))
        }
        val multiple = iterable.singleOrNull { (key, value) ->
            (continuationFilterValue(key, value, "missing")) || value < 5L
        }
        val lazy = iterable.asSequence().find { (key, value) ->
            (key == "a") && value > 0L
        }
        val result = "${first?.first}:${found?.first}:${iterableLast?.first}:${listLast?.first}:${foundLast?.first}:${single?.first}:${multiple?.first}:${lazy?.first}:$continuationTrace"
        return result
    }

    private fun continuationNullableTransform(key: String, value: Long, chosen: String): String? {
        continuationTrace += key
        return if (key == chosen) "$key=$value" else null
    }

    fun kotlin_collection_nullable_transforms(populate: Boolean): String {
        continuationTrace = ""
        val items: Iterable<Pair<String, Long>> = if (populate) listOf("a" to 3L, "b" to 4L, "c" to 5L) else emptyList()
        val mapped = items.mapNotNull { (key, value) ->
            (continuationNullableTransform(key, value, "b"))
        }
        val indexed = items.mapIndexedNotNull { index, (key, value) ->
            (continuationNullableTransform(key, value + index, "c"))
        }
        val entries = items.toMap()
        val mapMapped = entries.mapNotNull { (key, value) ->
            (continuationNullableTransform(key, value, "a"))
        }
        val first = items.firstNotNullOfOrNull { (key, value) ->
            (continuationNullableTransform(key, value, "b"))
        }
        val firstMap = entries.firstNotNullOfOrNull { (key, value) ->
            (continuationNullableTransform(key, value, "c"))
        }
        val strict = try {
            items.firstNotNullOf { (key, value) ->
                (continuationNullableTransform(key, value, "none"))
            }
        } catch (_: NoSuchElementException) {
            "missing"
        }
        val strictMap = try {
            entries.firstNotNullOf { (key, value) ->
                (continuationNullableTransform(key, value, "b"))
            }
        } catch (_: NoSuchElementException) {
            "missing"
        }
        val lazy = items.asSequence().mapNotNull { (key, value) ->
            (continuationNullableTransform(key, value, "a"))
        }.firstOrNull()
        val result = "$mapped:$indexed:$mapMapped:$first:$firstMap:$strict:$strictMap:$lazy:$continuationTrace"
        return result
    }

    fun kotlin_collection_labeled_results(populate: Boolean): String {
        continuationTrace = ""
        val items: Iterable<Pair<String, Long>> = if (populate) listOf("a" to 3L, "b" to 4L, "c" to 5L) else emptyList()
        val selected = items.filterIndexed choose@{ position, (key, value) ->
            if (position == 0) {
                return@choose (
                    continuationFilterValue(key, value, "a")
                )
            }
            if (position == 1) {
                val value = 31L
                return@choose (
                    continuationFilterValue(key, value, "b")
                )
            }
            (continuationFilterValue(key, value, "skip"))
        }
        val result = "$selected:$continuationTrace"
        return result
    }

    private fun continuationFoldSeed(tag: String): Long {
        continuationTrace += tag
        return 1L
    }

    private fun continuationFoldElement(position: Int, accumulator: Long, key: String, value: Long): Long {
        continuationTrace += key
        return accumulator * 2L + value + position
    }

    fun kotlin_fold_accumulation_results(populate: Boolean): String {
        continuationTrace = ""
        val items: List<Pair<String, Long>> = if (populate) listOf("a" to 3L, "b" to 4L, "c" to 5L) else emptyList()
        val fold = items.fold(continuationFoldSeed("F")) { accumulator, (key, value) ->
            (continuationFoldElement(0, accumulator, key, value))
        }
        val forward = items.foldIndexed(continuationFoldSeed("I")) { position, accumulator, (key, value) ->
            (continuationFoldElement(position, accumulator, key, value))
        }
        val reverse = items.foldRight(continuationFoldSeed("R")) { (key, value), accumulator ->
            (continuationFoldElement(0, accumulator, key, value))
        }
        val reverseIndexed = items.foldRightIndexed(continuationFoldSeed("Q")) { position, (key, value), accumulator ->
            (continuationFoldElement(position, accumulator, key, value))
        }
        val running = items.runningFold(continuationFoldSeed("S")) { accumulator, (key, value) ->
            (continuationFoldElement(0, accumulator, key, value))
        }
        val runningIndexed = items.runningFoldIndexed(continuationFoldSeed("U")) { position, accumulator, (key, value) ->
            (continuationFoldElement(position, accumulator, key, value))
        }
        val scan = items.scan(continuationFoldSeed("X")) { accumulator, (key, value) ->
            (continuationFoldElement(0, accumulator, key, value))
        }
        val scanIndexed = items.scanIndexed(continuationFoldSeed("Y")) { position, accumulator, (key, value) ->
            (continuationFoldElement(position, accumulator, key, value))
        }
        val lazy = items.asSequence().scanIndexed(continuationFoldSeed("L")) { position, accumulator, (key, value) ->
            (continuationFoldElement(position, accumulator, key, value))
        }.take(2).toList()
        val result = "$fold:$forward:$reverse:$reverseIndexed:$running:$runningIndexed:$scan:$scanIndexed:$lazy:$continuationTrace"
        return result
    }

    private fun continuationReduceElement(tag: String, position: Int, accumulator: Long, item: Long): Long {
        continuationTrace += "$tag$item"
        return accumulator * 2L + item + position
    }

    fun kotlin_reduction_results(mode: Long): String {
        continuationTrace = ""
        val items: List<Long> = when (mode) {
            2L -> listOf(3L, 4L, 5L)
            1L -> listOf(3L)
            else -> emptyList()
        }
        val forward = try {
            items.reduce { accumulator, item ->
                (continuationReduceElement("F", 0, accumulator, item))
            }.toString()
        } catch (_: UnsupportedOperationException) {
            "empty"
        }
        val forwardIndexed = try {
            items.reduceIndexed { position, accumulator, item ->
                (continuationReduceElement("I", position, accumulator, item))
            }.toString()
        } catch (_: UnsupportedOperationException) {
            "empty"
        }
        val reverse = try {
            items.reduceRight { item, accumulator ->
                (continuationReduceElement("R", 0, accumulator, item))
            }.toString()
        } catch (_: UnsupportedOperationException) {
            "empty"
        }
        val reverseIndexed = try {
            items.reduceRightIndexed { position, item, accumulator ->
                (continuationReduceElement("Q", position, accumulator, item))
            }.toString()
        } catch (_: UnsupportedOperationException) {
            "empty"
        }
        val forwardOrNull = items.reduceOrNull { accumulator, item ->
            (continuationReduceElement("N", 0, accumulator, item))
        }
        val forwardIndexedOrNull = items.reduceIndexedOrNull { position, accumulator, item ->
            (continuationReduceElement("O", position, accumulator, item))
        }
        val reverseOrNull = items.reduceRightOrNull { item, accumulator ->
            (continuationReduceElement("P", 0, accumulator, item))
        }
        val reverseIndexedOrNull = items.reduceRightIndexedOrNull { position, item, accumulator ->
            (continuationReduceElement("Z", position, accumulator, item))
        }
        val running = items.runningReduce { accumulator, item ->
            (continuationReduceElement("A", 0, accumulator, item))
        }
        val runningIndexed = items.runningReduceIndexed { position, accumulator, item ->
            (continuationReduceElement("B", position, accumulator, item))
        }
        val lazy = items.asSequence().runningReduceIndexed { position, accumulator, item ->
            (continuationReduceElement("L", position, accumulator, item))
        }.take(2).toList()
        val result = "$forward:$forwardIndexed:$reverse:$reverseIndexed:$forwardOrNull:$forwardIndexedOrNull:$reverseOrNull:$reverseIndexedOrNull:$running:$runningIndexed:$lazy:$continuationTrace"
        return result
    }

    private fun continuationAssociationElement(tag: String, item: Long): Long {
        continuationTrace += "$tag$item"
        return item * 10L
    }

    private fun continuationAssociationEntry(tag: String, key: String, value: Long): Long {
        continuationTrace += "$tag$key$value"
        return key.length + value
    }

    fun kotlin_association_results(populate: Boolean): String {
        continuationTrace = ""
        val items = if (populate) listOf(3L, 4L, 5L) else emptyList()
        val entries = if (populate) linkedMapOf("a" to 3L, "bb" to 4L, "ccc" to 5L) else emptyMap()
        val paired = items.associate { item ->
            (item % 2L to continuationAssociationElement("A", item))
        }
        val selected = items.associateBy { item ->
            (continuationAssociationElement("B", item) / 10L % 2L)
        }
        val valued = items.associateWith { item ->
            (continuationAssociationElement("C", item))
        }
        val grouped = items.groupBy { item ->
            (continuationAssociationElement("D", item) / 10L % 2L)
        }
        val keys = entries.mapKeys { (key, value) ->
            (continuationAssociationEntry("K", key, value) / 2L % 2L)
        }
        val values = entries.mapValues { (key, value) ->
            (continuationAssociationEntry("V", key, value))
        }
        val sequence = items.asSequence().take(1).associateWith { item ->
            (continuationAssociationElement("S", item))
        }
        val result = "$paired:$selected:$valued:$grouped:$keys:$values:$sequence:$continuationTrace"
        return result
    }

    private fun continuationPairedValue(tag: String, item: Long): Long {
        continuationTrace += "$tag$item"
        return item * 10L
    }

    private fun continuationGroupedValue(item: Long): Long? {
        continuationTrace += "W$item"
        return if (item == 5L) null else item * 100L
    }

    fun kotlin_paired_collection_results(mode: Long): String {
        continuationTrace = ""
        val items = if (mode == 0L) emptyList() else listOf(3L, 4L, 5L)
        val associated = items.associateBy(
            keySelector = { keyItem ->
                (continuationPairedValue("A", keyItem) / 10L % 2L)
            },
            valueTransform = { valueItem ->
                if (mode == 1L && valueItem == 4L) return "halt:$continuationTrace"
                (continuationPairedValue("V", valueItem))
            },
        )
        val grouped = items.groupBy(
            keySelector = { keyItem ->
                (continuationPairedValue("G", keyItem) / 10L % 2L)
            },
            valueTransform = { valueItem ->
                (continuationGroupedValue(valueItem))
            },
        )
        val sequence = items.asSequence().take(1).associateBy(
            keySelector = { keyItem ->
                (continuationPairedValue("L", keyItem))
            },
            valueTransform = { valueItem ->
                (continuationPairedValue("M", valueItem))
            },
        )
        val result = "$associated:$grouped:$sequence:$continuationTrace"
        return result
    }

    private fun continuationArrayText(tag: String, item: String): Int {
        continuationTrace += "$tag$item;"
        return item.length
    }

    private fun continuationArrayNullable(item: String): Int? {
        continuationTrace += "N$item;"
        return item.length.takeIf { it > 1 }
    }

    private fun continuationArrayFilter(position: Int, item: Int): Boolean {
        continuationTrace += "I$position=$item;"
        return position + item > 4
    }

    private fun continuationArrayLong(item: Long): Boolean {
        continuationTrace += "L$item;"
        return item % 2L == 0L
    }

    private fun continuationArrayBoolean(item: Boolean): Boolean {
        continuationTrace += "B$item;"
        return item
    }

    private fun continuationArrayDouble(item: Double): Double {
        continuationTrace += "D$item;"
        return item * 2.0
    }

    fun kotlin_array_callback_results(populate: Boolean): String {
        continuationTrace = ""
        val words = if (populate) arrayOf("ab", "x", "cde") else emptyArray()
        val ints = if (populate) intArrayOf(3, 4, 5) else intArrayOf()
        val longs = if (populate) longArrayOf(1L, 6L, 7L) else longArrayOf()
        val flags = if (populate) booleanArrayOf(true, false, true) else booleanArrayOf()
        val decimals = if (populate) doubleArrayOf(1.25, 2.25) else doubleArrayOf()
        val mapped = words.mapIndexed { position, text ->
            (continuationArrayText("M", text) + position)
        }
        val nonNull = words.mapNotNull { text ->
            (continuationArrayNullable(text))
        }
        val filtered = ints.filterIndexed { position, number ->
            (continuationArrayFilter(position, number))
        }
        val last = longs.lastOrNull { number ->
            (continuationArrayLong(number))
        }
        val all = flags.all { flag ->
            (continuationArrayBoolean(flag))
        }
        val doubled = decimals.map { decimal ->
            (continuationArrayDouble(decimal))
        }
        val lazy = words.asSequence().take(1).map { text ->
            (continuationArrayText("S", text))
        }.toList()
        val result = "$mapped:$nonNull:$filtered:$last:$all:$doubled:$lazy:$continuationTrace"
        return result
    }

    private fun continuationIterationValue(tag: String, value: Long): Long {
        continuationTrace += "$tag$value;"
        return value
    }

    fun kotlin_iteration_callbacks(populate: Boolean): String {
        continuationTrace = ""
        val values = if (populate) listOf(3L, 4L) else emptyList()
        val objects = values.toTypedArray()
        val primitive = values.toLongArray()
        val entries = if (populate) linkedMapOf("a" to 3L, "bb" to 4L) else emptyMap()
        var total = 0L
        values.forEachIndexed { index, item ->
            var pending = 0L
            listOf(
                run { pending += item; total += item; 0L },
                continuationIterationValue("L", item + index),
            ).sum()
        }
        objects.forEach { item ->
            var pending = 0L
            listOf(
                run { pending += item; total += item; 0L },
                continuationIterationValue("A", item + 10L),
            ).sum()
        }
        primitive.forEachIndexed { index, item ->
            var pending = 0L
            listOf(
                run { pending += item; total += item; 0L },
                continuationIterationValue("P", item * 2L + index),
            ).sum()
        }
        entries.forEach { (key, item) ->
            var pending = 0L
            listOf(
                run { pending += item; total += item; 0L },
                continuationIterationValue("M", item + key.length),
            ).sum()
        }
        values.asSequence().take(1).forEach { item ->
            listOf(0L,
                continuationIterationValue("S", item + 20L),
            ).sum()
        }
        val result = "$total:$continuationTrace"
        return result
    }

    private fun continuationArrayAccumulate(tag: String, position: Int, accumulator: Long, item: Long): Long {
        continuationTrace += "$tag$item;"
        return accumulator * 2L + item + position
    }

    private fun continuationIntReduce(accumulator: Int, item: Int): Int {
        continuationTrace += "I$item;"
        return accumulator * 2 + item
    }

    private fun continuationDoubleReduce(accumulator: Double, item: Double): Double {
        continuationTrace += "D$item;"
        return accumulator * 2.0 + item
    }

    private fun continuationBooleanScan(position: Int, accumulator: Int, item: Boolean): Int {
        continuationTrace += "B$item;"
        return accumulator + position + if (item) 1 else 0
    }

    fun kotlin_array_accumulation(mode: Long): String {
        continuationTrace = ""
        val items = when (mode) {
            2L -> listOf(3L, 4L, 5L)
            1L -> listOf(3L)
            else -> emptyList()
        }
        val objects = items.toTypedArray()
        val ints = items.map(Long::toInt).toIntArray()
        val longs = items.toLongArray()
        val decimals = items.map { it.toDouble() - 1.5 }.toDoubleArray()
        val flags = items.map { it % 2L == 1L }.toBooleanArray()
        val folded = objects.foldIndexed(10L) { position, accumulator, item ->
            (continuationArrayAccumulate("F", position, accumulator, item))
        }
        val reverse = objects.reduceRightIndexedOrNull { position, item, accumulator ->
            (continuationArrayAccumulate("R", position, accumulator, item))
        }
        val strict = try {
            ints.reduce { accumulator, item ->
                (continuationIntReduce(accumulator, item))
            }.toString()
        } catch (_: UnsupportedOperationException) {
            "empty"
        }
        val longFold = longs.foldRightIndexed(10L) { position, item, accumulator ->
            (continuationArrayAccumulate("L", position, accumulator, item))
        }
        val running = decimals.runningReduce { accumulator, item ->
            (continuationDoubleReduce(accumulator, item))
        }
        val scanned = flags.scanIndexed(10) { position, accumulator, item ->
            (continuationBooleanScan(position, accumulator, item))
        }
        val result = "$folded:$reverse:$strict:$longFold:$running:$scanned:$continuationTrace"
        return result
    }

    private fun continuationPartitionAccept(tag: String, item: Long?): Boolean {
        continuationTrace += "$tag$item;"
        return item != null && item % 2L == 0L
    }

    fun kotlin_collection_partition(mode: Long): String {
        continuationTrace = ""
        val items = when (mode) {
            2L -> listOf(2L, 3L, 4L)
            1L -> listOf(3L)
            else -> emptyList()
        }
        val iterable: Iterable<Long?> = if (mode == 2L) items + listOf(null) else items
        val objects = iterable.toList().toTypedArray()
        val primitives = items.toLongArray()
        val (accepted, rejected) = iterable.partition { item ->
            (continuationPartitionAccept("I", item))
        }
        val objectResult = objects.partition { item ->
            (continuationPartitionAccept("A", item))
        }
        val primitiveResult = primitives.partition { item ->
            (continuationPartitionAccept("P", item))
        }
        val result = "$accepted/$rejected:$objectResult:$primitiveResult:$continuationTrace"
        return result
    }

    private fun continuationZipPair(tag: String, left: Any?, right: Any?): String {
        continuationTrace += "$tag$left/$right;"
        return "$left/$right"
    }

    fun kotlin_collection_zip(mode: Long): String {
        continuationTrace = ""
        val values = when (mode) {
            2L -> listOf(2L, 3L, 4L)
            1L -> listOf(3L)
            else -> emptyList()
        }
        val objects = if (mode == 2L) arrayOf(2L, null, 4L) else values.toTypedArray<Long?>()
        val strings = listOf("aa", "b")
        val iterable = values.zip(strings) { left, right ->
            (continuationZipPair("I", left, right))
        }
        val arrays = objects.zip(strings.toTypedArray()) { left, right ->
            (continuationZipPair("A", left, right))
        }
        val numbers = values.toLongArray().zip(longArrayOf(10L, 20L)) { left, right ->
            (continuationZipPair("P", left, right))
        }
        val flags = values.map { it % 2L == 0L }.toBooleanArray().zip(strings) { left, right ->
            (continuationZipPair("B", left, right))
        }
        val adjacent = values.zipWithNext { left, right ->
            (continuationZipPair("N", left, right))
        }
        val deferred = values.asSequence().zipWithNext { left, right ->
            (continuationZipPair("S", left, right))
        }.toList()
        val result = "$iterable:$arrays:$numbers:$flags:$adjacent:$deferred:$continuationTrace"
        return result
    }

    private fun continuationDestinationMap(position: Int, item: Long, size: Int): Long {
        continuationTrace += "M$position/$item/$size;"
        return item + position
    }

    private fun continuationDestinationNullable(item: Long?, size: Int): Long? {
        continuationTrace += "N$item/$size;"
        return item?.times(10L)
    }

    private fun continuationDestinationFilter(position: Int, item: Long, size: Int): Boolean {
        continuationTrace += "F$position/$item/$size;"
        return position % 2 == 0
    }

    private fun continuationDestinationReject(item: Long, size: Int): Boolean {
        continuationTrace += "R$item/$size;"
        return item % 2L == 0L
    }

    fun kotlin_collection_destination(mode: Long): String {
        continuationTrace = ""
        val items = when (mode) {
            2L -> listOf(2L, 3L, 4L)
            1L -> listOf(3L)
            else -> emptyList()
        }
        val boxed = if (mode == 2L) arrayOf(2L, null, 4L) else items.toTypedArray<Long?>()
        val primitives = items.toLongArray()
        val destination = mutableListOf(100L)
        val mapped = items.mapIndexedTo(destination) { position, item ->
            (continuationDestinationMap(position, item, destination.size))
        }
        val nullable = boxed.mapNotNullTo(destination) { item ->
            (continuationDestinationNullable(item, destination.size))
        }
        val filtered = primitives.filterIndexedTo(destination) { position, item ->
            (continuationDestinationFilter(position, item, destination.size))
        }
        val rejected = items.filterNotTo(destination) { item ->
            (continuationDestinationReject(item, destination.size))
        }
        val same = destination === mapped && destination === nullable && destination === filtered && destination === rejected
        val result = "$same:$destination:$continuationTrace"
        return result
    }

    fun kotlin_initialized_continue_tail(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var count = 91L
        var total = 0L
        do {
            var count = 4L
            val expected = if (total == 0L) 7L else 9L
            total += 1L
            if (total == 1L) {
                count += expected + 1L
                continuationTrace += "C"
                continue
            }
            count += expected
            continuationTrace += "N"
        } while (
            /* Every edge reaches both initializers before evaluating this tail. */ continuationScopedTail(count, expected, total)
        )
        return "$count:$total:$continuationTrace"
    }

    private fun continuationWhenSubject(tag: String, value: Long): Long {
        continuationTrace += tag
        return value
    }

    fun kotlin_when_subject_entry(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var count = 2L
        val first = when (
            /* The subject must run exactly once. */ continuationWhenSubject("S", count)
        ) {
            2L -> {
                continuationTrace += "A"
                count += 3L
                10L
            }
            else -> continuationWhenSubject("X", -1L)
        }
        val second = when (
            /* The second subject sees the mutation from the first arm. */ continuationWhenSubject("T", count)
        ) {
            2L -> continuationWhenSubject("Y", -2L)
            else -> continuationWhenSubject("B", 20L)
        }
        val bound = when (val measured =
            continuationWhenSubject("U", count)
        ) {
            5L -> measured + 25L
            else -> -3L
        }
        val sameLine = when (continuationWhenSubject("V", count)) {
            5L -> 40L
            else -> -4L
        }
        return "$first:$second:$bound:$sameLine:$count:$continuationTrace"
    }

    fun kotlin_when_grouped_subject(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var count = 2L
        val first = when (((
            /* Evaluate the grouped operand once before matching. */ continuationWhenSubject("S", count)
        ))) {
            2L -> {
                continuationTrace += "A"
                count += 3L
                10L
            }
            else -> continuationWhenSubject("X", -1L)
        }
        val second = when (
            (
                /* See the mutation from the first arm. */ continuationWhenSubject("T", count)
            )
        ) {
            2L -> continuationWhenSubject("Y", -2L)
            else -> continuationWhenSubject("B", 20L)
        }
        val inline = when ((continuationWhenSubject("U", count))) {
            5L -> 30L
            else -> -3L
        }
        return "$first:$second:$inline:$count:$continuationTrace"
    }

    fun kotlin_when_bound_continuation(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var measured = 2L
        val first = when (val measured = ((
            /* The initializer reads the outer local. */ continuationWhenSubject("S", measured + 3L)
        ))) {
            5L -> {
                continuationTrace += "A"
                measured + 5L
            }
            else -> continuationWhenSubject("X", -1L)
        }
        measured += 1L
        val second = when (
            val measured = (
                /* The selected arm reads the new binding. */ continuationWhenSubject("T", measured + 4L)
            )
        ) {
            5L -> continuationWhenSubject("Y", -2L)
            else ->
                continuationWhenSubject("B", measured + 13L)
        }
        return "$first:$second:$measured:$continuationTrace"
    }

    fun kotlin_when_typed_continuation(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var measured = 2L
        val first = when (val measured: Long = ((
            /* The initializer reads the outer local. */ continuationWhenSubject("S", measured + 3L)
        ))) {
            5L -> {
                continuationTrace += "A"
                measured + 5L
            }
            else -> continuationWhenSubject("X", -1L)
        }
        measured += 1L
        val second = when (
            val measured:
                kotlin.Long = (
                /* The selected arm reads the new binding. */ continuationWhenSubject("T", measured + 4L)
            )
        ) {
            5L -> continuationWhenSubject("Y", -2L)
            else ->
                continuationWhenSubject("B", measured + 13L)
        }
        return "$first:$second:$measured:$continuationTrace"
    }


    private fun continuationNestedWhenSubject(tag: String, value: Long): List<List<Long?>?> =
        listOf(listOf(continuationWhenSubject(tag, value)))

    fun kotlin_when_parameterized_continuation(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var measured = 2L
        val first = when (
            val measured:
                Long? = (
                /* This nullable binding still sees the caller number. */ continuationWhenSubject("S", measured + 3L)
            )
        ) {
            5L -> {
                continuationTrace += "A"
                (measured ?: -1L) + 5L
            }
            else -> continuationWhenSubject("X", -1L)
        }
        measured += 1L
        val second = when (
            val measured:
                kotlin.collections.List<
                    List<Long?>?
                >? = (
                /* The generic subject still sees the caller number. */ continuationNestedWhenSubject("T", measured + 4L)
            )
        ) {
            null -> continuationWhenSubject("Y", -2L)
            else ->
                continuationWhenSubject("B", measured!!.single()!!.single()!! + 13L)
        }
        return "$first:$second:$measured:$continuationTrace"
    }

    private fun continuationCallableSubject(tag: String, number: Long): (String) -> Long {
        val subject = continuationWhenSubject(tag, number)
        return { text -> subject + text.length }
    }

    private fun continuationProjectedSubject(tag: String, number: Long): MutableList<Long> =
        mutableListOf(continuationWhenSubject(tag, number))

    fun kotlin_when_callable_projected_continuation(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        val number = 2L
        val first = when (
            val number:
                ((text: String) -> Long)? = (
                /* Callable subject sees the outer number. */ continuationCallableSubject("A", number + 3L)
            )
        ) {
            null -> -1L
            else -> number("xy")
        }
        val second = when (
            val projected:
                MutableList<out Number> = (
                /* Projected subject uses the first result. */ continuationProjectedSubject("B", first + 3L)
            )
        ) {
            else -> projected.single().toLong()
        }
        val third = when (
            val projected:
                MutableList<*> = (
                /* Star-projected subject uses the second result. */ continuationProjectedSubject("C", second + 3L)
            )
        ) {
            else -> projected.size
        }
        return "$first:$second:$third:$number:$continuationTrace"
    }

    fun kotlin_map_translation(translationId: Long): String {
        val translation = godot.scripting.GodotObject.wrap(translationId).asTranslation()
        val rows = translation.messages.map { (key, value) ->
            (key as List<*>).joinToString("|") + "=>" + (value as List<*>).joinToString(",")
        }
        val result = rows.sorted().joinToString(";")
        return result
    }

    private var publicAccessorRaw = 10L
    private var publicAccessorTrace = ""
    private var publicAccessorThrows = false

    var debugPublicPropertyFixture: Long
        get() {
            val getterLocal = publicAccessorRaw + 5L
            if (publicAccessorThrows) throw IllegalStateException("public accessor fixture") // public accessor getter
            return getterLocal
        }
        set(value) {
            val setterLocal = value + 2L
            publicAccessorTrace += "s" // public accessor setter
            publicAccessorRaw = setterLocal
        }

    private var transferAccessorThrows = false
    private var transferAccessorTrace = ""

    private val transferAccessor: Long
        get() {
            val getterLocal = 31L
            transferAccessorTrace += "a" // accessor transfer entry
            if (transferAccessorThrows) {
                throw (
                    (/* accessor throw operand */ if (getterLocal == 31L) {
                        transferAccessorTrace += "t"
                        IllegalStateException("accessor fixture")
                    } else IllegalStateException("unexpected input"))
                )
            }
            return (
                (/* accessor return operand */ if (getterLocal == 31L) {
                    transferAccessorTrace += "g"
                    getterLocal + 2L
                } else 0L)
            )
        }

    fun kotlin_debug_accessor_transfers(throwing: Boolean): String {
        transferAccessorThrows = throwing
        transferAccessorTrace = ""
        val callerLocal = 7L
        val foreign = BreakStore().transferAccessor
        val result = try {
            transferAccessor // accessor transfer invocation
        } catch (_: IllegalStateException) {
            -1L
        }
        transferAccessorTrace += "r" // accessor transfer caller resumes
        return "$result:$callerLocal:$foreign:$transferAccessorTrace"
    }

    private val inlineAccessorFixture: Long
        get() {
            val getterLocal = 30L
            val total = getterLocal.let { outer ->
                val prepared = outer + 1L
                val nested = prepared.let { inner ->
                    val nestedLocal = inner + 2L
                    return@let (
                        (/* accessor inline continuation */ if (nestedLocal > 0L) nestedLocal + 1L else -1L)
                    )
                }
                nested + outer // accessor inline outer resumes
            }
            return total // accessor inline getter resumes
        }

    fun kotlin_debug_accessor_inline(): String {
        val callerLocal = 7L
        val foreign = BreakStore().inlineAccessorFixture
        val result = inlineAccessorFixture // accessor inline invocation
        return "$result:$callerLocal:$foreign" // accessor inline caller resumes
    }

    private var expressionGetterBase = 0L

    private val expressionGetterFixture: Long
        get() =
            if (expressionGetterBase > 0L) expressionGetterBase + 21L else 21L // expression getter operand

    private val expressionGetterInlineFixture: Long
        get() = expressionGetterBase * 2L // expression getter inline operand

    fun kotlin_debug_expression_getter(): String {
        val callerLocal = 7L
        expressionGetterBase = 8L
        val foreign = BreakStore().expressionGetterFixture
        val result = expressionGetterFixture // expression getter invocation
        val inlineResult = expressionGetterInlineFixture // expression getter inline invocation
        return "$result:$inlineResult:$callerLocal:$foreign" // expression getter caller resumes
    }

    private var expressionSetterRaw = 0L

    private var expressionSetterFixture: Long
        get() = expressionSetterRaw
        set(value) =
            writeExpressionSetterFixture(value) // expression setter operand

    private var expressionSetterInlineFixture: Long
        get() = expressionSetterRaw
        set(value) = writeExpressionSetterFixture(value) // expression setter inline operand

    private fun writeExpressionSetterFixture(value: Long) {
        expressionSetterRaw = expressionSetterRaw * 10L + value
    }

    fun kotlin_debug_expression_setter(): String {
        val callerLocal = 7L
        expressionSetterRaw = 0L
        val foreign = BreakStore()
        foreign.expressionSetterFixture = 4L
        expressionSetterFixture = 2L // expression setter invocation
        expressionSetterInlineFixture = 3L // expression setter inline invocation
        val foreignResult = foreign.expressionSetterFixture
        return "$expressionSetterRaw:$callerLocal:$foreignResult" // expression setter caller resumes
    }

    private var setterArgumentTrace = 0L

    private var expressionSetterArgument: Long
        get() = setterArgumentTrace
        set(assignedValue) =
            appendSetterArgument(assignedValue) // setter argument expression

    private var nullableSetterArgument: Long?
        get() = setterArgumentTrace
        set(newAmount) { // setter argument block entry
            val digit = newAmount ?: 9L
            appendSetterArgument(digit) // setter argument block body
        }

    private var unsupportedSetterArgument: List<Long>
        get() = emptyList()
        set(nonScalar) {
            appendSetterArgument(nonScalar.size.toLong()) // setter argument unsupported
        }

    private fun appendSetterArgument(digit: Long) {
        setterArgumentTrace = setterArgumentTrace * 10L + digit
    }

    fun kotlin_debug_setter_arguments(): String {
        val newAmount = 80L
        val foreign = BreakStore()
        foreign.expressionSetterArgument = 4L
        foreign.nullableSetterArgument = 5L
        expressionSetterArgument = 7L // setter argument expression invoke
        nullableSetterArgument = null // setter argument null invoke
        nullableSetterArgument = 6L // setter argument nullable invoke
        unsupportedSetterArgument = listOf(1L, 2L) // setter argument unsupported invoke
        val foreignResult = foreign.setterArgumentTrace
        return "$setterArgumentTrace:$newAmount:$foreignResult" // setter argument caller resumes
    }

    private var mathSetterCalls = 0L
    private var mathSetterTotal = 0L

    private var mathSetterVector2: godot.scripting.Vector2
        get() = godot.scripting.Vector2(1.25, -2.5)
        set(vector2Input) =
            recordMathSetter(vector2Input.x.toLong()) // math setter stop Vector2

    private var mathSetterVector2i: godot.scripting.Vector2i
        get() = godot.scripting.Vector2i(-21, 22)
        set(vector2iInput) =
            recordMathSetter(vector2iInput.x.toLong()) // math setter stop Vector2i

    private var mathSetterVector3: godot.scripting.Vector3
        get() = godot.scripting.Vector3(3.25, 4.5, 5.75)
        set(vector3Input) =
            recordMathSetter(vector3Input.x.toLong()) // math setter stop Vector3

    private var mathSetterVector3i: godot.scripting.Vector3i
        get() = godot.scripting.Vector3i(32, -33, 34)
        set(vector3iInput) =
            recordMathSetter(vector3iInput.y.toLong()) // math setter stop Vector3i

    private var mathSetterVector4: godot.scripting.Vector4
        get() = godot.scripting.Vector4(4.5, 5.75, 6.25, 7.5)
        set(vector4Input) =
            recordMathSetter(vector4Input.w.toLong()) // math setter stop Vector4

    private var mathSetterVector4i: godot.scripting.Vector4i
        get() = godot.scripting.Vector4i(44, 45, -46, 47)
        set(vector4iInput) =
            recordMathSetter(vector4iInput.z.toLong()) // math setter stop Vector4i

    private var mathSetterRect2: godot.scripting.Rect2
        get() = godot.scripting.Rect2(1.0, 2.0, 5.0, 6.0)
        set(rect2Input) =
            recordMathSetter(rect2Input.size.x.toLong()) // math setter stop Rect2

    private var mathSetterRect2i: godot.scripting.Rect2i
        get() = godot.scripting.Rect2i(-1, 3, 2, 4)
        set(rect2iInput) =
            recordMathSetter(rect2iInput.size.x.toLong()) // math setter stop Rect2i

    private var mathSetterColor: godot.scripting.Color?
        get() = null
        set(colorInput) {
            val blue = colorInput?.b ?: -0.5
            recordMathSetter((blue * 100.0).toLong()) // math setter stop Color
        }

    private var mathSetterQuaternion: godot.scripting.Quaternion
        get() = godot.scripting.Quaternion(1.0, 2.0, 3.0, 4.0)
        set(quaternionInput) =
            recordMathSetter(quaternionInput.w.toLong()) // math setter stop Quaternion

    private var mathSetterPlane: godot.scripting.Plane
        get() = godot.scripting.Plane(0.0, 1.0, 0.0, 3.0)
        set(planeInput) =
            recordMathSetter(planeInput.d.toLong()) // math setter stop Plane

    private var mathSetterAABB: godot.scripting.AABB
        get() = godot.scripting.AABB(1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
        set(aabbInput) =
            recordMathSetter(aabbInput.size.y.toLong()) // math setter stop AABB

    private var mathSetterTransform2D: godot.scripting.Transform2D
        get() = godot.scripting.Transform2D(1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
        set(transform2dInput) =
            recordMathSetter(transform2dInput.origin.x.toLong()) // math setter stop Transform2D

    private var mathSetterBasis: godot.scripting.Basis
        get() = godot.scripting.Basis(1.0, 2.0, 3.0, 2.0, 5.0, 6.0, 3.0, 6.0, 9.0)
        set(basisInput) =
            recordMathSetter(basisInput.z.z.toLong()) // math setter stop Basis

    private var mathSetterTransform3D: godot.scripting.Transform3D
        get() = godot.scripting.Transform3D(1.0, 2.0, 3.0, 2.0, 5.0, 6.0, 3.0, 6.0, 9.0, 10.0, 11.0, 12.0)
        set(transform3dInput) =
            recordMathSetter(transform3dInput.origin.z.toLong()) // math setter stop Transform3D

    private var mathSetterProjection: godot.scripting.Projection
        get() = godot.scripting.Projection(1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0)
        set(projectionInput) =
            recordMathSetter(projectionInput.w.w.toLong()) // math setter stop Projection

    private fun recordMathSetter(value: Long) {
        mathSetterCalls++
        mathSetterTotal += value
    }

    fun kotlin_debug_math_setter_arguments(): String {
        val vector2Input = 80L
        val foreign = BreakStore()
        foreign.mathSetterVector2 = godot.scripting.Vector2(20.0, 30.0)
        foreign.mathSetterColor = godot.scripting.Color(0.25, 0.0, 0.015625)
        mathSetterVector2 = godot.scripting.Vector2(1.25, -2.5) // math setter call Vector2
        mathSetterVector2i = godot.scripting.Vector2i(-21, 22) // math setter call Vector2i
        mathSetterVector3 = godot.scripting.Vector3(3.25, 4.5, 5.75) // math setter call Vector3
        mathSetterVector3i = godot.scripting.Vector3i(32, -33, 34) // math setter call Vector3i
        mathSetterVector4 = godot.scripting.Vector4(4.5, 5.75, 6.25, 7.5) // math setter call Vector4
        mathSetterVector4i = godot.scripting.Vector4i(44, 45, -46, 47) // math setter call Vector4i
        mathSetterRect2 = godot.scripting.Rect2(1.0, 2.0, 5.0, 6.0) // math setter call Rect2
        mathSetterRect2i = godot.scripting.Rect2i(-1, 3, 2, 4) // math setter call Rect2i
        mathSetterColor = null // math setter call nil
        mathSetterColor = godot.scripting.Color(0.25, 0.5, 0.75, 1.0) // math setter call Color
        mathSetterQuaternion = godot.scripting.Quaternion(1.0, 2.0, 3.0, 4.0) // math setter call Quaternion
        mathSetterPlane = godot.scripting.Plane(0.0, 1.0, 0.0, 3.0) // math setter call Plane
        mathSetterAABB = godot.scripting.AABB(1.0, 2.0, 3.0, 4.0, 5.0, 6.0) // math setter call AABB
        mathSetterTransform2D = godot.scripting.Transform2D(1.0, 2.0, 3.0, 4.0, 5.0, 6.0) // math setter call Transform2D
        mathSetterBasis = godot.scripting.Basis(1.0, 2.0, 3.0, 2.0, 5.0, 6.0, 3.0, 6.0, 9.0) // math setter call Basis
        mathSetterTransform3D = godot.scripting.Transform3D(1.0, 2.0, 3.0, 2.0, 5.0, 6.0, 3.0, 6.0, 9.0, 10.0, 11.0, 12.0) // math setter call Transform3D
        mathSetterProjection = godot.scripting.Projection(1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0) // math setter call Projection
        val foreignTotal = foreign.mathSetterTotal
        return "$mathSetterCalls:$mathSetterTotal:$vector2Input:$foreignTotal" // math setter caller resumes
    }

    private var setterNameTrace = ""
    private var setterPathTrace = ""
    private var setterRidTrace = ""

    private var namedSetterInput: godot.scripting.StringName
        get() = godot.scripting.StringName(setterNameTrace)
        set(nameInput) =
            writeSetterName(nameInput) // handle setter name stop

    private var pathSetterInput: godot.scripting.NodePath?
        get() = null
        set(pathInput) {
            val text = pathInput?.path ?: "nil"
            setterPathTrace += ":$text" // handle setter path stop
        }

    private var ridSetterInput: godot.scripting.RID
        get() = godot.scripting.RID(0L)
        set(ridInput) =
            writeSetterRid(ridInput) // handle setter rid stop

    private fun writeSetterName(value: godot.scripting.StringName) {
        setterNameTrace = value.text
    }

    private fun writeSetterRid(value: godot.scripting.RID) {
        setterRidTrace += ":${value.isValid}"
    }

    fun kotlin_debug_handle_setter_arguments(): String {
        val nameInput = "caller"
        val foreign = BreakStore()
        foreign.namedSetterInput = godot.scripting.StringName("foreign")
        foreign.pathSetterInput = godot.scripting.NodePath("/foreign")
        foreign.ridSetterInput = godot.scripting.RID(0L)
        namedSetterInput = godot.scripting.StringName("层级/read_only") // handle setter call name
        pathSetterInput = null // handle setter call nil
        pathSetterInput = godot.scripting.NodePath("/root/World:transform:origin") // handle setter call path
        val shape = godot.api.PhysicsServer2D.circleShapeCreate()
        check(shape.isValid)
        var radius = 0L
        var changed = 0L
        try {
            godot.api.PhysicsServer2D.shapeSetData(shape, 11.0)
            println("AUTHORED_CONDITIONS_RID_ALLOCATED ${shape.id}")
            ridSetterInput = shape // handle setter call live
            radius = (godot.api.PhysicsServer2D.shapeGetData(shape) as Number).toLong()
            godot.api.PhysicsServer2D.shapeSetData(shape, 13.0)
            changed = (godot.api.PhysicsServer2D.shapeGetData(shape) as Number).toLong()
        } finally {
            godot.api.PhysicsServer2D.freeRid(shape)
            println("AUTHORED_CONDITIONS_RID_RELEASED ${shape.id}")
        }
        ridSetterInput = godot.scripting.RID(0L) // handle setter call invalid
        val foreignName = foreign.setterNameTrace
        return "$setterNameTrace$setterPathTrace$setterRidTrace:$radius:$changed:$nameInput:$foreignName" // handle setter caller resumes
    }

    private var nodeSetterState = ""
    private var node2DSetterState = ""
    private var referenceSetterState = false

    private var borrowedNodeSetter: godot.scripting.Node?
        get() = null
        set(nodeInput) {
            nodeSetterState += ":before=${nodeInput?.isAlive == true}" // node setter before
            if (nodeInput?.isAlive == true) nodeInput.free()
            nodeSetterState += ":after=${nodeInput?.isAlive == true}" // node setter after
        }

    private var borrowedNode2DSetter: godot.scripting.Node2D?
        get() = null
        set(node2DInput) =
            readBorrowedNode2D(node2DInput) // node setter 2d

    private var refusedObjectSetter: godot.scripting.GodotObject?
        get() = null
        set(objectInput) {
            check(objectInput?.isAlive == true) // node setter object
        }

    private var refusedReferenceSetter: godot.api.LabelSettings?
        get() = null
        set(referenceInput) {
            referenceSetterState = referenceInput?.isAlive == true // node setter ref
        }

    private fun readBorrowedNode2D(node: godot.scripting.Node2D?) {
        node2DSetterState = node?.name ?: "nil"
    }

    fun kotlin_debug_node_setter_arguments(): String {
        val nodeInput = 73L
        val foreign = BreakStore()
        foreign.borrowedNodeSetter = null
        val node = godot.scripting.Godot.instantiate("Node")
        try {
            val id = node.instanceId
            println("AUTHORED_CONDITIONS_BORROWED_NODE ${id}")
            borrowedNodeSetter = node // node setter call node
            check(!node.isAlive)
            println("AUTHORED_CONDITIONS_FREED_NODE ${id}")
        } finally {
            if (node.isAlive) node.free()
        }
        borrowedNodeSetter = null // node setter call nil
        val node2D = godot.scripting.Godot.instantiate2D("Node2D")
        val nameAfterStop = try {
            node2D.name = "setter-child"
            println("AUTHORED_CONDITIONS_BORROWED_NODE ${node2D.instanceId}")
            borrowedNode2DSetter = node2D // node setter call 2d
            refusedObjectSetter = node2D // node setter call object
            node2D.name = "owner-still-live"
            node2D.name
        } finally {
            node2D.free()
            println("AUTHORED_CONDITIONS_FREED_NODE ${node2D.instanceId}")
        }
        val resource = godot.scripting.Godot.instantiateRef("LabelSettings", this)
        try {
            refusedReferenceSetter = godot.api.LabelSettings.wrap(resource.instanceId) // node setter call ref
            check(resource.isAlive)
        } finally {
            resource.release()
        }
        val allReleased = !node.isAlive && !node2D.isAlive && !resource.isAlive
        return "$nodeSetterState:$node2DSetterState:$nameAfterStop:$referenceSetterState:$allReleased:$nodeInput" // node setter caller
    }

    private var releaseSetterOriginal: (() -> Boolean)? = null
    private var soleSetterReleased = false
    private var retainedSetterName = ""

    private var soleReferenceSetter: godot.scripting.RefCounted?
        get() = null
        set(refInput) {
            check(refInput == null || refInput.referenceCount == 1L) // ref setter sole before
            if (refInput != null) check(refInput.release())
            check(refInput?.isAlive != true) // ref setter sole after
            soleSetterReleased = refInput != null
        }

    private var retainedResourceSetter: godot.api.Resource?
        get() = null
        set(resourceInput) {
            check(resourceInput != null && resourceInput.referenceCount == 2L) // ref setter retained before
            check(releaseSetterOriginal?.invoke() == false)
            releaseSetterOriginal = null
            check(resourceInput.referenceCount == 1L) // ref setter retained after
            resourceInput.resourceName = "survived-the-original-owner"
            retainedSetterName = resourceInput.resourceName
        }

    fun kotlin_debug_resource_setter_arguments(): String {
        val refInput = 83L
        val foreign = BreakStore()
        foreign.soleReferenceSetter = null
        soleReferenceSetter = null // ref setter call nil
        val sole = godot.scripting.Godot.instantiateRef("RefCounted", this)
        val soleId = sole.instanceId
        try {
            println("AUTHORED_CONDITIONS_REFERENCE_SOLE $soleId")
            soleReferenceSetter = sole // ref setter call sole
            check(!sole.isAlive && !sole.ownsReference)
            println("AUTHORED_CONDITIONS_REFERENCE_SOLE_DEAD $soleId")
        } finally {
            sole.release()
        }
        val original = godot.scripting.Godot.instantiateRef("Resource", this)
        val retained = original.retainFor(this)
        val retainedId = retained.instanceId
        var ownerWasReleased = false
        try {
            releaseSetterOriginal = original::release
            println("AUTHORED_CONDITIONS_REFERENCE_RETAINED $retainedId")
            retainedResourceSetter = godot.api.Resource.wrap(retainedId) // ref setter call retained
            check(!original.ownsReference && retained.ownsReference && retained.referenceCount == 1L)
            ownerWasReleased = !original.ownsReference
            check(godot.api.Resource.wrap(retainedId).resourceName == "survived-the-original-owner")
        } finally {
            releaseSetterOriginal = null
            original.release()
            retained.release()
        }
        val released = !sole.isAlive && !retained.isAlive
        check(released)
        println("AUTHORED_CONDITIONS_REFERENCE_RETAINED_DEAD $retainedId")
        return "$soleSetterReleased:$retainedSetterName:$ownerWasReleased:$released:$refInput" // ref setter caller
    }

    private var memberExtensionDigits = 0L

    private var Long.memberExtensionFixture: Long
        get() =
            readMemberExtension(this) // member extension getter
        set(newValue) =
            writeMemberExtension(this, newValue) // member extension setter

    private val String?.memberExtensionNullable: Long
        get() =
            readNullableMemberExtension(this) // member extension nullable

    private val godot.scripting.Node.memberExtensionObject: Long
        get() =
            name.length.toLong() // member extension forbidden object

    private fun readMemberExtension(receiver: Long): Long = memberExtensionDigits + receiver

    private fun writeMemberExtension(receiver: Long, value: Long) {
        memberExtensionDigits = receiver * 10L + value
    }

    private fun readNullableMemberExtension(receiver: String?): Long = receiver?.length?.toLong() ?: 11L

    private fun callMemberExtensionAsForeign(): Long {
        5L.memberExtensionFixture = 4L
        return 3L.memberExtensionFixture
    }

    fun kotlin_debug_member_extension_accessors(): String {
        val callerLocal = 81L
        val foreign = BreakStore()
        val foreignResult = foreign.callMemberExtensionAsForeign()
        5L.memberExtensionFixture = 7L // member extension set invoke
        val result = 3L.memberExtensionFixture // member extension get invoke
        val nullText: String? = null
        val nullResult = nullText.memberExtensionNullable // member extension null invoke
        val text: String? = "beta"
        val textResult = text.memberExtensionNullable // member extension text invoke
        val objectReceiver = godot.scripting.Godot.instantiate("Node")
        val objectResult = try {
            objectReceiver.name = "guard-node"
            objectReceiver.memberExtensionObject // member extension object invoke
        } finally {
            objectReceiver.free()
        }
        return "$result:$nullResult:$textResult:$foreignResult:$objectResult:$callerLocal" // member extension caller
    }

    private var declaredInlineGetterRaw = 23L
    private var declaredInlineGetterThrows = false

    private val declaredInlineGetterFixture: Long
        inline get() =
            readDeclaredInlineGetter() // declared inline getter operand

    private fun readDeclaredInlineGetter(): Long {
        if (declaredInlineGetterThrows) throw IllegalStateException("inline getter fixture")
        return declaredInlineGetterRaw
    }

    fun kotlin_debug_declared_inline_getter(throwing: Boolean): String {
        val callerLocal = 81L
        val foreign = BreakStore()
        foreign.declaredInlineGetterRaw = 19L
        val foreignResult = foreign.declaredInlineGetterFixture
        declaredInlineGetterThrows = throwing
        val result = try {
            declaredInlineGetterFixture // declared inline getter invoke
        } catch (_: IllegalStateException) {
            -1L
        } finally {
            declaredInlineGetterThrows = false
        }
        return "$result:$foreignResult:$callerLocal" // declared inline getter caller
    }

    private var declaredInlineSetterRaw = 7L
    private var declaredInlineSetterThrows = false
    private var inlineSetterObjectObserved = false

    private var declaredInlineSetterFixture: Long
        get() = declaredInlineSetterRaw
        inline set(assigned) =
            writeDeclaredInlineSetter(assigned) // declared inline setter operand

    private var unsupportedInlineSetterFixture: godot.scripting.Node?
        get() = null
        inline set(node) =
            observeUnsupportedInlineSetter(node) // declared inline setter forbidden object

    private fun writeDeclaredInlineSetter(assigned: Long) {
        if (declaredInlineSetterThrows) throw IllegalStateException("inline setter fixture")
        declaredInlineSetterRaw = assigned
    }

    private fun observeUnsupportedInlineSetter(node: godot.scripting.Node?) {
        inlineSetterObjectObserved = node?.isAlive == true
    }

    fun kotlin_debug_declared_inline_setter(throwing: Boolean): String {
        val assigned = 81L
        val foreign = BreakStore()
        foreign.declaredInlineSetterFixture = 19L
        val foreignResult = foreign.declaredInlineSetterFixture
        declaredInlineSetterRaw = 7L
        declaredInlineSetterThrows = throwing
        val caught = try {
            declaredInlineSetterFixture = 31L // declared inline setter invoke
            false
        } catch (_: IllegalStateException) {
            true
        } finally {
            declaredInlineSetterThrows = false
        }
        inlineSetterObjectObserved = false
        val objectReceiver = godot.scripting.Godot.instantiate("Node")
        val objectControl = try {
            unsupportedInlineSetterFixture = objectReceiver
            inlineSetterObjectObserved && objectReceiver.isAlive
        } finally {
            objectReceiver.free()
        }
        return "$declaredInlineSetterRaw:$foreignResult:$caught:$objectControl:$assigned" // declared inline setter caller
    }

    private var declaredInlineBlockRaw = 5L
    private var declaredInlineBlockThrows = false

    private var declaredInlineBlockFixture: Long
        inline get() {
            val getterLocal = declaredInlineBlockRaw + 1L
            if (declaredInlineBlockThrows) throw IllegalStateException("inline block getter fixture") // declared inline block getter
            return getterLocal
        }
        inline set(assigned) {
            val setterLocal = assigned + 2L
            if (declaredInlineBlockThrows) throw IllegalStateException("inline block setter fixture") // declared inline block setter
            declaredInlineBlockRaw = setterLocal
        }

    fun kotlin_debug_declared_inline_block(throwing: Boolean): String {
        val assigned = 81L
        val foreign = BreakStore()
        foreign.declaredInlineBlockFixture = 17L
        val foreignResult = foreign.declaredInlineBlockFixture
        declaredInlineBlockRaw = 5L
        declaredInlineBlockThrows = throwing
        try {
            declaredInlineBlockFixture = 31L // declared inline block assign
        } catch (_: IllegalStateException) {
            check(throwing)
        }
        val result = try {
            declaredInlineBlockFixture // declared inline block read
        } catch (_: IllegalStateException) {
            -1L
        } finally {
            declaredInlineBlockThrows = false
        }
        return "$result:$foreignResult:$declaredInlineBlockRaw:$assigned" // declared inline block caller
    }

    private var inlineMemberExtensionTrace = 0L

    private var Long.inlineMemberExtensionFixture: Long
        inline get() =
            readInlineMemberExtension(this) // inline member extension getter
        inline set(assigned) {
            val shifted = this * 10L
            inlineMemberExtensionTrace = shifted + assigned // inline member extension setter
        }

    private val String?.inlineMemberExtensionNullable: Long
        inline get() =
            readNullableMemberExtension(this) + 2L // inline member extension nullable

    private val godot.scripting.Node.inlineMemberExtensionObject: Long
        inline get() =
            name.length.toLong() // inline member extension forbidden object

    private fun readInlineMemberExtension(receiver: Long): Long = inlineMemberExtensionTrace + receiver

    private fun callInlineMemberExtensionAsForeign(): Long {
        5L.inlineMemberExtensionFixture = 17L
        return 3L.inlineMemberExtensionFixture
    }

    fun kotlin_debug_inline_member_extension_accessors(): String {
        val assigned = 93L
        val foreign = BreakStore()
        val foreignResult = foreign.callInlineMemberExtensionAsForeign()
        5L.inlineMemberExtensionFixture = 31L // inline member extension set invoke
        val result = 3L.inlineMemberExtensionFixture // inline member extension get invoke
        val nullText: String? = null
        val nullResult = nullText.inlineMemberExtensionNullable // inline member extension null invoke
        val text: String? = "beta"
        val textResult = text.inlineMemberExtensionNullable // inline member extension text invoke
        val objectReceiver = godot.scripting.Godot.instantiate("Node")
        val objectResult = try {
            objectReceiver.name = "guard-node"
            objectReceiver.inlineMemberExtensionObject
        } finally {
            objectReceiver.free()
        }
        return "$result:$nullResult:$textResult:$foreignResult:$objectResult:$assigned" // inline member extension caller
    }

    fun kotlin_debug_store_detached_callback(throwing: Boolean): String {
        val captured = 43L
        detachedDebugCallback = { value ->
            val callbackLocal = captured + value
            check(callbackLocal == 50L) // detached callback body
            if (throwing) throw IllegalStateException("detached callback fixture")
            callbackLocal
        }
        return "stored"
    }

    fun kotlin_debug_invoke_detached_callback(): String {
        val callerLocal = 73L
        val action = checkNotNull(detachedDebugCallback)
        val result = try {
            action(7L) // detached callback invoke
        } catch (_: IllegalStateException) {
            -1L
        }
        return "$result:$callerLocal" // detached callback resumes
    }

    fun kotlin_debug_clear_detached_callback(): String {
        detachedDebugCallback = null
        return "cleared"
    }

    fun kotlin_debug_store_multi_callback(throwing: Boolean): String {
        val captured = 40L
        detachedMultiCallback = { number, text, enabled ->
            val callbackTotal = captured + number + (text?.length?.toLong() ?: 9L) + if (enabled) 1L else 2L
            check(callbackTotal >= 50L) // detached multi body
            if (throwing) throw IllegalStateException("detached multi callback fixture")
            callbackTotal
        }
        return "stored-multi"
    }

    fun kotlin_debug_invoke_multi_callback(useText: Boolean): String {
        val number = 81L
        val text = "caller"
        val action = checkNotNull(detachedMultiCallback)
        val answer = try {
            action(7L, if (useText) "beta" else null, useText) // detached multi invoke
        } catch (_: IllegalStateException) {
            -1L
        }
        return "$answer:$number:$text" // detached multi resumes
    }

    fun kotlin_debug_clear_multi_callback(): String {
        detachedMultiCallback = null
        return "cleared-multi"
    }

    fun kotlin_debug_store_object_callback(throwing: Boolean): String {
        detachedObjectCallback = { value, node, resource ->
            val nodeAlias = node
            val resourceAlias = resource
            val unsafeAlias = listOf(node, resource)
            val callbackLocal = value + (if (node?.isAlive == true) 2L else 0L) +
                (if (resource?.isAlive == true) 3L else 0L)
            check(unsafeAlias.size == 2 && (resource == null || resource.referenceCount == 1L)) // detached object before
            node?.free()
            if (resource != null) check(resource.release())
            check(nodeAlias?.isAlive != true && resourceAlias?.isAlive != true) // detached object after
            if (throwing) throw IllegalStateException("detached object fixture")
            callbackLocal
        }
        return "stored-objects"
    }

    fun kotlin_debug_invoke_object_callback(useObjects: Boolean): String {
        val callerLocal = 73L
        val action = checkNotNull(detachedObjectCallback)
        val node = if (useObjects) godot.scripting.Godot.instantiate("Node") else null
        val resource = if (useObjects) godot.scripting.Godot.instantiateRef("RefCounted", this) else null
        try {
            println("AUTHORED_CONDITIONS_CALLBACK_NODE ${node?.instanceId ?: 0L}")
            println("AUTHORED_CONDITIONS_CALLBACK_RESOURCE ${resource?.instanceId ?: 0L}")
            val result = try {
                action(7L, node, resource) // detached object invoke
            } catch (_: IllegalStateException) {
                -1L
            }
            check(node?.isAlive != true && resource?.isAlive != true)
            return "$result:$callerLocal" // detached object resumes
        } finally {
            if (node?.isAlive == true) node.free()
            resource?.release()
        }
    }

    fun kotlin_debug_clear_object_callback(): String {
        detachedObjectCallback = null
        return "cleared-objects"
    }

    fun kotlin_debug_public_property_frame(throwing: Boolean): String {
        publicAccessorTrace = ""
        publicAccessorThrows = throwing
        val callerLocal = 7L
        val other = BreakStore()
        other.debugPublicPropertyFixture = 40L
        val elsewhere = other.debugPublicPropertyFixture
        debugPublicPropertyFixture = 20L // public accessor caller set
        val value = try {
            debugPublicPropertyFixture // public accessor caller get
        } catch (_: IllegalStateException) {
            -1L
        }
        publicAccessorTrace += "r" // public accessor caller resumes
        return "$value:$callerLocal:$elsewhere:$publicAccessorTrace"
    }

}

private class ContinuationMembership(private val limit: Int, private val effect: () -> Unit) {
    operator fun contains(value: Int): Boolean {
        effect()
        return value < limit
    }
}

private class ContinuationExtensionMembership(val limit: Int)

private class ContinuationRangeStart(val lower: Long, val effect: (String) -> Unit) {
    operator fun rangeTo(upper: Long): ContinuationCustomRange {
        effect("i")
        return ContinuationCustomRange(lower, upper, true, effect)
    }
}

private operator fun ContinuationRangeStart.rangeUntil(upper: Long): ContinuationCustomRange {
    effect("e")
    return ContinuationCustomRange(lower, upper, false, effect)
}

private class ContinuationCustomRange(private val lower: Long, private val upper: Long,
                                      private val closed: Boolean, private val effect: (String) -> Unit) {
    fun contains(value: Long): Boolean {
        effect(if (closed) "c" else "C")
        return value >= lower && (if (closed) value <= upper else value < upper)
    }
}

private class ContinuationPropertyValue(val value: Int, private val effect: (String) -> Unit) {
    operator fun plus(delta: Int): ContinuationPropertyValue {
        effect("p")
        return ContinuationPropertyValue(value + delta, effect)
    }

    operator fun inc(): ContinuationPropertyValue {
        effect("i")
        return ContinuationPropertyValue(value + 1, effect)
    }

    operator fun dec(): ContinuationPropertyValue {
        effect("d")
        return ContinuationPropertyValue(value - 1, effect)
    }
}

private class ContinuationPropertyHolder(private val effect: (String) -> Unit) {
    private var stored = ContinuationPropertyValue(10, effect)
    var observed: ContinuationPropertyValue
        get() {
            effect("g")
            return stored
        }
        set(value) {
            effect("s")
            stored = value
        }

    fun result(): Int = stored.value
}

private class ContinuationIndexedBoard(private val effect: (String) -> Unit) {
    private var stored = ContinuationPropertyValue(10, effect)

    operator fun get(row: Int, column: Int): ContinuationPropertyValue {
        check(row == 1 && column == 2)
        effect("g")
        return stored
    }

    operator fun set(row: Int, column: Int, value: ContinuationPropertyValue) {
        check(row == 1 && column == 2)
        effect("s")
        stored = value
    }

    fun result(): Int = stored.value
}

private class ContinuationDecision(private val value: Boolean, private val effect: () -> Unit) {
    operator fun not(): Boolean {
        effect()
        return !value
    }
}

private class ContinuationEqualitySubject(private val value: Int, private val onRead: () -> Unit) {
    override fun equals(other: Any?): Boolean {
        onRead()
        return other is ContinuationEqualitySubject && value == other.value
    }

    override fun hashCode(): Int = value
}

private class ContinuationIterable(private val count: Long, private val effect: (String) -> Unit) {
    operator fun iterator(): Iterator<Long> {
        effect("i")
        return object : Iterator<Long> {
            private var index = 0L

            override fun hasNext(): Boolean {
                effect("h")
                return index < count
            }

            override fun next(): Long {
                effect("n")
                return ++index
            }
        }
    }
}

private class ContinuationPair(private val effect: (String) -> Unit) {
    operator fun component1(): Int {
        effect("l")
        return 2
    }

    operator fun component2(): Int {
        effect("r")
        return 3
    }
}

private fun interface ContinuationSam {
    fun read(): Byte
}

private class BreakProbeException(private val onFormat: () -> Unit) : IllegalArgumentException("four") {
    override fun toString(): String {
        onFormat()
        return super.toString()
    }
}

private class ContinuationAssignmentBox(var value: Long, private val effect: (String) -> Unit) {
    operator fun minus(delta: Long): ContinuationAssignmentBox {
        effect("M")
        return ContinuationAssignmentBox(value - delta, effect)
    }

    operator fun plusAssign(delta: Long) {
        effect("A")
        value += delta
    }

    operator fun times(factor: Long): ContinuationAssignmentBox {
        effect("T")
        return ContinuationAssignmentBox(value * factor, effect)
    }
}

private class ContinuationInfixValue(val value: Long, val effect: (String) -> Unit) {
    infix fun combine(right: Long): Long {
        effect("m")
        return value + right
    }
}

private infix fun ContinuationInfixValue.`with offset`(right: Long): Long {
    effect("n")
    return value - right
}

private class ContinuationAssignmentTarget(private val effect: (String) -> Unit) {
    var value = 0L
        set(updated) {
            effect("p")
            field = updated
        }

    var indexed = 0L
        private set

    operator fun set(row: Long, column: Long, updated: Long) {
        effect("s")
        indexed = row * 100L + column * 10L + updated
    }
}

private class ContinuationDestructuredSource(private val effect: (String) -> Unit) {
    operator fun component1(): Long {
        effect("a")
        return 11L
    }

    operator fun component2(): Long {
        effect("x")
        return 19L
    }

    operator fun component3(): Long {
        effect("c")
        return 13L
    }
}

private class ContinuationLiveSetterBoard(private val effect: (String) -> Unit) {
    private var content = 20L
    operator fun get(i: Int): Long { effect("g"); return content + i }
    operator fun set(i: Int, value: Long) {
        effect("s")
        content = value - i
    }
    fun result(): Long = content
}

private class ContinuationLiveMutatingBoard(private val effect: (String) -> Unit) {
    private val slot = ContinuationLiveSlot(effect)
    operator fun get(i: Int): ContinuationLiveSlot { check(i == 0); effect("g"); return slot }
    fun result(): Long = slot.content
}
private class ContinuationLiveSlot(private val effect: (String) -> Unit) {
    var content = 40L
    operator fun plusAssign(value: Long) {
        effect("a")
        content += value
    }

}

private class ContinuationCompareOperand(private val value: Long, private val effect: (String) -> Unit) {
    operator fun compareTo(other: ContinuationCompareOperand): Int {
        effect("c")
        return value.compareTo(other.value)
    }

    override fun equals(other: Any?): Boolean {
        effect("e")
        return other is ContinuationCompareOperand && value == other.value
    }

    override fun hashCode(): Int = value.hashCode()
}

private class ContinuationPrefixOperand(val value: Long, private val effect: (String) -> Unit) {
    operator fun unaryMinus(): ContinuationPrefixOperand {
        effect("M")
        return ContinuationPrefixOperand(-value, effect)
    }

    operator fun unaryPlus(): ContinuationPrefixOperand {
        effect("P")
        return ContinuationPrefixOperand(value + 10L, effect)
    }

    operator fun not(): Boolean {
        effect("N")
        return value == 0L
    }
}

private class ContinuationMembershipBucket(private val maximum: Long, private val checked: () -> Unit) {
    operator fun contains(value: Long): Boolean {
        checked()
        return value <= maximum
    }
}

private class ContinuationGroupedBoard(private val effect: (String) -> Unit) {
    var stored = 10L
        private set

    operator fun get(row: Int, column: Int): Long {
        effect("g")
        return stored + row * 10L + column
    }

    operator fun set(row: Int, column: Int, value: Long) {
        check(row == 1 && column == 2)
        effect("s")
        stored = value
    }
}

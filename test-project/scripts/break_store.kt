@file:OptIn(ExperimentalUnsignedTypes::class)

// P5-25 — the target of `dev.py verify-debugger-break`: Godot's own debugger (the terminal debugger under `-d`)
// stops at a breakpoint on `kotlin_outer`'s declaration line, and a "step" from there stops at the next Kotlin
// method the engine calls — `kotlin_inner`, reached through a GDScript callable while `kotlin_outer` is still on the
// stack. Line numbers matter: the driver reads them from this file rather than hard-coding them.
package test.project

import godot.api.asControl
import godot.api.asResource
import godot.api.asTranslation
import godot.scripting.Callable
import godot.scripting.Export
import godot.scripting.GodotScript

private var detachedDebugCallback: ((Long) -> Long)? = null

private var detachedMultiCallback: ((Long, String?, Boolean) -> Long)? = null
private var detachedObjectCallback: ((Long, godot.scripting.Node?, godot.scripting.RefCounted?) -> Long)? = null
private var detachedWrapperCallback: ((Long, godot.api.Control?, godot.api.Resource?) -> Long)? = null

private var BreakStore.topLevelExtensionFixture: Long
    get() =
        readTopLevelExtensionFixture() // top-level extension getter
    set(newValue) =
        writeTopLevelExtensionFixture(newValue) // top-level extension setter

private var nullTopLevelExtensionWrite = 0L

private fun writeNullableTopLevelExtensionFixture(receiver: BreakStore?, value: Long) {
    if (receiver == null) nullTopLevelExtensionWrite = value
    else receiver.writeTopLevelExtensionFixture(value)
}

private var BreakStore?.nullableTopLevelExtensionFixture: Long
    get() =
        this?.readTopLevelExtensionFixture() ?: 19L // top-level extension nullable getter
    set(nullableValue) =
        writeNullableTopLevelExtensionFixture(this, nullableValue) // top-level extension nullable setter

private val Long.scalarTopLevelExtensionFixture: Long
    get() =
        this + 3L // top-level extension forbidden scalar

private var BreakStore?.inlineTopLevelFixture: Long
    inline get() =
        this?.readTopLevelExtensionFixture() ?: 19L // inline top-level getter
    inline set(value) {
        val scaled = value * 2L
        writeNullableTopLevelExtensionFixture(this, scaled) // inline top-level setter
    }

private val BreakStore.inlineTopLevelObject: BreakStore
    inline get() =
        this // inline top-level forbidden object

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

    fun kotlin_grouped_index_compound(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var observed = 1L
        val board = ContinuationGroupedBoard { continuationTrace += it }
        val cell = ContinuationMutableCell { continuationTrace += it }
        val mutableBoard = ContinuationMutableBoard(cell) { continuationTrace += it }
        fun target(mark: String): ContinuationGroupedBoard {
            observed += 4L
            continuationTrace += mark
            return board
        }
        fun mutableTarget(): ContinuationMutableBoard {
            observed += 4L
            continuationTrace += "i"
            return mutableBoard
        }
        fun index(mark: String, position: Int): Int {
            observed += 2L
            continuationTrace += mark
            return position
        }
        fun operand(mark: String, value: Long): Long {
            observed += 8L
            continuationTrace += mark
            return value
        }
        target("a")[index("r", 1), index("c", 2)] +=
            /* plus group */ (
                operand("v", 5L)
            )
        val added = board.stored
        target("b")[index("r", 1), index("c", 2)] -=
            /* minus group */ (operand("v", 4L))
        val subtracted = board.stored
        target("c")[index("r", 1), index("c", 2)] *=
            /* times group */ (operand("v", 2L))
        val multiplied = board.stored
        target("d")[index("r", 1), index("c", 2)] /=
            /* division group */ (operand("v", 2L))
        val divided = board.stored
        target("e")[index("r", 1), index("c", 2)] %=
            /* remainder group */ (operand("v", 5L))
        val remainder = board.stored
        mutableTarget()[index("r", 1), index("c", 2)] +=
            /* in-place group */ (operand("v", 3L))
        val explicit = target("x").get(1, 2).plus(
            /* explicit plus group */ (operand("w", 7L)),
        )
        return "$added:$subtracted:$multiplied:$divided:$remainder:${cell.stored}:$explicit:$observed:$continuationTrace"
    }

    fun kotlin_grouped_property_compound(mode: Long): String {
        continuationTrace = ""
        if (mode == 0L) return "disabled:"
        var observed = 1L
        val holder = ContinuationCompoundHolder { continuationTrace += it; observed += 2L }
        fun owner(mark: String): ContinuationCompoundHolder {
            continuationTrace += mark
            observed += 4L
            return holder
        }
        fun operand(mark: String, value: Long): Long {
            continuationTrace += mark
            observed += 8L
            return value
        }
        owner("a").value +=
            /* plus property group */ (
                operand("v", 5L)
            )
        owner("b").value -=
            /* minus property group */ (operand("v", 4L))
        owner("c").value *=
            /* times property group */ (operand("v", 2L))
        owner("d").value /=
            /* division property group */ (operand("v", 2L))
        owner("e").value %=
            /* remainder property group */ (operand("v", 5L))
        val nullable = owner("n").takeIf { mode == 1L }
        nullable?.value +=
            /* safe property group */ (operand("q", 7L))
        owner("i").cell +=
            /* in-place property group */ (operand("v", 3L))
        val explicit = owner("x").value.plus(
            /* explicit property call */ (operand("w", 9L))
        )
        return "${holder.stored}:${holder.cellStored}:$explicit:$observed:$continuationTrace"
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

    fun kotlin_grouped_elvis(mode: Long): String {
        continuationTrace = ""
        var observed = 1L
        fun subject(mark: String, text: String?): String? {
            observed += 2L
            continuationTrace += mark
            return text
        }
        fun fallback(mark: String, text: String): String {
            observed += 4L
            continuationTrace += mark
            return text
        }
        val first = subject("a", if (mode == 0L) "present-a" else null) ?:
            /* outer fallback group */ (
                fallback("b", "first")
            )
        val second = subject("c", if (mode == 0L) "present-c" else null) ?: (
            /* fallback after same-line opener */ fallback("d", "second")
        )
        val third = subject("e", if (mode == 0L) "present-e" else null) ?:
            /* conditional fallback group */ (
                if (mode == 1L) fallback("f", "third") else fallback("g", "alternate")
            )
        val fourth = subject("h", if (mode == 0L) "present-h" else null) ?:
            /* nested fallback group */ (
                subject("i", if (mode == 2L) "nested" else null) ?:
                    /* inner fallback group */ (fallback("j", "fourth"))
            )
        return "$first:$second:$third:$fourth:$observed:$continuationTrace"
    }

    fun kotlin_grouped_transfer(mode: Long): String {
        continuationTrace = ""
        var observed = 10L
        fun value(tag: String, result: String): String {
            continuationTrace += tag
            return result
        }
        try {
            if (mode == 1L) {
                observed += 1L
                return (
                    if (value("a", "yes") == "yes") "return" else "no" // direct return group
                )
            }
            val selected = run picked@{
                if (mode == 2L) {
                    observed += 2L
                    return@picked (
                        when (value("b", "yes")) { // labeled return group
                            "yes" -> value("c", "label")
                            else -> "no"
                        }
                    )
                }
                "default"
            }
            if (mode == 3L) {
                observed += 3L
                throw (
                    if (value("d", "yes") == "yes") // throw operand group
                        IllegalArgumentException("error")
                    else
                        IllegalArgumentException("no")
                )
            }
            return value("e", selected)
        } catch (failure: IllegalArgumentException) {
            return value("f", failure.message ?: "?")
        } finally {
            value("z", "")
        }
    }

    fun kotlin_grouped_transfer_trace(): String = continuationTrace

    fun kotlin_grouped_try_transfer(mode: Long): String {
        continuationTrace = ""
        var observed = 20L
        fun value(tag: String, result: String): String {
            continuationTrace += tag
            return result
        }
        try {
            if (mode == 1L) {
                observed += 1L
                return (
                    (/* grouped direct return try */ try {
                        throw IllegalArgumentException(value("a", "direct"))
                    } catch (failure: IllegalArgumentException) {
                        value("b", failure.message ?: "?")
                    } finally {
                        value("c", "")
                    })
                )
            }
            val selected = run picked@{
                if (mode == 2L) {
                    observed += 2L
                    return@picked (
                        (/* grouped labeled return try */ try {
                            value("d", "label")
                        } finally {
                            value("e", "")
                        })
                    )
                }
                "default"
            }
            if (mode == 3L) {
                observed += 3L
                throw (
                    (/* grouped throw try */ try {
                        IllegalArgumentException(value("f", "error"))
                    } finally {
                        value("g", "")
                    })
                )
            }
            if (mode == 4L) {
                observed += 4L
                return (
                    try { // ordinary try operand control
                        value("h", "plain")
                    } finally {
                        value("i", "")
                    }
                )
            }
            return value("x", selected)
        } catch (failure: IllegalArgumentException) {
            return value("y", failure.message ?: "?")
        } finally {
            value("z", "")
        }
    }

    fun kotlin_grouped_try_transfer_trace(): String = continuationTrace

    fun kotlin_conditional_assignment(mode: Long): String {
        continuationTrace = ""
        var observed = 30L
        var current = "prior"
        fun value(tag: String, result: String): String {
            continuationTrace += tag
            return result
        }
        if (mode == 1L) {
            observed += 1L
            val initialized = (
                (/* conditional initializer if */ if (mode == 1L) value("a", "first") else value("n", "never"))
            )
            return value("z", initialized)
        }
        if (mode == 2L) {
            observed += 2L
            val initialized: String =
                when (mode) { // conditional initializer when
                    2L -> value("b", "second")
                    else -> value("n", "never")
                }
            return value("z", initialized)
        }
        if (mode == 3L) {
            observed += 3L
            current = (
                (/* conditional assignment if */ if (mode == 3L) value("c", "third") else value("n", "never"))
            )
        }
        if (mode == 4L) {
            observed += 4L
            current = (
                (/* conditional assignment try */ try {
                    throw IllegalArgumentException(value("d", "fourth"))
                } catch (failure: IllegalArgumentException) {
                    value("e", failure.message ?: "?")
                } finally {
                    value("f", "")
                })
            )
        }
        if (mode == 5L) {
            observed += 5L
            current =
                value("g", "control") // conditional assignment control
        }
        return value("z", current)
    }

    fun kotlin_conditional_assignment_trace(): String = continuationTrace

    fun kotlin_conditional_arguments(mode: Long): String {
        continuationTrace = ""
        var observed = 50L
        fun value(tag: String, result: String): String {
            continuationTrace += tag
            return result
        }
        fun ordered(first: String, chosen: String): String {
            continuationTrace += "o"
            return "$first:$chosen"
        }
        fun many(vararg entries: String): String {
            continuationTrace += "m"
            return entries.joinToString(":")
        }
        if (mode == 1L) {
            observed += 1L
            return ordered(value("a", "head"),
                if (mode == 1L) value("b", "first") else value("n", "never") // positional conditional argument
            )
        }
        if (mode == 2L) {
            observed += 2L
            return ordered(value("c", "head"),
                chosen = ((/* named conditional argument */ when (mode) {
                    2L -> value("d", "second")
                    else -> value("n", "never")
                }))
            )
        }
        if (mode == 3L) {
            observed += 3L
            return many(value("e", "head"),
                (/* vararg conditional argument */ if (mode == 3L) value("f", "third") else value("n", "never"))
            )
        }
        if (mode == 4L) {
            observed += 4L
            return ordered(value("g", "head"),
                value("h", "control") // ordinary argument control
            )
        }
        return value("z", "untaken")
    }

    fun kotlin_conditional_arguments_trace(): String = continuationTrace

    fun kotlin_reordered_conditionals(mode: Long): String {
        continuationTrace = ""
        var observed = 60L
        fun value(tag: String, result: String): String {
            continuationTrace += tag
            return result
        }
        fun ordered(first: String, second: String, third: String): String {
            continuationTrace += "o"
            return "$first:$second:$third"
        }
        if (mode == 1L) {
            observed += 1L
            return ordered(third = value("a", "third"),
                second = ((/* reordered conditional if */ if (mode == 1L) value("b", "second") else value("n", "never"))),
                first = value("c", "first"))
        }
        if (mode == 2L) {
            observed += 2L
            return ordered(third = value("d", "third"),
                second = (
                    when (mode) { // reordered conditional when
                        2L -> value("e", "second")
                        else -> value("n", "never")
                    }
                ),
                first = value("f", "first"))
        }
        if (mode == 3L) {
            observed += 3L
            return ordered(third = value("g", "third"),
                second = (/* reordered conditional try */ try {
                    value("h", "second")
                } finally {
                    value("i", "")
                }),
                first = value("j", "first"))
        }
        if (mode == 4L) {
            observed += 4L
            return ordered(third = value("k", "third"),
                second = value("l", "second"), // reordered ordinary control
                first = value("m", "first"))
        }
        return value("z", "untaken")
    }

    fun kotlin_reordered_conditionals_trace(): String = continuationTrace

    fun kotlin_conditional_loops(mode: Long): Long {
        continuationTrace = ""
        var observed = 70L
        fun effect(tag: String, delta: Long) {
            continuationTrace += tag
            observed += delta
        }
        if (mode == 1L) {
            while (observed < 72L)
                if (observed == 70L) effect("a", 1L) else effect("b", 1L) // while conditional body
        }
        if (mode == 2L) {
            for (index in longArrayOf(1L, 2L))
                when (index) { // for conditional body
                    1L -> effect("c", 2L)
                    else -> effect("d", 3L)
                }
        }
        if (mode == 3L) {
            do
                if (observed == 70L) effect("e", 1L) else effect("f", 1L) // do conditional body
            while (observed < 72L)
        }
        if (mode == 4L) {
            while (observed < 72L) (
                effect("g", 1L) // grouped ordinary loop body control
            )
        }
        if (mode == 5L) {
            while (observed < 70L)
                if (mode == 5L) effect("n", 1L) else effect("x", 1L) // skipped conditional body
        }
        if (mode == 6L) {
            var untouched = 8L
            for (observed in longArrayOf(1L, 2L))
                when (observed) { // shadowed conditional body
                    1L -> {
                        untouched += 1L
                        effect("i", 0L)
                    }
                    else -> {
                        untouched += 2L
                        effect("j", 0L)
                    }
                }
            return untouched
        }
        if (mode == 7L) {
            val pairs = listOf(3L to "first", 5L to null)
            for ((mode, label) in pairs)
                when (label) { // destructured conditional body
                    "first" -> effect("k", mode)
                    else -> effect("l", mode)
                }
            effect(
                "m", // loop locals restored
                mode
            )
        }
        if (mode == 8L) {
            class Token(val value: Long)
            for (observed in listOf(Token(2L)))
                when (observed.value) { // opaque shadowed loop binding
                    2L -> effect("o", observed.value)
                    else -> effect("x", 0L)
                }
        }
        return observed
    }

    fun kotlin_conditional_loops_trace(): String = continuationTrace

    fun kotlin_conditional_arms(mode: Long): String {
        continuationTrace = ""
        var observed = 80L
        fun text(tag: String, result: String): String {
            continuationTrace += tag
            return result
        }
        fun matches(tag: String, result: Boolean): Boolean {
            continuationTrace += tag
            return result
        }
        if (mode == 1L) {
            observed += 1L
            return if (matches("a", true)) (
                (/* selected grouped when arm */ when (mode) {
                    1L -> text("b", "first")
                    else -> text("n", "unreachable")
                })
            ) else text("x", "wrong arm")
        }
        if (mode == 2L) {
            observed += 2L
            return when (text("c", "case")) {
                "case" -> (
                    (/* selected grouped if case */ if (matches("d", false)) text("n", "wrong") else text("e", "second"))
                )
                else -> text("x", "wrong arm")
            }
        }
        if (mode == 3L) {
            observed += 3L
            return if (matches("f", false)) text("x", "wrong arm") else (
                (/* selected grouped else when */ when (text("g", "case")) {
                    "case" -> text("h", "third")
                    else -> text("n", "unreachable")
                })
            )
        }
        if (mode == 4L) {
            observed += 4L
            return if (matches("i", true))
                if (matches("j", false)) text("n", "wrong") else text("k", "control") // plain nested if control
            else text("x", "wrong arm")
        }
        if (mode == 5L) {
            observed += 5L
            return if (matches("l", false)) (
                (/* untaken grouped when check */ when (mode) {
                    5L -> text("n", "wrong")
                    else -> text("x", "wrong arm")
                })
            ) else text("m", "skipped")
        }
        return text("z", "none")
    }

    fun kotlin_conditional_arms_trace(): String = continuationTrace

    fun kotlin_conditional_subjects(mode: Long): String {
        continuationTrace = ""
        var observed = 90L
        fun text(tag: String, result: String): String {
            continuationTrace += tag
            return result
        }
        fun test(tag: String, result: Boolean): Boolean {
            continuationTrace += tag
            return result
        }
        if (mode == 1L) {
            observed += 1L
            return when ((
                (/* when grouped if subject */ if (test("a", true)) text("b", "selected") else text("n", "wrong"))
            )) {
                "selected" -> text("c", "first")
                else -> text("n", "wrong")
            }
        }
        if (mode == 2L) {
            observed += 2L
            return when (
                (/* when grouped when subject */ when (text("d", "selected")) {
                    "selected" -> text("e", "value")
                    else -> text("n", "wrong")
                })
            ) {
                "value" -> text("f", "second")
                else -> text("n", "wrong")
            }
        }
        if (mode == 3L) {
            observed += 3L
            return when ((
                /* when grouped boolean subject */ test("g", false) && test("n", true)
            )) {
                false -> text("h", "short")
                true -> text("n", "wrong")
            }
        }
        if (mode == 4L) {
            observed += 4L
            return when (
                /* when ordinary subject control */ text("i", "control")
            ) {
                "control" -> text("j", "fourth")
                else -> text("n", "wrong")
            }
        }
        if (mode == 5L && test("k", false)) {
            return when ((
                (/* when untaken conditional subject */ if (test("n", true)) text("n", "wrong") else text("n", "wrong"))
            )) {
                else -> text("n", "wrong")
            }
        }
        return text("z", "none")
    }

    fun kotlin_conditional_subjects_trace(): String = continuationTrace

    fun kotlin_conditional_headers(mode: Long): String {
        continuationTrace = ""
        var observed = 100L
        fun text(tag: String, result: String): String {
            continuationTrace += tag
            return result
        }
        fun test(tag: String, result: Boolean): Boolean {
            continuationTrace += tag
            return result
        }
        if (mode == 1L) {
            observed += 1L
            return if ((
                (/* nested if header condition */ if (test("a", true)) test("b", true) else test("n", false))
            )) text("c", "first") else text("n", "wrong")
        }
        if (mode == 2L) {
            observed += 2L
            return when {
                (
                    (/* nested when label condition */ when (text("d", "selected")) {
                        "selected" -> test("e", true)
                        else -> test("n", false)
                    })
                ) -> text("f", "second")
                else -> text("n", "wrong")
            }
        }
        if (mode == 3L) {
            while ((
                (/* nested while header condition */ if (observed < 102L) test("g", true) else test("h", false))
            )) {
                observed += 1L
                continuationTrace += "i"
            }
            return text("j", "third")
        }
        if (mode == 4L) {
            observed += 4L
            return if (
                test("k", true) // ordinary header control
            ) text("l", "fourth") else text("n", "wrong")
        }
        if (mode == 5L) {
            return when {
                test("m", true) -> text("o", "skipped")
                (
                    (/* skipped nested header condition */ if (true) test("n", true) else test("n", false))
                ) -> text("n", "wrong")
                else -> text("n", "wrong")
            }
        }
        return text("z", "none")
    }

    fun kotlin_conditional_headers_trace(): String = continuationTrace

    fun kotlin_conditional_do_tails(mode: Long): String {
        continuationTrace = ""
        var observed = 110L
        fun effect(tag: String, change: Long) {
            continuationTrace += tag
            observed += change
        }
        fun test(tag: String, value: Boolean): Boolean {
            continuationTrace += tag
            return value
        }
        if (mode == 1L) {
            do
                if (observed == 110L) effect("a", 1L) else effect("b", 1L)
            while ((
                (/* grouped tail after if body */ if (observed < 112L) test("c", true) else test("d", false))
            ))
        }
        if (mode == 2L) {
            do
                when (observed) {
                    110L -> effect("e", 2L)
                    else -> effect("f", 2L)
                }
            while ((
                (/* grouped tail after when body */ when (observed) {
                    112L -> test("g", true)
                    else -> test("h", false)
                })
            ))
        }
        if (mode == 3L) {
            do {
                var gate = observed + 1L
                effect("i", 1L)
                gate += 2L
            } while ((
                (/* grouped tail with local control */ if (gate < 114L) test("j", true) else test("k", false))
            ))
        }
        if (mode == 4L) {
            do {
                effect("l", 1L)
                break
            } while ((
                (/* skipped tail after break */ if (observed == 111L) test("n", true) else test("n", false))
            ))
        }
        return observed.toString()
    }

    fun kotlin_conditional_do_tails_trace(): String = continuationTrace

    fun kotlin_conditional_for_sources(mode: Long): String {
        continuationTrace = ""
        var observed = 120L
        class Source(private val items: LongArray) {
            operator fun iterator(): Iterator<Long> {
                continuationTrace += "i"
                return object : Iterator<Long> {
                    var index = 0
                    override fun hasNext(): Boolean {
                        continuationTrace += "h"
                        return index < items.size
                    }
                    override fun next(): Long {
                        continuationTrace += "n"
                        return items[index++]
                    }
                }
            }
        }
        fun wrapped(tag: String, vararg values: Long): Source {
            continuationTrace += tag
            return Source(values)
        }
        fun array(tag: String, vararg values: Long): LongArray {
            continuationTrace += tag
            return values
        }
        fun guard(): Boolean {
            continuationTrace += "k"
            return false
        }
        if (mode == 1L) {
            for (entry in ((
                (/* grouped if iterable source */ if (mode == 1L) wrapped("a", 3L, 9L) else wrapped("n"))
            ))) {
                observed += entry
                continuationTrace += "b"
                break
            }
        }
        if (mode == 2L) {
            for (entry in (
                (/* grouped when iterable source */ when (mode) {
                    2L -> array("c", 4L, 5L)
                    else -> array("n")
                })
            )) {
                observed += entry
                continuationTrace += if (entry == 4L) "d" else "e"
            }
        }
        if (mode == 3L) {
            for (entry in
                array("f", 2L) // ordinary iterable source control
            ) {
                observed += entry
                continuationTrace += "g"
            }
        }
        if (mode == 4L && guard()) {
            for (entry in (
                (/* untaken grouped iterable source */ if (mode == 4L) array("n", 2L) else array("x"))
            )) {
                observed += entry
            }
        }
        return observed.toString()
    }

    fun kotlin_conditional_for_sources_trace(): String = continuationTrace

    fun kotlin_boolean_return_groups(mode: Long): Boolean {
        continuationTrace = ""
        var observed = 130L
        fun test(tag: String, value: Boolean): Boolean {
            continuationTrace += tag
            return value
        }
        if (mode == 1L) {
            observed += 1L
            return (
                (/* direct grouped and skipped */ test("a", false) && test("n", true))
            )
        }
        if (mode == 2L) {
            observed += 2L
            return ((
                (/* direct grouped and evaluated */ test("b", true) && test("c", true))
            ))
        }
        if (mode == 3L) {
            observed += 3L
            val result = run done@{
                return@done (
                    (/* labeled grouped or skipped */ test("d", true) || test("n", false))
                )
            }
            continuationTrace += "e"
            return result
        }
        if (mode == 4L) {
            observed += 4L
            val result = run done@{
                return@done ((
                    (/* labeled grouped or evaluated */ test("f", false) || test("g", true))
                ))
            }
            continuationTrace += "h"
            return result
        }
        if (mode == 5L) {
            observed += 5L
            return (
                test("i", true) // ordinary return control
            )
        }
        if (mode == 6L && test("j", false)) {
            return ((
                (/* unopened grouped return check */ test("n", true) || test("n", false))
            ))
        }
        return test("z", false)
    }

    fun kotlin_boolean_return_groups_trace(): String = continuationTrace

    fun kotlin_elvis_transfer_groups(mode: Long): String {
        continuationTrace = ""
        var observed = 140L
        fun text(tag: String, value: String): String {
            continuationTrace += tag
            return value
        }
        fun nullable(tag: String, value: String?): String? {
            continuationTrace += tag
            return value
        }
        fun issue(tag: String): IllegalArgumentException? {
            continuationTrace += tag
            return null
        }
        try {
            if (mode == 1L) {
                observed += 1L
                return (
                    (/* grouped return left present */ nullable("a", "left") ?: text("n", "wrong"))
                )
            }
            if (mode == 2L) {
                observed += 2L
                return ((
                    (/* grouped return fallback */ nullable("b", null) ?: text("c", "right"))
                ))
            }
            if (mode == 3L) {
                observed += 3L
                throw (
                    (/* grouped throw fallback */ issue("d") ?: IllegalArgumentException(text("e", "error")))
                )
            }
            if (mode == 4L) {
                observed += 4L
                val result = run done@{
                    return@done ((
                        (/* grouped labeled null choice */ nullable("h", "label") ?: text("n", "wrong"))
                    ))
                }
                return text("i", result)
            }
            if (mode == 5L) {
                observed += 5L
                throw (
                    IllegalArgumentException(text("j", "control")) // ordinary throw control
                )
            }
            if (mode == 6L && nullable("k", null) != null) {
                throw ((
                    (/* unvisited grouped null choice */ issue("n") ?: IllegalArgumentException("wrong"))
                ))
            }
            return text("z", "none")
        } catch (failure: IllegalArgumentException) {
            return text("f", failure.message ?: "?")
        } finally {
            continuationTrace += "g"
        }
    }

    fun kotlin_elvis_transfer_groups_trace(): String = continuationTrace

    fun kotlin_safe_transfer_groups(mode: Long): String? {
        continuationTrace = ""
        var observed = 150L
        class Node {
            fun next(tag: String, present: Boolean): Node? {
                continuationTrace += tag
                return if (present) this else null
            }
            fun label(tag: String): String {
                continuationTrace += tag
                return "ok"
            }
        }
        fun owner(tag: String, present: Boolean): Node? {
            continuationTrace += tag
            return if (present) Node() else null
        }
        fun text(tag: String, result: String): String {
            continuationTrace += tag
            return result
        }
        fun guard(): Boolean {
            continuationTrace += "k"
            return false
        }
        if (mode == 1L) {
            observed += 1L
            return (
                (/* grouped safe direct present */ owner("a", true)?.label("b"))
            )
        }
        if (mode == 2L) {
            observed += 2L
            return ((
                (/* grouped safe direct null */ owner("c", false)?.label("n"))
            ))
        }
        if (mode == 3L) {
            observed += 3L
            return (
                (/* grouped safe chain present */ owner("d", true)?.next("e", true)?.label("f"))
            )
        }
        if (mode == 4L) {
            observed += 4L
            val result = run done@{
                return@done ((
                    (/* grouped safe labeled null */ owner("g", true)?.next("h", false)?.label("n"))
                ))
            }
            return result ?: text("i", "fallback")
        }
        if (mode == 5L) {
            observed += 5L
            return (
                text("j", "control") // ordinary safe transfer control
            )
        }
        if (mode == 6L && guard()) {
            return (
                (/* unopened safe transfer check */ owner("n", true)?.label("n"))
            )
        }
        return text("z", "none")
    }

    fun kotlin_safe_transfer_groups_trace(): String = continuationTrace

    fun kotlin_safe_values(mode: Long): String? {
        continuationTrace = ""
        var observed = 160L
        var current: String? = "original"
        class Receiver {
            fun next(tag: String, present: Boolean): Receiver? {
                continuationTrace += tag
                return if (present) this else null
            }
            fun label(tag: String): String {
                continuationTrace += tag
                return "present"
            }
        }
        fun owner(tag: String, present: Boolean): Receiver? {
            continuationTrace += tag
            return if (present) Receiver() else null
        }
        fun value(tag: String, result: String): String {
            continuationTrace += tag
            return result
        }
        fun collect(first: String, selected: String?, last: String): String {
            continuationTrace += "!"
            return selected ?: first + last
        }
        if (mode == 1L) {
            observed += 1L
            val initial = (
                (/* safe value initializer */ owner("a", true)?.next("b", true)?.label("c"))
            )
            return initial
        }
        if (mode == 2L) {
            observed += 2L
            current = (
                (/* safe value assignment */ owner("d", false)?.label("n"))
            )
            return current
        }
        if (mode == 3L) {
            observed += 3L
            return collect(value("e", "first"),
                (/* safe value positional */ owner("f", true)?.label("g")),
                value("h", "last"))
        }
        if (mode == 4L) {
            observed += 4L
            return collect(last = value("i", "last"),
                selected = (/* safe value reordered */ owner("j", true)?.next("k", false)?.label("n")),
                first = value("l", "first"))
        }
        if (mode == 5L) {
            observed += 5L
            current =
                value("m", "control") // safe value original control
        }
        if (mode == 6L && value("o", "skipped").isEmpty()) {
            current = (
                (/* safe value skipped */ owner("n", true)?.label("n"))
            )
        }
        return current
    }

    fun kotlin_safe_values_trace(): String = continuationTrace

    fun kotlin_elvis_argument_groups(mode: Long): String {
        continuationTrace = ""
        var observed = 160L
        class Node {
            fun label(tag: String): String {
                continuationTrace += tag
                return "wrong"
            }
        }
        fun owner(tag: String): Node? {
            continuationTrace += tag
            return null
        }
        fun nullable(tag: String, value: String?): String? {
            continuationTrace += tag
            return value
        }
        fun text(tag: String, value: String): String {
            continuationTrace += tag
            return value
        }
        fun ordered(first: String, selected: String): String {
            continuationTrace += "o"
            return "$first:$selected"
        }
        fun many(vararg entries: String): String {
            continuationTrace += "m"
            return entries.joinToString(":")
        }
        fun guard(): Boolean {
            continuationTrace += "q"
            return false
        }
        if (mode == 1L) {
            observed += 1L
            return ordered(text("a", "head"),
                (/* grouped Elvis positional argument */ nullable("b", "ok") ?: text("n", "wrong"))
            )
        }
        if (mode == 2L) {
            observed += 2L
            return ordered(
                selected = (/* grouped Elvis reordered argument */ owner("c")?.label("n") ?: text("d", "fallback")),
                first = text("e", "head")
            )
        }
        if (mode == 3L) {
            observed += 3L
            return many(text("f", "head"),
                (/* grouped Elvis variadic argument */ nullable("g", null) ?: text("h", "tail"))
            )
        }
        if (mode == 4L) {
            observed += 4L
            val selected = (
                (/* grouped Elvis local initializer */ nullable("i", "saved") ?: text("n", "wrong"))
            )
            return text("j", selected)
        }
        if (mode == 5L) {
            observed += 5L
            return ordered(text("k", "head"),
                text("l", "control") // ordinary argument continuation control
            )
        }
        if (mode == 6L && guard()) {
            return many(
                (/* unopened Elvis variadic argument */ nullable("n", null) ?: text("n", "wrong"))
            )
        }
        return text("z", "none")
    }

    fun kotlin_elvis_argument_groups_trace(): String = continuationTrace

    fun kotlin_null_control_operands(mode: Long): String {
        continuationTrace = ""
        var observed = 170L
        class Node {
            fun label(tag: String): String {
                continuationTrace += tag
                return "selected"
            }
        }
        fun owner(tag: String, present: Boolean): Node? {
            continuationTrace += tag
            return if (present) Node() else null
        }
        fun nullable(tag: String): String? {
            continuationTrace += tag
            return null
        }
        fun nullableArray(tag: String): LongArray? {
            continuationTrace += tag
            return null
        }
        fun text(tag: String, value: String): String {
            continuationTrace += tag
            return value
        }
        fun items(tag: String): LongArray {
            continuationTrace += tag
            return longArrayOf(4L, 6L)
        }
        fun guard(): Boolean {
            continuationTrace += "q"
            return false
        }
        if (mode == 1L) {
            observed += 1L
            return when ((
                (/* grouped Elvis safe subject */ owner("a", true)?.label("b") ?: text("n", "wrong"))
            )) {
                "selected" -> text("c", "first")
                else -> text("n", "wrong")
            }
        }
        if (mode == 2L) {
            observed += 2L
            return when ((
                (/* grouped Elvis fallback subject */ nullable("d") ?: text("e", "value"))
            )) {
                "value" -> text("f", "second")
                else -> text("n", "wrong")
            }
        }
        if (mode == 3L) {
            observed += 3L
            for (entry in ((
                (/* grouped Elvis iterable operand */ nullableArray("g") ?: items("h"))
            ))) {
                observed += entry
                continuationTrace += if (entry == 4L) "i" else "j"
            }
            return observed.toString()
        }
        if (mode == 4L) {
            observed += 4L
            return when ((
                (/* grouped safe null subject */ owner("k", false)?.label("n"))
            )) {
                null -> text("l", "fourth")
                else -> text("n", "wrong")
            }
        }
        if (mode == 5L) {
            observed += 5L
            return when (
                text("m", "control") // ordinary operand control
            ) {
                "control" -> text("o", "fifth")
                else -> text("n", "wrong")
            }
        }
        if (mode == 6L && guard()) {
            return when ((
                (/* unopened grouped control operand */ nullable("n") ?: text("n", "wrong"))
            )) {
                else -> text("n", "wrong")
            }
        }
        return text("z", "none")
    }

    fun kotlin_null_control_operands_trace(): String = continuationTrace

    fun kotlin_null_boolean_headers(mode: Long): String {
        continuationTrace = ""
        var observed = 180L
        class Node {
            fun enabled(tag: String): Boolean {
                continuationTrace += tag
                return true
            }
        }
        fun owner(tag: String): Node? {
            continuationTrace += tag
            return Node()
        }
        fun optional(tag: String, value: Boolean?): Boolean? {
            continuationTrace += tag
            return value
        }
        fun test(tag: String, value: Boolean): Boolean {
            continuationTrace += tag
            return value
        }
        fun text(tag: String, result: String): String {
            continuationTrace += tag
            return result
        }
        if (mode == 1L) {
            observed += 1L
            return if ((
                (/* null choice if header */ owner("a")?.enabled("b") ?: test("n", false))
            )) text("c", "first") else text("n", "wrong")
        }
        if (mode == 2L) {
            observed += 2L
            return when {
                (
                    (/* null choice when guard */ optional("d", null) ?: test("e", true))
                ) -> text("f", "second")
                else -> text("n", "wrong")
            }
        }
        if (mode == 3L) {
            while ((
                (/* null choice while header */ optional("g", if (observed >= 182L) false else null) ?: test("h", true))
            )) {
                observed += 1L
                continuationTrace += "i"
            }
            return text("j", observed.toString())
        }
        if (mode == 4L) {
            observed += 4L
            return if (
                test("k", true) // ordinary null header control
            ) text("l", "control") else text("n", "wrong")
        }
        if (mode == 5L) {
            return when {
                test("m", true) -> text("o", "skipped")
                (
                    (/* unopened null choice guard */ optional("n", null) ?: test("n", true))
                ) -> text("n", "wrong")
                else -> text("n", "wrong")
            }
        }
        return text("z", "none")
    }

    fun kotlin_null_boolean_headers_trace(): String = continuationTrace

    fun kotlin_raw_short_template_operands(enabled: Boolean): String {
        if (!enabled) return "disabled"
        val first = "alpha"
        val second = 37L
        val suffix = "suffix"
        val joined = """
            |short-first=$first
            |short-second=$second:${suffix}
        """.trimMargin()
        val compact = "same:$suffix" // compact short interpolation control
        return "${joined.replace('\n', '|')}:$compact"
    }

    fun kotlin_raw_line_template_operands(enabled: Boolean): String {
        continuationTrace = ""
        var observed = 1L
        fun text(mark: String, value: String): String {
            continuationTrace += mark
            observed += 2L
            return value
        }
        if (!enabled) return "disabled"
        val joined = """
            |first=${text("a", "alpha") /* raw first line interpolation */}
            |second=${(/* raw grouped line interpolation */ text("b", "beta"))}
            |branch=${(/* raw structured line interpolation */ if (text("c", "yes") == "yes") text("d", "chosen") else text("n", "wrong"))}
        """.trimMargin()
        val compact = "same:${text("e", "control")}" // ordinary compact interpolation control
        return "${joined.replace('\n', '|')}:$compact:$observed:$continuationTrace"
    }

    fun kotlin_structured_template_operands(mode: Long): String {
        continuationTrace = ""
        var observed = 180L
        class Node {
            fun label(tag: String): String {
                continuationTrace += tag
                return "chosen"
            }
        }
        fun owner(tag: String): Node? {
            continuationTrace += tag
            observed += 1L
            return Node()
        }
        fun nullable(tag: String): String? {
            continuationTrace += tag
            return null
        }
        fun text(tag: String, value: String): String {
            continuationTrace += tag
            return value
        }
        fun test(tag: String, value: Boolean): Boolean {
            continuationTrace += tag
            return value
        }
        if (mode == 1L) {
            observed += 1L
            return "first:${
                (/* grouped conditional interpolation */ if (test("a", true)) text("b", "value") else text("n", "wrong"))
            }"
        }
        if (mode == 2L) {
            observed += 2L
            return "second:${
                (/* grouped Elvis interpolation */ nullable("c") ?: text("d", "fallback"))
            }"
        }
        if (mode == 3L) {
            observed += 3L
            return """raw:${
                (/* first raw safe interpolation */ owner("e")?.label("f") ?: text("n", "wrong"))
            }:${
                (/* second raw conditional interpolation */ when (text("g", "selected")) {
                    "selected" -> text("h", "second")
                    else -> text("n", "wrong")
                })
            }"""
        }
        if (mode == 4L) {
            observed += 4L
            return "ordinary:${
                text("i", "control") // ordinary interpolation control
            }"
        }
        if (mode == 5L && test("j", false)) {
            return "skip:${
                (/* unopened interpolation */ nullable("n") ?: text("n", "wrong"))
            }"
        }
        if (mode == 6L) {
            observed += 6L
            return "comment:${ // interpolation entry trivia
                /* gap before first operand */
                text("k", "value") // trivia interpolation operand
            }"
        }
        if (mode == 7L) {
            observed += 7L
            return """raw:${
                (
                    text("l", "group") // grouped ordinary interpolation operand
                )
            }:${ /* another interpolation entry */
                text("m", "next") // raw interpolation after entry trivia
            }"""
        }
        if (mode == 8L) {
            observed += 8L
            return "scalar:${
                // trivia before a read of an authored local
                observed // local interpolation operand
            }"
        }
        if (mode == 9L) {
            observed += 9L
            val description = "class:${ // class literal entry trivia
                String::class // authored static class interpolation
            }"
            return text("s", if (description.endsWith("String")) "class:static" else description)
        }
        if (mode == 10L) {
            observed += 10L
            val description = """class:${
                (
                    text("t", "dynamic")::class // authored dynamic class interpolation
                )
            }"""
            return text("u", if (description.endsWith("String")) "class:dynamic" else description)
        }
        if (mode == 11L && test("v", false)) {
            return "class:${
                text("n", "wrong")::class // unopened class interpolation
            }"
        }
        if (mode == 12L) {
            observed += 12L
            return "values:${text("w", "start")}${ // singleton entry trivia
                DebugTemplateSingleton // authored singleton interpolation
            }:${
                kotlin.Unit // authored qualified Unit interpolation
            }"
        }
        if (mode == 13L) {
            observed += 13L
            return """enum:${
                (
                    DebugTemplateChoice.READY // authored enum interpolation
                )
            }: ${text("x", "end")}"""
        }
        if (mode == 14L && test("y", false)) {
            return "enum:${
                DebugTemplateChoice.READY // unopened enum interpolation
            }"
        }
        return text("z", "none")
    }

    fun kotlin_structured_template_operands_trace(): String = continuationTrace

    fun kotlin_mixed_template_concat(mode: Long): String {
        continuationTrace = ""
        val observed = 207L + mode
        fun text(tag: String, value: String): String {
            continuationTrace += tag
            return value
        }
        if (mode == 1L) {
            return "lhs:${text("a", "left")}" +
                text("b", ":right") // mixed concat after template
        }
        if (mode == 2L) {
            return text("c", "lhs:left") +
                ":${text("d", "right")}" // mixed concat before template
        }
        if (mode == 3L) {
            return "lhs:${text("e", "left")}" +
                ":${text("f", "right")}" // mixed concat template control
        }
        if (mode == 4L)
            return text("g", "ordinary") + text("h", ":control") // mixed concat ordinary control
        if (mode == 5L) {
            return "lhs:${text("i", "left")}" +
                ":right" // mixed concat trailing literal
        }
        if (mode == 6L) {
            return "lhs:left" +
                ":${text("j", "right")}" // mixed concat leading literal
        }
        if (mode == 7L) {
            return ("lhs:${text("k", "left")}") +
                ":${text("l", "right")}" // mixed concat grouped left
        }
        if (mode == 8L) {
            return "lhs:${text("m", "left")}" +
                (":${text("n", "right")}") // mixed concat grouped right
        }
        return ("lhs:${text("o", "left")}" + ":${text("p", "middle")}") +
            ":${text("q", "right")}" // mixed concat grouped chain
    }

    fun kotlin_mixed_template_concat_trace(): String = continuationTrace

    fun kotlin_structured_index_operands(mode: Long): String {
        continuationTrace = ""
        var observed = 190L
        class Target {
            var stored = 10L
            operator fun get(row: Long, column: Long): Long {
                continuationTrace += "g"
                return stored + row * 10L + column
            }
            operator fun set(row: Long, column: Long, value: Long) {
                continuationTrace += "s"
                stored = value + row * 10L + column
            }
        }
        val target = Target()
        fun owner(tag: String): Target {
            continuationTrace += tag
            return target
        }
        fun step(tag: String, value: Long): Long {
            continuationTrace += tag
            observed += 1L
            return value
        }
        fun optional(tag: String, value: Long?): Long? {
            continuationTrace += tag
            observed += 1L
            return value
        }
        fun guard(): Boolean {
            continuationTrace += "r"
            return false
        }
        if (mode == 1L) {
            return owner("a")[
                (/* read structured row opener */
                    if (mode == 1L) step("b", 2L) else step("n", 0L) // read structured row inner
                ),
                (/* read structured column opener */
                    optional("c", null) ?: step("d", 3L) // read structured column inner
                )
            ].toString()
        }
        if (mode == 2L) {
            owner("e")[
                (/* write structured row opener */
                    when (mode) { // write structured row inner
                        2L -> step("f", 1L)
                        else -> step("n", 0L)
                    }
                ),
                (/* write structured column opener */
                    optional("h", 4L) ?: step("n", 0L) // write structured column inner
                )
            ] = step("i", 20L)
        }
        if (mode == 3L) {
            owner("j")[
                (/* update structured row opener */
                    optional("k", 1L) ?: step("n", 0L) // update structured row inner
                ),
                (/* update structured column opener */
                    if (mode == 3L) step("l", 2L) else step("n", 0L) // update structured column inner
                )
            ] += step("m", 5L)
        }
        if (mode == 4L) {
            return owner("o").get(
                (/* explicit structured call opener */
                    if (mode == 4L) step("p", 1L) else step("n", 0L) // explicit structured call inner
                ), step("q", 1L)
            ).toString()
        }
        if (mode == 5L && guard()) {
            return owner("n")[
                (/* untaken structured index opener */
                    optional("n", null) ?: step("n", 2L)
                ), 3L
            ].toString()
        }
        return target.stored.toString()
    }

    fun kotlin_structured_index_operands_trace(): String = continuationTrace

    fun kotlin_structured_index_updates(mode: Long): String {
        continuationTrace = ""
        var observed = 200L
        class Target {
            var stored = 10L
            operator fun get(row: Long, column: Long): Long {
                continuationTrace += "g"
                return stored + row + column
            }
            operator fun set(row: Long, column: Long, value: Long) {
                continuationTrace += "s"
                stored = value - row - column
            }
        }
        class Cell(var value: Long) {
            operator fun plusAssign(amount: Long) {
                continuationTrace += "p"
                value += amount
            }
        }
        class InPlace {
            val cell = Cell(10L)
            operator fun get(row: Long, column: Long): Cell {
                continuationTrace += if (row + column == 3L) "g" else "x"
                return cell
            }
            operator fun set(row: Long, column: Long, value: Cell) {
                continuationTrace += "unexpected:$row:$column:${value.value}"
            }
        }
        val target = Target()
        val inPlace = InPlace()
        fun owner(tag: String): Target {
            continuationTrace += tag
            return target
        }
        fun inplaceOwner(tag: String): InPlace {
            continuationTrace += tag
            return inPlace
        }
        fun step(tag: String, value: Long): Long {
            continuationTrace += tag
            observed += 1L
            return value
        }
        fun optional(tag: String, value: Long?): Long? {
            continuationTrace += tag
            observed += 1L
            return value
        }
        if (mode == 1L) {
            ((owner("a")[step("b", 1L), step("c", 2L)])) +=
                (/* structured compound plus opener */
                    optional("d", null) ?: step("e", 7L) // structured compound plus inner
                )
        }
        if (mode == 2L) {
            ((owner("f")[step("h", 1L), step("i", 2L)])) -=
                (/* structured compound minus opener */
                    when (mode) { // structured compound minus inner
                        2L -> step("j", 3L)
                        else -> step("x", 0L)
                    }
                )
        }
        if (mode == 3L) {
            ((inplaceOwner("k")[step("l", 1L), step("m", 2L)])) +=
                (/* structured in-place opener */
                    optional("n", 5L) ?: step("x", 0L) // structured in-place inner
                )
            return inPlace.cell.value.toString()
        }
        if (mode == 4L) {
            try {
                ((owner("q")[step("r", 1L), step("t", 2L)])) +=
                    (/* structured throwing RHS opener */
                        if (mode == 4L) throw IllegalStateException("expected") else step("x", 0L) // structured throwing RHS inner
                    )
            } catch (_: IllegalStateException) {
                continuationTrace += "v"
            }
        }
        if (mode == 5L) {
            val value = owner("w").get(step("y", 1L), step("z", 2L)) +
                (/* explicit structured arithmetic opener */
                    if (mode == 5L) step("u", 4L) else step("x", 0L) // explicit structured arithmetic inner
                )
            return value.toString()
        }
        return target.stored.toString()
    }

    fun kotlin_structured_index_updates_trace(): String = continuationTrace

    fun kotlin_structured_operator_operands(mode: Long): String {
        continuationTrace = ""
        var observed = 210L
        fun step(mark: String, value: Long): Long {
            continuationTrace += mark
            observed += 1L
            return value
        }
        fun optional(mark: String, value: Long?): Long? {
            continuationTrace += mark
            observed += 1L
            return value
        }
        class Point(val value: Long) {
            operator fun compareTo(right: Point): Int {
                continuationTrace += "c"
                return value.compareTo(right.value)
            }
            operator fun rangeTo(right: Long): LongRange {
                continuationTrace += "r"
                return value..right
            }
            operator fun contains(left: Long): Boolean {
                continuationTrace += "m"
                return left <= value
            }
        }
        fun point(mark: String, value: Long): Point = Point(step(mark, value))
        if (mode == 1L) {
            val result = step("a", 1L) <=
                (/* structured numeric comparison opener */
                    if (mode == 1L) step("b", 2L) else step("x", 0L) // structured numeric comparison inner
                )
            return result.toString()
        }
        if (mode == 2L) {
            val result = point("d", 1L) <
                (/* structured custom comparison opener */
                    when (mode) { // structured custom comparison inner
                        2L -> point("e", 2L)
                        else -> point("x", 0L)
                    }
                )
            return result.toString()
        }
        if (mode == 3L) {
            val result = (point("f", 2L) ..
                (/* structured custom range opener */
                    optional("g", null) ?: step("h", 5L) // structured custom range inner
                )).last
            return result.toString()
        }
        if (mode == 4L) {
            val result = mode == 4L && (step("i", 2L) !in
                (/* structured membership opener */
                    if (mode == 4L) point("j", 5L) else point("x", 1L) // structured membership inner
                ))
            return result.toString()
        }
        if (mode == 5L) {
            val result = mode == 0L && (step("x", 2L) in
                (/* skipped structured membership opener */
                    if (mode == 5L) point("x", 5L) else point("x", 1L)
                ))
            return result.toString()
        }
        if (mode == 6L) {
            val result = point("k", 5L).compareTo(
                (/* explicit structured comparison opener */
                    if (mode == 6L) point("l", 2L) else point("x", 1L) // explicit structured comparison inner
                )
            )
            return result.toString()
        }
        return observed.toString()
    }

    fun kotlin_structured_operator_operands_trace(): String = continuationTrace

    fun kotlin_structured_spreads(mode: Long): String {
        continuationTrace = ""
        var observed = 220L
        fun step(mark: String, value: Long): Long {
            continuationTrace += mark
            observed += 1L
            return value
        }
        fun array(mark: String, value: Long): LongArray = longArrayOf(step(mark, value))
        fun optionalArray(mark: String): LongArray? {
            step(mark, 0L)
            return null
        }
        fun total(first: Long, vararg rest: Long): Long {
            continuationTrace += "t"
            return first * 100L + rest.fold(0L) { sum, value -> sum * 10L + value }
        }
        if (mode == 1L) {
            val result = total(step("a", 1L), step("b", 2L),
                /* split array spread star */ *(
                    if (mode == 1L) array("c", 3L) else array("x", 9L) // conditional spread inner
                ), step("d", 4L))
            return result.toString()
        }
        if (mode == 2L) {
            val result = total(step("e", 2L), *
                (/* split array spread group */
                    optionalArray("f") ?: array("g", 3L) // Elvis spread inner
                ), step("h", 4L))
            return result.toString()
        }
        if (mode == 3L) {
            val result = total(step("i", 3L),
                *array("j", 7L) /* direct spread control */, step("k", 8L))
            return result.toString()
        }
        if (mode == 4L) {
            val result = mode == 0L && total(step("x", 0L),
                /* skipped spread star */ *(
                    if (mode == 4L) array("x", 3L) else array("x", 9L)
                )) > 0L
            return result.toString()
        }
        return observed.toString()
    }

    fun kotlin_structured_spreads_trace(): String = continuationTrace

    fun kotlin_catch_scope(mode: Long): String {
        continuationTrace = ""
        var observed = 230L
        var stable = 5L
        fun step(mark: String, value: Long) {
            continuationTrace += mark
            stable += value
        }
        class ScopeFailure : RuntimeException("outer") {
            override fun toString(): String {
                continuationTrace += "x"
                return "unexpected exception formatting"
            }
        }
        try {
            when (mode) {
                1L -> throw ScopeFailure()
                2L -> throw IllegalArgumentException("inner")
                else -> step("n", 1L)
            }
        } catch (mode: ScopeFailure) {
            step(
                "a", // catch masks parameter
                2L
            )
        } catch (observed: IllegalArgumentException) {
            step(
                "b", // catch masks outer scalar
                3L
            )
            if (stable == 8L) {
                val observed = 17L
                step(
                    "c", // catch rebound scalar
                    observed
                )
            }
            step(
                "d", // catch masks restored
                4L
            )
        } finally {
            step(
                "e", // finally sees enclosing scope
                5L
            )
        }
        step(
            "f", // following statement sees enclosing scope
            6L
        )
        return observed.toString() + ":" + stable.toString()
    }

    fun kotlin_catch_scope_trace(): String = continuationTrace

    fun kotlin_structured_writes(mode: Long): String {
        continuationTrace = ""
        var observed = 240L
        class Target {
            var stored = 10L
            var property: Long
                get() {
                    continuationTrace += "g"
                    return stored
                }
                set(value) {
                    continuationTrace += "s"
                    stored = value
                }
            operator fun set(row: Long, column: Long, value: Long) {
                continuationTrace += "w"
                stored = row + column + value
            }
        }
        val target = Target()
        fun owner(mark: String, exists: Boolean = true): Target? {
            continuationTrace += mark
            return if (exists) target else null
        }
        fun step(mark: String, value: Long): Long {
            continuationTrace += mark
            observed += 1L
            return value
        }
        fun optional(mark: String): Long? {
            step(mark, 0L)
            return null
        }
        if (mode == 1L) {
            owner("a")!!.property =
                (/* grouped property write */
                    if (mode == 1L) step("b", 3L) else step("x", 0L) // grouped property write inner
                )
        }
        if (mode == 2L) {
            owner("c")!![step("d", 1L), step("e", 2L)] =
                (/* grouped indexed write */
                    optional("f") ?: step("h", 4L) // grouped indexed write inner
                )
        }
        if (mode == 3L || mode == 4L) {
            owner("i", mode == 3L)?.property =
                (/* grouped safe write */
                    try { // grouped safe write inner
                        step("j", 6L)
                    } finally {
                        step("k", 0L)
                    }
                )
        }
        if (mode == 5L) {
            try {
                owner("l")!![step("m", 1L), step("n", 2L)] =
                    (/* grouped throwing write */
                        if (mode == 5L) throw IllegalStateException("expected") else step("x", 0L) // grouped throwing write inner
                    )
            } catch (_: IllegalStateException) {
                continuationTrace += "o"
            }
        }
        if (mode == 6L) {
            owner("p")!!.set(step("q", 1L), step("r", 2L),
                (/* grouped explicit set opener */
                    if (mode == 6L) step("t", 8L) else step("x", 0L) // grouped explicit set inner
                )
            )
        }
        return target.stored.toString()
    }

    fun kotlin_structured_writes_trace(): String = continuationTrace

    fun kotlin_structured_when_labels(mode: Long): String {
        continuationTrace = ""
        var observed = 250L
        fun step(mark: String, value: Long): Long {
            continuationTrace += mark
            observed += 1L
            return value
        }
        fun optional(mark: String): Long? {
            step(mark, 0L)
            return null
        }
        if (mode == 0L) return observed.toString()
        return when (step("a", mode)) {
            (/* structured conditional when label */
                if (mode == 1L) step("b", 1L) else step("c", 9L) // structured conditional when inner
            ),
            (/* structured Elvis when label */
                optional("d") ?: step("e", 2L) // structured Elvis when inner
            ) -> "selected"
            (/* structured try when label */
                try { // structured try when inner
                    step("f", 3L)
                } finally {
                    step("g", 0L)
                }
            ) -> "try"
            step("h", 4L) /* ordinary dynamic when label */ -> "plain"
            else -> "absent"
        }
    }

    fun kotlin_structured_when_labels_trace(): String = continuationTrace

    fun kotlin_structured_prefix(mode: Long): String {
        continuationTrace = ""
        var observed = 260L
        class Value(val number: Long) {
            operator fun unaryPlus(): Value {
                continuationTrace += "p"
                return Value(number + 10L)
            }
            operator fun unaryMinus(): Value {
                continuationTrace += "m"
                return Value(-number)
            }
            operator fun not(): Boolean {
                continuationTrace += "n"
                return number == 0L
            }
        }
        fun step(mark: String, number: Long): Value {
            continuationTrace += mark
            observed += 1L
            return Value(number)
        }
        fun optional(mark: String): Value? {
            step(mark, 0L)
            return null
        }
        if (mode == 1L) {
            val result = -
                (/* conditional unary minus opener */
                    if (mode == 1L) step("a", 3L) else step("x", 0L) // conditional unary minus inner
                )
            return result.number.toString()
        }
        if (mode == 2L) {
            val result = +
                (/* Elvis unary plus opener */
                    optional("b") ?: step("c", 4L) // Elvis unary plus inner
                )
            return result.number.toString()
        }
        if (mode == 3L || mode == 4L) {
            val result = mode == 3L && !
                (/* try unary not opener */
                    try { // try unary not inner
                        step("d", 0L)
                    } finally {
                        step("e", 1L)
                    }
                )
            return result.toString()
        }
        if (mode == 5L) {
            val result =
                (/* explicit unary minus opener */
                    if (mode == 5L) step("f", 6L) else step("x", 0L) // explicit unary minus inner
                ).unaryMinus()
            return result.number.toString()
        }
        return observed.toString()
    }

    fun kotlin_structured_prefix_trace(): String = continuationTrace

    fun kotlin_structured_infix(mode: Long): String {
        continuationTrace = ""
        var observed = 270L
        class Left(val value: Long) {
            infix fun plusValue(right: Long): Long {
                continuationTrace += "m"
                return value + right
            }
        }
        infix fun Left.`plus offset`(right: Long): Long {
            continuationTrace += "n"
            return value + right + 10L
        }
        fun step(mark: String, number: Long): Long {
            continuationTrace += mark
            observed += 1L
            return number
        }
        fun left(mark: String, number: Long): Left = Left(step(mark, number))
        fun optional(mark: String): Long? {
            step(mark, 0L)
            return null
        }
        if (mode == 1L) {
            val result = left("a", 2L) plusValue
                (/* conditional infix member opener */
                    if (mode == 1L) step("b", 3L) else step("x", 0L) // conditional infix member inner
                )
            return result.toString()
        }
        if (mode == 2L) {
            val result = left("c", 4L) `plus offset`
                (/* Elvis infix extension opener */
                    optional("d") ?: step("e", 5L) // Elvis infix extension inner
                )
            return result.toString()
        }
        if (mode == 3L || mode == 4L) {
            val result = mode == 3L && (left("f", 6L) plusValue
                (/* try infix member opener */
                    try { // try infix member inner
                        step("g", 7L)
                    } finally {
                        step("h", 0L)
                    }
                )) == 13L
            return result.toString()
        }
        if (mode == 5L) {
            val result = left("i", 8L).plusValue(
                (/* explicit member group opener */
                    if (mode == 5L) step("j", 9L) else step("x", 0L) // explicit member group inner
                )
            )
            return result.toString()
        }
        return observed.toString()
    }

    fun kotlin_structured_infix_trace(): String = continuationTrace

    fun kotlin_structured_short_circuit(mode: Long): String {
        continuationTrace = ""
        var observed = 280L
        fun step(mark: String, truth: Boolean): Boolean {
            continuationTrace += mark
            observed += 1L
            return truth
        }
        fun optional(mark: String): Boolean? {
            step(mark, false)
            return null
        }
        if (mode == 1L || mode == 2L) {
            val result = step("a", mode == 1L) &&
                (/* structured and opener */
                    if (mode == 1L) step("b", true) else step("x", false) // structured and inner
                )
            return result.toString()
        }
        if (mode == 3L || mode == 4L) {
            val result = step("c", mode == 4L) ||
                (/* structured or opener */
                    optional("d") ?: step("e", true) // structured or inner
                )
            return result.toString()
        }
        if (mode == 5L) {
            val result = step("f", true) &&
                (/* structured Boolean try opener */
                    try { // structured Boolean try inner
                        step("g", false)
                    } finally {
                        step("h", true)
                    }
                )
            return result.toString()
        }
        if (mode == 6L) {
            val result = step("i", false).and(
                (/* explicit Boolean argument opener */
                    if (mode == 6L) step("j", true) else step("x", false) // explicit Boolean argument inner
                )
            )
            return result.toString()
        }
        return observed.toString()
    }

    fun kotlin_structured_short_circuit_trace(): String = continuationTrace

    fun kotlin_signed_bound_divisor_continuations(mode: Long): String {
        continuationTrace = ""
        val divisor = when (mode) {
            1L -> 2L
            2L -> -4L
            3L -> -1L
            else -> 0L
        }
        val value = if (mode == 3L) Long.MIN_VALUE else 8L
        var calls = 0L
        fun scalar(value: Long): Long = value
        val quotient = continuationBoundQuotient(value, divisor) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; continuationTrace += "q"; selected },
                scalar(selected + calls + delta), // signed positive bound stop
            ).sum()
        }
        val remainder = continuationBoundRemainder(value, divisor.toInt()) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; continuationTrace += "r"; selected },
                scalar(selected + calls + delta), // signed reversed bound stop
            ).sum()
        }
        val exact = continuationBoundExact(value, divisor) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; continuationTrace += "e"; selected },
                scalar(selected + calls + delta), // signed equality bound stop
            ).sum()
        }
        val unproven = continuationBoundUnproven(divisor != 0L, value, divisor) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; continuationTrace += "u"; selected },
                scalar(selected + calls + delta), // signed zero-permitting control
            ).sum()
        }
        return listOf(quotient, remainder, exact, unproven, calls).joinToString(":")
    }

    fun kotlin_signed_bound_divisor_continuations_trace(): String = continuationTrace

    fun kotlin_structured_arithmetic(mode: Long): String {
        continuationTrace = ""
        var observed = 290L
        class Left(val number: Long) {
            operator fun plus(right: Long): Long {
                continuationTrace += "p"
                return number + right
            }
        }
        fun step(mark: String, number: Long): Long {
            continuationTrace += mark
            observed += 1L
            return number
        }
        fun optional(mark: String): Long? {
            step(mark, 0L)
            return null
        }
        if (mode == 1L) {
            val result = Left(step("a", 2L)) +
                (/* grouped arithmetic operator */
                    if (mode == 1L) step("b", 3L) else step("x", 0L) // grouped arithmetic operator inner
                )
            return result.toString()
        }
        if (mode == 2L) {
            var local = 7L
            local +=
                (/* grouped arithmetic local update */
                    optional("c") ?: step("d", 5L) // grouped arithmetic local update inner
                )
            return local.toString()
        }
        if (mode == 3L || mode == 4L) {
            var local = 11L
            try {
                local = step("e", 18L) /
                    (/* grouped arithmetic native division */
                        try { // grouped arithmetic native division inner
                            step("f", 3L).also { if (mode == 4L) throw ArithmeticException("expected") }
                        } finally {
                            step("g", 0L)
                        }
                    )
            } catch (_: ArithmeticException) {
                continuationTrace += "h"
            }
            return local.toString()
        }
        if (mode == 5L) {
            val result = Left(step("i", 9L)).plus(
                (/* explicit arithmetic call group */
                    if (mode == 5L) step("j", 4L) else step("x", 0L) // explicit arithmetic call inner
                )
            )
            return result.toString()
        }
        return observed.toString()
    }

    fun kotlin_structured_arithmetic_trace(): String = continuationTrace

    fun kotlin_structured_elvis_when(mode: Long): String {
        continuationTrace = ""
        var observed = 300L
        fun step(mark: String, result: Long): Long {
            continuationTrace += mark
            observed += 1L
            return result
        }
        fun optional(mark: String, result: Long?): Long? {
            step(mark, 0L)
            return result
        }
        if (mode == 1L || mode == 2L) {
            val result = optional("a", if (mode == 2L) 6L else null) ?:
                (/* grouped bound Elvis when opener */ /* godot.binding.ScriptBreaks.line( */
                    when (val key = step("b", mode)) { // grouped bound Elvis when inner
                        1L -> step("c", key + 7L)
                        else -> step("x", key)
                    }
                )
            return result.toString()
        }
        if (mode == 3L) {
            val result = optional("d", null) ?:
                (/* grouped subjectless Elvis when opener */
                    when { // grouped subjectless Elvis when inner
                        step("e", mode) == 3L -> try {
                            step("f", 9L)
                        } finally {
                            step("g", 0L)
                        }
                        else -> step("x", 0L)
                    }
                )
            return result.toString()
        }
        if (mode == 4L || mode == 5L) {
            val result = optional("h", null) ?:
                (/* grouped nested Elvis outer opener */
                    optional("i", if (mode == 5L) 11L else null) ?:
                        (/* grouped nested Elvis when opener */
                            when (step("j", mode)) { // grouped nested Elvis when inner
                                4L -> step("k", 12L)
                                else -> step("x", 0L)
                            }
                        )
                )
            return result.toString()
        }
        if (mode == 6L) {
            val result = optional("l", null) ?:
                (/* grouped control Elvis if opener */ // godot.binding.ScriptBreaks.line(
                    if (mode == 6L) step("m", 13L) else step("x", 0L) // grouped control Elvis if inner
                )
            return result.toString()
        }
        if (mode == 7L || mode == 8L) {
            val result = optional("n", if (mode == 8L) 15L else null) ?:
                step("godot.binding.ScriptBreaks.line(", 14L) // literal hook spelling on fallback
            return result.toString()
        }
        if (mode == 9L) {
            val result = optional("o", null) ?:
                step("""godot.binding.ScriptBreaks.line(""", 16L) // raw hook spelling on fallback
            return result.toString()
        }
        return observed.toString()
    }

    fun kotlin_structured_elvis_when_trace(): String = continuationTrace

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

    fun kotlin_script_value_contains_frames(mode: Long): String {
        continuationTrace = ""
        var observed = 20L
        fun value(tag: String, number: Long): Long {
            continuationTrace += tag
            observed += 3L
            return number
        }
        fun bucket(tag: String): ContinuationMembershipBucket {
            continuationTrace += tag
            observed += 2L
            if (mode == 2L && tag == "r") error("value contains receiver")
            return ContinuationMembershipBucket(5L) {
                continuationTrace += "c"
                observed += 4L
                if (mode == 3L && tag == "r") error("value contains body")
            }
        }
        val skipped = mode == 4L && (value("s", 2L) in
            /* value membership short circuit */ (run { bucket("t") }))
        val included = try {
            value("l", 2L) in
                /* value membership actual receiver */ (run { bucket("r") })
        } catch (failure: IllegalStateException) {
            check(failure.message == if (mode == 2L) "value contains receiver" else "value contains body")
            continuationTrace += "!"
            false
        }
        val excluded = value("L", 9L) !in
            /* value negated membership actual receiver */ (run { bucket("R") })
        val explicit = bucket("e").contains(value("X", 2L))
        return "$included:$excluded:$explicit:$skipped:$observed:$continuationTrace"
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

    private operator fun ContinuationMemberRangeStart.rangeTo(upper: Long): LongRange {
        continuationTrace += "c"
        return lower..upper
    }

    private operator fun ContinuationMemberRangeStart.rangeUntil(upper: Long): LongRange {
        continuationTrace += "o"
        return lower..<upper
    }

    fun kotlin_member_extension_ranges(mode: Long): String {
        continuationTrace = ""
        if (mode == 0L) return "disabled:"
        var observed = 7L
        fun lower(tag: String): ContinuationMemberRangeStart {
            continuationTrace += tag
            observed += 2L
            return ContinuationMemberRangeStart(2L)
        }
        fun upper(tag: String): Long {
            continuationTrace += tag
            observed += 4L
            if (mode == 2L && tag == "R") error("member extension upper")
            return 5L
        }
        val closed = (lower("l") .. // closed declaration
            /* member closed group */ (run { upper("r") })).contains(5L)
        val open = try {
            (lower("L") ..<
                /* member half-open group */ (run { upper("R") })).contains(5L)
        } catch (failure: IllegalStateException) {
            check(failure.message == "member extension upper")
            continuationTrace += "!"
            false
        }
        val explicit = lower("x").rangeTo(
            /* explicit member range control */ (upper("y"))
        ).contains(5L)
        return "$closed:$open:$explicit:$observed:$continuationTrace"
    }

    private inline operator fun InlineMemberRangeStart.rangeTo(upper: Long): LongRange {
        continuationTrace += "I" // member range inline body
        return lower..upper
    }

    fun kotlin_private_member_long_range_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val closed = with(foreign) { ContinuationMemberRangeStart(2L)..4L }
        val opened = with(foreign) { ContinuationMemberRangeStart(2L)..<4L }
        val inlined = InlineMemberRangeStart(2L)..4L
        return "${closed.last}:${opened.last}:${inlined.last}:$continuationTrace:${foreign.continuationTrace}" // member range negatives
    }

    fun kotlin_member_extension_when_membership(mode: Long): String {
        continuationTrace = ""
        var observed = 10L
        fun value(tag: String, item: Long): Long {
            continuationTrace += tag
            observed += 2L
            return item
        }
        fun bucket(tag: String, limit: Int): ContinuationExtensionMembership {
            continuationTrace += tag
            observed += 3L
            return ContinuationExtensionMembership(limit)
        }
        val match = when (val selected = value("s", mode).toInt()) {
            /* member when in */ in bucket("a", 4) -> value("A", 1L)
            /* member when not in */ !in (bucket("b", 6)) -> value("B", 2L)
            else -> value("C", 3L)
        }
        val explicit = bucket("x", 4).contains(
            /* explicit member contains control */ 2
        )
        return "$match:$explicit:$observed:$continuationTrace"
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

    fun kotlin_split_local_updates(): String {
        continuationTrace = ""
        var number = 10L
        val grown = (++ // split local update owner
            number) // split local update scalar increment
        val reduced = (--
            number) // split local update scalar decrement
        var custom = ContinuationPropertyValue(20) { continuationTrace += it }
        val customGrown = (++
            custom) // split local update custom increment
        val customReduced = (--
            custom) // split local update custom decrement
        val explicit = custom.inc()
        return "$number:$grown:$reduced:${custom.value}:${customGrown.value}:${customReduced.value}:${explicit.value}:$continuationTrace" // split local update result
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

    private fun continuationForcedBitQuotientScalar(value: Long): Long = value
    private fun continuationForcedBitRemainderScalar(value: Long): Long = value
    private fun continuationForcedBitWidenedScalar(value: Long): Long = value
    private fun continuationForcedBitUnprovenScalar(value: Long): Long = value
    private fun continuationForcedBitOpaqueScalar(value: Long): Long = value

    fun kotlin_forced_bit_divisor_continuations(mode: String): String {
        continuationTrace = ""
        val bits = when (mode) { "1" -> -1; "2" -> Int.MIN_VALUE; else -> 0 }
        val wide = when (mode) { "1" -> Long.MAX_VALUE; "2" -> Long.MIN_VALUE; else -> 0L }
        val value = if (mode == "1") Int.MIN_VALUE else 11
        var calls = 0L
        var reads = 0L
        val first = continuationModuleForcedBitQuotient(value, bits, 3L, 5L) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; continuationTrace += "q"; selected },
                continuationForcedBitQuotientScalar(selected + calls + delta),
            ).sum()
        }
        val second = continuationModuleForcedBitRemainder(11L, wide, 7L, 11L) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; continuationTrace += "r"; selected },
                continuationForcedBitRemainderScalar(selected + calls + delta),
            ).sum()
        }
        val third = continuationModuleForcedBitWidened(300L, bits, wide, 13L, 17L) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; continuationTrace += "w"; selected },
                continuationForcedBitWidenedScalar(selected + calls + delta),
            ).sum()
        }
        val fourth = continuationModuleForcedBitUnproven(mode != "2", 300L, bits, 19L, 23L) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; continuationTrace += "u"; selected },
                continuationForcedBitUnprovenScalar(selected + calls + delta),
            ).sum()
        }
        val fifth = continuationModuleForcedBitOpaque(mode != "0", 300L, 29L, 31L, { reads += 1L; wide }) { selected ->
            var delta = 2L
            listOf(
                run { calls += 1L; delta += 5L; continuationTrace += "o"; selected },
                continuationForcedBitOpaqueScalar(selected + calls + delta),
            ).sum()
        }
        return "$first:$second:$third:$fourth:$fifth:$calls:$reads:$continuationTrace"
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

    private infix fun ContinuationInfixValue.mergeMember(right: Long): Long {
        continuationTrace += "m"
        if (right == -99L) error("private infix body")
        return value + right
    }

    private infix fun ContinuationInfixValue.`shift member`(right: Long): Long {
        continuationTrace += "n"
        return value - right
    }

    private inline infix fun ContinuationInfixValue.inlineMerge(right: Long): Long {
        continuationTrace += "i" // inline infix body
        return value + right
    }

    fun kotlin_private_member_infix_frames(mode: Long): String {
        continuationTrace = ""
        var observed = 20L
        fun left(): ContinuationInfixValue {
            observed += 1L
            return continuationInfixValue("l", 10L)
        }
        fun right(tag: String, value: Long): Long {
            continuationTrace += tag
            observed += 1L
            if (mode == 2L && tag == "r") error("private infix right")
            return value
        }
        val first = try {
            left() mergeMember
                (/* private infix grouped */ right("r", if (mode == 3L) -99L else 5L))
        } catch (failure: IllegalStateException) {
            check(failure.message == if (mode == 2L) "private infix right" else "private infix body")
            continuationTrace += "!"
            8L
        }
        val explicit = continuationInfixValue("x", first).`shift member`(
            right("y", 2L) // private escaped explicit right
        )
        return "$first:$explicit:$observed:$continuationTrace"
    }

    fun kotlin_private_member_infix_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val sum = with(foreign) { this@BreakStore.continuationInfixValue("f", 8L) mergeMember 4L }
        val inlined = continuationInfixValue("h", 3L) inlineMerge 5L
        return "$sum:$inlined:$continuationTrace:${foreign.continuationTrace}" // private infix negative return
    }

    fun kotlin_member_extension_infix(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var observed = 7L
        val first = (run { continuationTrace += "a"; continuationInfixValue("l", 10L) }) mergeMember
            /* member extension plain */ continuationRangeEnd("r", 3L)
        val second = continuationInfixValue("L", 20L) `shift member`
            /* member extension opener */ (
                run { observed += 4L; continuationRangeEnd("R", 5L) }
            )
        val third = continuationInfixValue("s", 30L) mergeMember
            /* member extension nested */ (run { observed += 3L; continuationRangeEnd("t", observed) })
        val explicit = continuationInfixValue("x", 2L).mergeMember(
            /* member extension dot control */ (continuationRangeEnd("y", observed))
        )
        return "$first:$second:$third:$explicit:$observed:$continuationTrace"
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

    private fun continuationBoundedDivisorScalar(value: Long): Long = value

    fun kotlin_bounded_arithmetic_divisor_continuations(bits: Long): String {
        continuationTrace = ""
        var calls = 0L
        val sum = continuationModuleBoundedSumDivisor(16L, bits) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "s"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // bounded sum stop
            ).sum()
        }
        val difference = continuationModuleBoundedDifferenceDivisor(16, bits.toInt()) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "d"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // bounded difference stop
            ).sum()
        }
        val control = continuationModuleWrappingSumControl(bits != 0L, 16, bits.toInt()) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // wrapping sum control
            ).sum()
        }
        return "$sum:$difference:$control:$calls:$continuationTrace"
    }

    fun kotlin_rotated_divisor_continuations(bits: Long, distance: Long): String {
        continuationTrace = ""
        var calls = 0L
        var supplies = 0L
        val shift = distance.toInt()
        val quotient = continuationModuleRotatedQuotient(96L, bits, shift) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "q"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // rotation quotient stop
            ).sum()
        }
        val remainder = continuationModuleRotatedRemainder(95, bits.toInt(), shift) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "r"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // rotation remainder stop
            ).sum()
        }
        val zeroControl = continuationModuleRotatedZeroControl(bits != 0L, bits.toInt(), shift) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // rotation zero control
            ).sum()
        }
        val opaqueControl = continuationModuleRotatedOpaqueControl(bits != 0L, shift, {
            continuationTrace += "p"
            supplies += 1L
            bits
        }) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "o"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // rotation opaque control
            ).sum()
        }
        return "$quotient:$remainder:$zeroControl:$opaqueControl:$supplies:$calls:$continuationTrace"
    }

    fun kotlin_wrap_and_product_divisor_continuations(bits: Long): String {
        continuationTrace = ""
        var calls = 0L
        val sum = continuationModuleCertainWrapDivisor(24L, bits) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "s"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // certain wrap stop
            ).sum()
        }
        val product = continuationModuleBoundedProductDivisor(16, bits.toInt()) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "p"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // bounded product stop
            ).sum()
        }
        val control = continuationModuleWrappingProductControl(bits != 0L, 16, bits.toInt()) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // wrapping product control
            ).sum()
        }
        return "$sum:$product:$control:$calls:$continuationTrace"
    }

    fun kotlin_inline_fallback_locals(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val number = if (mode == 0L) listOf<Long>() else listOf(11L)
        val array = if (mode == 0L) arrayOf<Long>() else arrayOf(12L)
        val text: CharSequence = if (mode == 0L) " " else "X"
        val map = mutableMapOf<String, Long?>()
        if (mode != 0L) map["key"] = if (mode == 1L) null else 13L
        val listValue = number.ifEmpty {
            var delta = 1L
            listOf(
                run { continuationTrace += "l"; calls += 1L; delta += 2L; 1L } +
                    continuationBoundedDivisorScalar(calls + delta), // list empty fallback
            )
        }.single()
        val arrayValue = array.ifEmpty {
            var delta = 1L
            arrayOf(
                run { continuationTrace += "a"; calls += 1L; delta += 2L; 2L } +
                    continuationBoundedDivisorScalar(calls + delta), // array empty fallback
            )
        }.single()
        val blankValue = text.ifBlank {
            var delta = 1L
            (
                run { continuationTrace += "b"; calls += 1L; delta += 2L; 3L } +
                    continuationBoundedDivisorScalar(calls + delta) // blank text fallback
            ).toString()
        }
        val mapValue = map.ifEmpty {
            var delta = 1L
            mutableMapOf(
                "key" to (run { continuationTrace += "m"; calls += 1L; delta += 2L; 4L } +
                    continuationBoundedDivisorScalar(calls + delta)), // map empty fallback
            )
        }["key"]
        val read = map.getOrElse("key") {
            var delta = 1L
            run { continuationTrace += "r"; calls += 1L; delta += 2L; 5L } +
                continuationBoundedDivisorScalar(calls + delta) // map read fallback
        }
        val stored = map.getOrPut("key") {
            var delta = 1L
            run { continuationTrace += "p"; calls += 1L; delta += 2L; 6L } +
                continuationBoundedDivisorScalar(calls + delta) // map update fallback
        }
        val position = if (mode == 0L) -1 else 0
        val listIndex = number.getOrElse(position) { at ->
            var delta = 1L
            run { continuationTrace += "i"; calls += 1L; delta += 2L; 7L } +
                continuationBoundedDivisorScalar(at + calls + delta) // list index fallback
        }
        val arrayIndex = array.getOrElse(position) { at ->
            var delta = 1L
            run { continuationTrace += "j"; calls += 1L; delta += 2L; 8L } +
                continuationBoundedDivisorScalar(at + calls + delta) // array index fallback
        }
        val textIndex = text.getOrElse(position) { at ->
            var delta = 1L
            (
                run { continuationTrace += "t"; calls += 1L; delta += 2L; 65L } +
                    continuationBoundedDivisorScalar(at + calls + delta) // text index fallback
            ).toInt().toChar()
        }
        return "$listValue:$arrayValue:$blankValue:$mapValue:$read:$stored:${map["key"]}:$listIndex:$arrayIndex:$textIndex:$calls:$continuationTrace" // after inline fallbacks
    }

    fun kotlin_inline_fallback_shadow(mode: Long): String {
        continuationTrace = ""
        val delta = 99L + mode
        val value = "".ifBlank {
            var delta = 1L
            (
                run { continuationTrace += "s"; delta += 2L; 4L } +
                    continuationBoundedDivisorScalar(delta) // shadowed fallback local
            ).toString()
        }
        return "$value:$delta:$continuationTrace" // restored fallback local
    }

    fun kotlin_inline_extrema_locals(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val numbers = when (mode) {
            1L -> listOf(2L)
            2L -> emptyList()
            else -> listOf(3L, 1L, 3L)
        }
        val maximum = numbers.maxByOrNull { item ->
            var delta = 1L
            run { continuationTrace += "l$item;"; calls += 1L; delta += 2L; 0L } +
                continuationBoundedDivisorScalar(item) // iterable extremum selector
        }
        val minimumValue = numbers.toLongArray().minOfOrNull { item ->
            var delta = 1L
            run { continuationTrace += "a$item;"; calls += 1L; delta += 3L; 0L } +
                continuationBoundedDivisorScalar(item) // array extremum selector
        }
        val minimum = numbers.asSequence().minByOrNull { item ->
            var delta = 1L
            run { continuationTrace += "s$item;"; calls += 1L; delta += 4L; 0L } +
                continuationBoundedDivisorScalar(item) // sequence extremum selector
        }
        val maximumValue = numbers.withIndex().associate { (index, value) -> "k$index" to value }
            .maxOfOrNull { (key, item) ->
                var delta = 1L
                run { continuationTrace += "m$key=$item;"; calls += 1L; delta += 5L; 0L } +
                    continuationBoundedDivisorScalar(item) // map extremum selector
            }
        return "$maximum:$minimumValue:$minimum:$maximumValue:$calls:$continuationTrace" // after extrema selectors
    }

    fun kotlin_inline_computed_callback_locals(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val scale = if (mode == 0L) 4L else 0L
        val direct = continuationModuleComputedCallback(8L, scale) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "d"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // computed callback direct
            ).sum()
        }
        val relay = continuationModuleComputedRelay(8L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "r"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // computed callback relay
            ).sum()
        }
        val binding = continuationModuleComputedBinding(8L, scale) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "b"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // computed callback binding
            ).sum()
        }
        val choice = continuationModuleComputedChoice(8L, scale) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // computed callback choice
            ).sum()
        }
        val opaque = continuationModuleComputedOpaque({ continuationTrace += "s"; 17L }) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "o"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // computed callback opaque
            ).sum()
        }
        return "$direct:$relay:$binding:$choice:$opaque:$calls:$continuationTrace" // after computed callbacks
    }

    fun kotlin_crossinline_callback_locals(): String {
        continuationTrace = ""
        var calls = 0L
        val direct = continuationModuleCrossImmediate(9L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "d"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // crossinline direct callback
            ).sum()
        }
        val relay = continuationModuleCrossRelay(9L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "r"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // crossinline relay callback
            ).sum()
        }
        val deferred = continuationModuleCrossDeferred(13L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "l"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // crossinline deferred callback
            ).sum()
        }
        val beforeDeferred = continuationTrace
        val later = deferred()
        val repeated = continuationModuleCrossRepeated(17L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "e"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // crossinline repeated callback
            ).sum()
        }
        return "$direct:$relay:$later:$repeated:$calls:$beforeDeferred:$continuationTrace" // after crossinline callbacks
    }

    fun kotlin_inline_derived_binding_locals(bits: Long): String {
        continuationTrace = ""
        var calls = 0L
        val quotient = continuationModuleDerivedDivisor(12L, bits) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "q"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // derived binding quotient
            ).sum()
        }
        val branch = continuationModuleDerivedBranch(12L, bits) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "b"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // derived binding branch
            ).sum()
        }
        val mutable = continuationModuleMutableBindingControl(12L, bits) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "m"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // derived binding mutable
            ).sum()
        }
        return "$quotient:$branch:$mutable:$calls:$continuationTrace" // after derived bindings
    }

    fun kotlin_inline_try_callback_locals(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val direct = continuationModuleTryComputed(12L, 19L) { selected ->
            var delta = 2L
            val result = listOf(
                run { continuationTrace += "d"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // try inline direct
            ).sum()
            if (mode == 1L) throw IllegalStateException("direct fixture")
            result
        }
        val relay = continuationModuleTryForwarded(12L) { selected ->
            var delta = 2L
            val result = listOf(
                run { continuationTrace += "r"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // try inline relay
            ).sum()
            if (mode == 1L) throw IllegalStateException("inner fixture")
            if (mode == 2L) throw IllegalArgumentException("outer fixture")
            result
        }
        val retry = continuationModuleTryRetry(7L) { selected ->
            var delta = 2L
            val result = listOf(
                run { continuationTrace += "n$selected;"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // try inline retry control
            ).sum()
            if (mode == 1L && selected == 7L) throw IllegalStateException("retry fixture")
            result
        }
        return "$direct:$relay:$retry:$calls:$continuationTrace" // after try inline callbacks
    }

    fun kotlin_inline_nullable_callback_locals(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val optional = if (mode == 0L) 5L else null
        val direct = continuationModuleElvisCallback(optional, 9L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "a"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // nullable inline direct
            ).sum()
        }
        val relay = continuationModuleNullableWidenRelay(if (mode == 0L) 4 else null, 11L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "b"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // nullable inline relay
            ).sum()
        }
        val control = continuationModuleElvisSupplier(optional, { continuationTrace += "s"; 17L }) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // nullable inline supplier control
            ).sum()
        }
        return "$direct:$relay:$control:$calls:$continuationTrace" // after nullable inline callbacks
    }

    fun kotlin_inline_typed_scalar_locals(mode: Long): String {
        continuationTrace = ""
        var text: String? = "before"
        var weight = 1.25f
        var glyph = 'A'
        var narrow: Byte = 1
        var near: Short = 2
        val direct = listOf(
            run {
                continuationTrace += "d"
                text = if (mode == 0L) null else "雪"
                weight = 2.5f
                glyph = '雪'
                narrow = -4
                near = -300
                5L
            },
            continuationBoundedDivisorScalar(8L), // directly refreshed scalar locals
        ).sum()
        val scoped = listOf<Float?>(if (mode == 0L) null else 3.5f).map { sample ->
            var inner: Float? = 1.0f
            var suffix: String? = "old"
            var symbol = 'Q'
            (
                run {
                    continuationTrace += "m"
                    inner = sample
                    suffix = if (mode == 0L) null else "β"
                    symbol = 'Ω'
                    6L
                } +
                    continuationBoundedDivisorScalar(1L) // inline refreshed scalar locals
            ).toString() + "$inner:$suffix:$symbol"
        }.single()
        return "$direct:$scoped:$text:$weight:$glyph:$narrow:$near:$continuationTrace" // after typed scalar locals
    }

    fun kotlin_immutable_callback_step(mode: Long): String {
        continuationTrace = ""
        val prefix = 31L
        val wrapped = listOf(mode).map { argument ->
            val token = argument + 7L
            val prefix = token * 2L
            val offset = token + 3L
            (
                run { continuationTrace += "v"; 1L } +
                    continuationBoundedDivisorScalar(token + prefix + offset) // immutable grouped operand
            ).toString()
        }.single()
        return "$wrapped:${prefix + mode}:$continuationTrace" // step out of immutable callback
    }

    fun kotlin_inline_selected_authored_callbacks(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val chosen = continuationModuleChooseAuthored(mode == 0L, 10L, { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "a"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // authored selected left
            ).sum()
        }, { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "b"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // authored selected right
            ).sum()
        })
        val both = continuationModuleBothAuthored(17L, { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "x"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // authored both left
            ).sum()
        }, { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "y"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // authored both right
            ).sum()
        })
        return "$chosen:$both:$calls:$continuationTrace" // after authored selected callbacks
    }

    fun kotlin_inline_nested_authored_callbacks(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val chosen = continuationModuleRelayAuthored(mode, 7L, { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "a"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // nested authored left
            ).sum()
        }, { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "b"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // nested authored right
            ).sum()
        })
        val control = continuationModulePartialSelectionControl(mode, 11L, { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "x"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // nested authored control left
            ).sum()
        }, { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "y"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // nested authored control right
            ).sum()
        })
        return "$chosen:$control:$calls:$continuationTrace" // after nested authored callbacks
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

    private operator fun MemberOrdering.compareTo(other: MemberOrdering): Int {
        val inspected = other.value // author reads the value
        continuationTrace += "m" // object comparison body
        if (inspected == -99L) error("private comparison body")
        return value.compareTo(inspected)
    }

    private inline operator fun InlineMemberOrdering.compareTo(other: InlineMemberOrdering): Int {
        continuationTrace += "i" // inline object comparison
        return value.compareTo(other.value)
    }

    fun kotlin_private_member_object_comparison(mode: Long): String {
        continuationTrace = ""
        var observed = 20L
        fun operand(tag: String, number: Long): MemberOrdering {
            continuationTrace += tag
            observed += 1L
            if (mode == 2L && tag == "r") error("private comparison right")
            return MemberOrdering(number)
        }
        val ordered = try {
            operand("l", 2L) <
                (/* private comparison grouped */ operand("r", if (mode == 3L) -99L else 5L))
        } catch (failure: IllegalStateException) {
            check(failure.message == if (mode == 2L) "private comparison right" else "private comparison body")
            continuationTrace += "!"
            false
        }
        val explicit = operand("x", 9L).compareTo(
            operand("y", 8L)
        )
        return "$ordered:$explicit:$observed:$continuationTrace"
    }

    fun kotlin_private_member_object_comparison_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val ordered = with(foreign) { MemberOrdering(4L) < MemberOrdering(5L) }
        val inlined = InlineMemberOrdering(3L) >= InlineMemberOrdering(2L)
        return "$ordered:$inlined:$continuationTrace:${foreign.continuationTrace}" // private object comparison negative return
    }

    fun kotlin_member_extension_ordering(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var count = 0L
        fun operand(tag: String, value: Long, increment: Long): MemberOrdering {
            continuationTrace += tag
            count += increment
            return MemberOrdering(value)
        }
        val lower = operand("a", 2L, 1L) <
            /* member less */ (operand("b", 3L, 2L))
        val atMost = operand("c", 4L, 4L) <=
            /* member at most */ run { operand("d", 4L, 8L) }
        val greater = operand("e", 7L, 16L) >
            /* member greater */ (run { operand("f", 3L, 32L) })
        val atLeast = operand("g", 5L, 64L) >=
            /* member at least */ (
                run { operand("h", 8L, 128L) }
            )
        val explicit = operand("x", 9L, 256L).compareTo(
            /* member ordering dot control */ operand("y", 8L, 512L)
        )
        return "$lower:$atMost:$greater:$atLeast:$explicit:$count:$continuationTrace"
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

    fun kotlin_script_value_sign_frames(mode: Long): String {
        continuationTrace = ""
        var observed = 20L
        fun operand(tag: String, number: Long): ContinuationPrefixOperand {
            continuationTrace += tag
            observed += 2L
            if (mode == 2L && tag == "r") error("value sign receiver")
            return ContinuationPrefixOperand(number) {
                continuationTrace += it
                if (mode == 3L && tag == "r") error("value sign body")
            }
        }
        val minus = try {
            (-
                /* value negative actual operand */ (run { operand("r", 4L) })).value
        } catch (failure: IllegalStateException) {
            check(failure.message == if (mode == 2L) "value sign receiver" else "value sign body")
            continuationTrace += "!"
            8L
        }
        val plus = (+
            /* value positive actual operand */ (run { operand("p", 3L) })).value
        val explicitMinus = operand("x", 2L).unaryMinus().value
        val explicitPlus = operand("y", 1L).unaryPlus().value
        return "$minus:$plus:$explicitMinus:$explicitPlus:$observed:$continuationTrace"
    }

    fun kotlin_script_value_not_frames(mode: Long): String {
        continuationTrace = ""
        var observed = 20L
        fun operand(tag: String, number: Long): ContinuationPrefixOperand {
            continuationTrace += tag
            observed += 2L
            if (mode == 2L && tag == "r") error("value not receiver")
            return ContinuationPrefixOperand(number) {
                continuationTrace += it
                if (mode == 3L && tag == "r") error("value not body")
            }
        }
        val skipped = mode == 4L &&
            ! /* value not short circuit */ operand("n", 0L)
        val prefix = try {
            !
                /* value not actual operand */ (run { operand("r", 0L) })
        } catch (failure: IllegalStateException) {
            check(failure.message == if (mode == 2L) "value not receiver" else "value not body")
            continuationTrace += "!"
            false
        }
        val explicit = operand("x", 1L).not()
        return "$prefix:$explicit:$skipped:$observed:$continuationTrace"
    }

    private operator fun MemberPrefixValue.unaryMinus(): Long {
        continuationTrace += "M"
        return -value
    }

    private operator fun MemberPrefixValue.unaryPlus(): Long {
        continuationTrace += "P"
        return value + 10L
    }

    private operator fun MemberPrefixValue.not(): Boolean { // prefix frame declaration
        val prefixCode = value // prefix frame local
        continuationTrace += "N" // prefix frame snapshot
        if (prefixCode < 0L) throw IllegalStateException("operator frame fixture")
        return prefixCode == 0L // prefix frame result
    }

    private inline operator fun InlineMemberPrefixValue.unaryPlus(): Long { // prefix frame inline declaration
        continuationTrace += "I" // prefix frame inline body
        return value + 10L
    }

    fun kotlin_private_member_prefix_frame(): String {
        continuationTrace = ""
        val callerCode = 5L
        val operand = MemberPrefixValue(callerCode)
        val answered = !operand // prefix frame call
        return "$answered:$callerCode:$continuationTrace" // prefix frame after
    }

    fun kotlin_private_member_prefix_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val different = with(foreign) { !MemberPrefixValue(0L) }
        val inlined = +InlineMemberPrefixValue(4L)
        return "$different:$inlined:$continuationTrace:${foreign.continuationTrace}" // prefix frame negatives
    }

    fun kotlin_private_member_prefix_exception(): String {
        continuationTrace = ""
        val callerCode = -1L
        val operand = MemberPrefixValue(callerCode)
        val caught = try {
            !operand // prefix frame throwing call
            false
        } catch (_: IllegalStateException) {
            true // prefix frame caught
        }
        return "$caught:$callerCode:$continuationTrace" // prefix frame after throwing
    }

    private operator fun MemberBinaryFrameValue.plus(`delta value`: Long): Long { // binary frame wide declaration
        val subtotal = value + `delta value` // binary frame wide local
        continuationTrace += "L" // binary frame wide snapshot
        if (`delta value` < 0L) throw IllegalStateException("binary frame fixture")
        return subtotal // binary frame wide result
    }

    private operator fun MemberBinaryFrameValue.plus(delta: Int): Long { // binary frame narrow declaration
        val subtotal = value + delta * 10L // binary frame narrow local
        continuationTrace += "i" // binary frame narrow snapshot
        return subtotal // binary frame narrow result
    }

    private inline operator fun InlineMemberBinaryFrameValue.plus(delta: Long): Long { // binary frame inline declaration
        continuationTrace += "I" // binary frame inline body
        return value + delta
    }

    fun kotlin_private_member_binary_wide(): String {
        continuationTrace = ""
        val callerCode = 5L
        val operand = MemberBinaryFrameValue(callerCode)
        val answered = operand + 6L.also { continuationTrace += "R" } // binary frame wide call
        return "$answered:$callerCode:$continuationTrace" // binary frame wide after
    }

    fun kotlin_private_member_binary_narrow(): String {
        continuationTrace = ""
        val callerCode = 5L
        val operand = MemberBinaryFrameValue(callerCode)
        val answered = operand + 3.also { continuationTrace += "r" } // binary frame narrow call
        return "$answered:$callerCode:$continuationTrace" // binary frame narrow after
    }

    fun kotlin_private_member_binary_exception(): String {
        continuationTrace = ""
        val callerCode = 5L
        val operand = MemberBinaryFrameValue(callerCode)
        val caught = try {
            operand + (-1L).also { continuationTrace += "R" } // binary frame throwing call
            false
        } catch (_: IllegalStateException) {
            true // binary frame caught
        }
        return "$caught:$callerCode:$continuationTrace"
    }

    fun kotlin_private_member_binary_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val different = with(foreign) { MemberBinaryFrameValue(5L) + 2L }
        val inlined = InlineMemberBinaryFrameValue(2L) + 3L
        return "$different:$inlined:$continuationTrace:${foreign.continuationTrace}" // binary frame negatives
    }

    private operator fun MemberArithmeticFrameValue.minus(`gap count`: Long): Long { // arithmetic frame minus declaration
        val prepared = value - `gap count` // arithmetic frame minus local
        continuationTrace += "M" // arithmetic frame minus snapshot
        return prepared // arithmetic frame minus result
    }

    private operator fun MemberArithmeticFrameValue.times(factor: Int): Long { // arithmetic frame times declaration
        val prepared = value * factor // arithmetic frame times local
        continuationTrace += "T" // arithmetic frame times snapshot
        return prepared // arithmetic frame times result
    }

    private operator fun MemberArithmeticFrameValue.div(denominator: Long): Long { // arithmetic frame div declaration
        val prepared = value // arithmetic frame div local
        continuationTrace += "D" // arithmetic frame div snapshot
        return prepared / denominator // arithmetic frame div result
    }

    private operator fun MemberArithmeticFrameValue.rem(modulus: Int): Long { // arithmetic frame rem declaration
        val prepared = value // arithmetic frame rem local
        continuationTrace += "Q" // arithmetic frame rem snapshot
        return prepared % modulus // arithmetic frame rem result
    }

    private inline operator fun InlineMemberArithmeticFrameValue.rem(modulus: Int): Long { // arithmetic frame inline declaration
        continuationTrace += "I" // arithmetic frame inline body
        return value % modulus
    }

    fun kotlin_private_member_arithmetic_frames(throwing: Boolean): String {
        continuationTrace = ""
        val callerCode = 25L
        val operand = MemberArithmeticFrameValue(callerCode)
        val reduced = operand - 4L.also { continuationTrace += "m" } // arithmetic frame minus call
        continuationTrace += "a" // arithmetic frame minus resume
        val scaled = operand * 3.also { continuationTrace += "t" } // arithmetic frame times call
        continuationTrace += "b" // arithmetic frame times resume
        var divided = 0L
        val caught = try {
            divided = operand / (if (throwing) 0L else 5L).also { continuationTrace += "d" } // arithmetic frame div call
            continuationTrace += "c" // arithmetic frame div resume
            false
        } catch (_: ArithmeticException) {
            continuationTrace += "e" // arithmetic frame div caught
            true
        }
        val limited = operand % 4.also { continuationTrace += "q" } // arithmetic frame rem call
        return "$reduced:$scaled:$divided:$limited:$caught:$continuationTrace" // arithmetic frame rem resume
    }

    fun kotlin_private_member_arithmetic_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val reduced = with(foreign) { MemberArithmeticFrameValue(25L) - 4L }
        val scaled = with(foreign) { MemberArithmeticFrameValue(25L) * 3 }
        val divided = with(foreign) { MemberArithmeticFrameValue(25L) / 5L }
        val limited = with(foreign) { MemberArithmeticFrameValue(25L) % 4 }
        val inlined = InlineMemberArithmeticFrameValue(14L) % 4
        return "$reduced:$scaled:$divided:$limited:$inlined:$continuationTrace:${foreign.continuationTrace}" // arithmetic frame negatives
    }

    private operator fun MemberScalarOrdering.compareTo(`limit value`: Long): Int { // comparison frame wide declaration
        val rank = value // comparison frame wide local
        continuationTrace += "W" // comparison frame wide snapshot
        if (`limit value` < 0L) throw IllegalStateException("negative ranking limit")
        return rank.compareTo(`limit value`) // comparison frame wide result
    }

    private operator fun MemberScalarOrdering.compareTo(limit: Int): Int { // comparison frame narrow declaration
        val rank = value // comparison frame narrow local
        continuationTrace += "I" // comparison frame narrow snapshot
        return rank.compareTo(limit.toLong()) // comparison frame narrow result
    }

    private inline operator fun InlineMemberScalarOrdering.compareTo(limit: Int): Int { // comparison frame inline declaration
        continuationTrace += "N" // comparison frame inline body
        return value.compareTo(limit.toLong())
    }

    fun kotlin_private_member_ordering_frames(throwing: Boolean): String {
        continuationTrace = ""
        val callerRank = 25L
        val operand = MemberScalarOrdering(callerRank)
        val lower = operand < // comparison frame less call
            (29L.also { continuationTrace += "l" }) // comparison frame less operand
        continuationTrace += "a" // comparison frame less resume
        val atLeast = operand >= // comparison frame at least call
            (25.also { continuationTrace += "g" }) // comparison frame at least operand
        continuationTrace += "b" // comparison frame at least resume
        var atMost = false
        val caught = try {
            atMost = operand <= (if (throwing) -1L else 25L).also { continuationTrace += "m" } // comparison frame at most call
            continuationTrace += "c" // comparison frame at most resume
            false
        } catch (_: IllegalStateException) {
            continuationTrace += "e" // comparison frame at most caught
            true
        }
        val greater = operand > 26.also { continuationTrace += "r" } // comparison frame greater call
        return "$lower:$atLeast:$atMost:$greater:$caught:$continuationTrace" // comparison frame greater resume
    }

    fun kotlin_private_member_ordering_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val lower = with(foreign) { MemberScalarOrdering(25L) < 29L }
        val atLeast = with(foreign) { MemberScalarOrdering(25L) >= 25 }
        val inlined = InlineMemberScalarOrdering(25L) > 20
        return "$lower:$atLeast:$inlined:$continuationTrace:${foreign.continuationTrace}" // comparison frame negatives
    }

    private operator fun MemberReadFrameValue.contains(`element key`: Int): Boolean { // lookup frame in declaration
        val bound = limit.toLong() // lookup frame in local
        continuationTrace += "C" // lookup frame in snapshot
        return `element key` < bound // lookup frame in result
    }

    private operator fun MemberReadFrameValue.contains(value: Long): Boolean { // lookup frame not in declaration
        val bound = limit.toLong() // lookup frame not in local
        continuationTrace += "W" // lookup frame not in snapshot
        return value < bound // lookup frame not in result
    }

    private operator fun MemberReadFrameValue.get(`grid index`: Int): Long { // lookup frame get declaration
        val bound = limit.toLong() // lookup frame get local
        continuationTrace += "G" // lookup frame get snapshot
        if (`grid index` < 0) throw IndexOutOfBoundsException("negative authored index")
        return bound * 10L + `grid index` // lookup frame get result
    }

    private inline operator fun InlineMemberReadFrameValue.contains(key: Int): Boolean {
        continuationTrace += "I" // lookup frame inline in
        return key < limit
    }

    private inline operator fun InlineMemberReadFrameValue.get(index: Int): Long {
        continuationTrace += "J" // lookup frame inline get
        return limit.toLong() + index
    }

    fun kotlin_private_member_lookup_frames(throwing: Boolean): String {
        continuationTrace = ""
        val callerLimit = 5L
        val receiver = MemberReadFrameValue(callerLimit.toInt())
        val included = 2.also { continuationTrace += "l" } in // lookup frame in call
            (run { continuationTrace += "r"; receiver }) // lookup frame in operand
        continuationTrace += "a" // lookup frame in resume
        val excluded = 9L.also { continuationTrace += "x" } !in // lookup frame not in call
            (run { continuationTrace += "y"; receiver }) // lookup frame not in operand
        continuationTrace += "b" // lookup frame not in resume
        var indexed = -1L
        val caught = try {
            indexed = receiver.also { continuationTrace += "t" }[ // lookup frame get call
                (run { continuationTrace += "i"; if (throwing) -1 else 4 }), // lookup frame get operand
            ]
            continuationTrace += "c" // lookup frame get resume
            false
        } catch (_: IndexOutOfBoundsException) {
            continuationTrace += "e" // lookup frame get caught
            true
        }
        return "$included:$excluded:$indexed:$caught:$continuationTrace"
    }

    fun kotlin_private_member_lookup_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val included = with(foreign) { 2 in MemberReadFrameValue(5) }
        val excluded = with(foreign) { 9L !in MemberReadFrameValue(5) }
        val indexed = with(foreign) { MemberReadFrameValue(5)[4] }
        val local = InlineMemberReadFrameValue(5)
        return "$included:$excluded:$indexed:${1 in local}:${local[3]}:$continuationTrace:${foreign.continuationTrace}" // lookup frame negatives
    }

    private operator fun MemberWriteFrameBoard.set(`slot key`: Int, `assigned value`: Long) { // indexed set frame declaration
        val previous = stored // indexed set frame local
        continuationTrace += "S" // indexed set frame snapshot
        if (`slot key` < 0) throw IndexOutOfBoundsException("negative authored slot")
        stored = previous + `slot key` + `assigned value` // indexed set frame store
        continuationTrace += "W"
    }

    private operator fun MemberWriteFrameBoard.get(slot: Int): Long {
        continuationTrace += "G"
        return stored + slot
    }

    private inline operator fun InlineMemberWriteFrameBoard.set(slot: Int, value: Long) {
        continuationTrace += "I" // indexed set frame inline
        stored += slot + value
    }

    fun kotlin_private_member_index_set(throwing: Boolean): String {
        continuationTrace = ""
        val callerBase = 30L
        val board = MemberWriteFrameBoard(callerBase)
        val caught = try {
            board.also { continuationTrace += "r" }[ // indexed set frame call
                (run { continuationTrace += "i"; if (throwing) -1 else 2 }), // indexed set frame index
            ] =
                (run { continuationTrace += "v"; 7L }) // indexed set frame operand
            continuationTrace += "c" // indexed set frame resume
            false
        } catch (_: IndexOutOfBoundsException) {
            continuationTrace += "e" // indexed set frame caught
            true
        }
        val read = board[1]
        return "$read:$caught:$continuationTrace"
    }

    fun kotlin_private_member_index_set_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val foreignBoard = MemberWriteFrameBoard(30L)
        with(foreign) { foreignBoard[3] = 4L }
        val inlineBoard = InlineMemberWriteFrameBoard(30L)
        inlineBoard[2] = 3L
        return "${foreignBoard.stored}:${inlineBoard.stored}:$continuationTrace:${foreign.continuationTrace}" // indexed set frame negatives
    }

    fun kotlin_member_extension_prefix(enabled: Boolean): String {
        continuationTrace = ""
        var count = 1L
        val negative = -
            /* member minus operand */ (run { count += 2L; continuationTrace += "m"; MemberPrefixValue(count) })
        val positive = +
            /* member plus operand */ (run { count += 4L; continuationTrace += "p"; MemberPrefixValue(count + negative) })
        val conditional = enabled && !
            /* member gated operand */ run { count += 8L; continuationTrace += "c"; MemberPrefixValue(0L) }
        val customNot = !
            /* member not operand */ (run { count += 16L; continuationTrace += "n"; MemberPrefixValue(0L) })
        val explicit = MemberPrefixValue(5L).unaryMinus() // member prefix next
        return "$negative:$positive:$conditional:$customNot:$explicit:$count:$continuationTrace" // member prefix returned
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

    private fun continuationResultSelected(tag: String, total: Long, throwable: Throwable? = null): Long {
        continuationTrace += tag
        if (throwable != null) throw throwable
        return total
    }

    fun kotlin_result_selected_callbacks(mode: Long): String {
        continuationTrace = ""
        var count = 1L
        val original = IllegalStateException("original")
        val derived = IllegalArgumentException("derived")
        val receiver = if (mode % 2L == 0L) Result.success(10L) else Result.failure(original)
        val folded = receiver.fold(onSuccess = { value ->
            count += 1L
            (continuationResultSelected("S", value + count))
        }, onFailure = { error ->
            check(error === original)
            count += 2L
            (continuationResultSelected("F", 20L + count))
        })
        val mapped = receiver.map { value ->
            count += 4L
            (continuationResultSelected("M", value + count))
        }
        val mappedCatching = receiver.mapCatching { value ->
            count += 8L
            (continuationResultSelected("C", value + count, if (mode == 2L) derived else null))
        }
        val recovered = receiver.recover { error ->
            check(error === original)
            count += 16L
            (continuationResultSelected("R", 30L + count))
        }
        val recoveredCatching = receiver.recoverCatching { error ->
            check(error === original)
            count += 32L
            (continuationResultSelected("Y", 40L + count, if (mode == 3L) derived else null))
        }
        val fallback = receiver.getOrElse { error ->
            check(error === original)
            count += 64L
            (continuationResultSelected("G", 50L + count))
        }
        fun describe(result: Result<Long>): String {
            val error = result.exceptionOrNull()
            return when {
                error === original -> "original"
                error === derived -> "derived"
                else -> result.getOrThrow().toString()
            }
        }
        val outcome = "$folded:${describe(mapped)}:${describe(mappedCatching)}:" +
            "${describe(recovered)}:${describe(recoveredCatching)}:$fallback:$count:$continuationTrace"
        return outcome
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

    fun kotlin_collection_required_selection(populate: Boolean): String {
        continuationTrace = ""
        val items: List<Pair<String, Long>> = if (populate) listOf("a" to 3L, "b" to 4L, "c" to 5L) else emptyList()
        val iterable: Iterable<Pair<String, Long>> = items
        val first = try {
            iterable.first { (key, value) ->
                (continuationFilterValue(key, value, "b")) || value < 0L // required first callback
            }.first
        } catch (_: NoSuchElementException) {
            "missing"
        }
        val iterableLast = try {
            iterable.last { (key, value) ->
                (continuationFilterValue(key, value, "b")) // required iterable last callback
            }.first
        } catch (_: NoSuchElementException) {
            "missing"
        }
        val listLast = try {
            items.last { (key, value) ->
                (continuationFilterValue(key, value, "b")) // required list last callback
            }.first
        } catch (_: NoSuchElementException) {
            "missing"
        }
        val single = try {
            items.toTypedArray().single { (key, value) ->
                (continuationFilterValue(key, value, "b")) // required array single callback
            }.first
        } catch (_: NoSuchElementException) {
            "missing"
        }
        val duplicate = try {
            iterable.single { (key, value) ->
                (continuationFilterValue(key, value, "none")) || value < 5L // required duplicate callback
            }.first
        } catch (_: IllegalArgumentException) {
            "multiple"
        } catch (_: NoSuchElementException) {
            "missing"
        }
        val missing = try {
            iterable.first { (key, value) ->
                (continuationFilterValue(key, value, "none")) // required missing callback
            }.first
        } catch (_: NoSuchElementException) {
            "missing"
        }
        val lazy = iterable.asSequence().filter { (key, value) ->
            (continuationFilterValue(key, value, "a")) // deferred control callback
        }.firstOrNull()?.first
        return "$first:$iterableLast:$listLast:$single:$duplicate:$missing:$lazy:$continuationTrace" // after required selection
    }

    fun kotlin_collection_lookup_counts(populate: Boolean): String {
        continuationTrace = ""
        val items: List<Pair<String, Long>> = if (populate) listOf("a" to 3L, "b" to 4L, "c" to 5L) else emptyList()
        val iterable: Iterable<Pair<String, Long>> = items
        val first = iterable.indexOfFirst { (key, value) ->
            (continuationFilterValue(key, value, "b")) // index first callback
        }
        val last = items.indexOfLast { (key, value) ->
            (continuationFilterValue(key, value, "b")) // index last callback
        }
        val missing = items.toTypedArray().indexOfFirst { (key, value) ->
            (continuationFilterValue(key, value, "missing")) // index missing array callback
        }
        val counted = iterable.count { (key, value) ->
            (continuationFilterValue(key, value, "b")) || value > 4L // count iterable callback
        }
        val countedMap = items.toMap().count { (key, value) ->
            (continuationFilterValue(key, value, "a")) || value > 4L // count map callback
        }
        val countedArray = (if (populate) longArrayOf(3L, 4L, 5L) else longArrayOf()).count { value ->
            (continuationFilterValue("x", value, "x")) && value >= 4L // count primitive array callback
        }
        val ignored = iterable.count()
        return "$first:$last:$missing:$counted:$countedMap:$countedArray:$ignored:$continuationTrace" // after lookup counts
    }

    fun kotlin_sequence_terminal_predicates(populate: Boolean): String {
        continuationTrace = ""
        val items = if (populate) listOf("a" to 3L, "b" to 4L, "c" to 5L) else emptyList()
        val sequence = items.asSequence()
        val first = sequence.firstOrNull { (key, value) ->
            (continuationFilterValue(key, value, "b")) // sequence first callback
        }
        val last = try {
            sequence.last { (key, value) ->
                (continuationFilterValue(key, value, "b")) // sequence last callback
            }.first
        } catch (_: NoSuchElementException) {
            "missing"
        }
        val single = sequence.singleOrNull { (key, value) ->
            (continuationFilterValue(key, value, "missing")) || value < 5L // sequence single callback
        }
        val position = sequence.indexOfFirst { (key, value) ->
            (continuationFilterValue(key, value, "b")) // sequence index callback
        }
        val any = sequence.any { (key, value) ->
            (continuationFilterValue(key, value, "b")) // sequence any callback
        }
        val all = sequence.all { (key, value) ->
            (continuationFilterValue(key, value, "a")) // sequence all callback
        }
        val none = sequence.none { (key, value) ->
            (continuationFilterValue(key, value, "b")) // sequence none callback
        }
        val count = sequence.count { (key, value) ->
            (continuationFilterValue(key, value, "b")) || value > 4L // sequence count callback
        }
        val deferred = sequence.filter { (key, value) ->
            (continuationFilterValue(key, value, "a")) // deferred sequence callback
        }
        val lazy = deferred.firstOrNull()
        return "${first?.first}:$last:${single?.first}:$position:$any:$all:$none:$count:${lazy?.first}:$continuationTrace" // after sequence terminals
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

    fun kotlin_sequence_terminal_accumulation(mode: Long): String {
        continuationTrace = ""
        val items = when (mode) {
            2L -> listOf(3L, 4L, 5L)
            1L -> listOf(3L)
            else -> emptyList()
        }
        val sequence = items.asSequence()
        val fold = sequence.fold(1L) { accumulator, item ->
            (continuationReduceElement("F", 0, accumulator, item))
        }
        val indexedFold = sequence.foldIndexed(1L) { position, accumulator, item ->
            (continuationReduceElement("I", position, accumulator, item))
        }
        val reduce = try {
            sequence.reduce { accumulator, item ->
                (continuationReduceElement("R", 0, accumulator, item))
            }.toString()
        } catch (_: UnsupportedOperationException) {
            "empty"
        }
        val indexedReduce = try {
            sequence.reduceIndexed { position, accumulator, item ->
                (continuationReduceElement("Q", position, accumulator, item))
            }.toString()
        } catch (_: UnsupportedOperationException) {
            "empty"
        }
        val optional = sequence.reduceOrNull { accumulator, item ->
            (continuationReduceElement("N", 0, accumulator, item))
        }
        val indexedOptional = sequence.reduceIndexedOrNull { position, accumulator, item ->
            (continuationReduceElement("O", position, accumulator, item))
        }
        val scan = sequence.scanIndexed(1L) { position, accumulator, item ->
            (continuationReduceElement("S", position, accumulator, item))
        }.take(2).toList()
        val running = sequence.runningReduceIndexed { position, accumulator, item ->
            (continuationReduceElement("A", position, accumulator, item))
        }.take(2).toList()
        return "$fold:$indexedFold:$reduce:$indexedReduce:$optional:$indexedOptional:$scan:$running:$continuationTrace" // after terminal accumulation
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

    fun kotlin_sequence_materializing_callbacks(mode: Long): String {
        continuationTrace = ""
        val items = if (mode == 0L) emptyList() else listOf(3L, 4L, 5L)
        val sequence = items.asSequence()
        val paired = sequence.associate { item ->
            (item % 2L to continuationAssociationElement("A", item))
        }
        val valued = sequence.associateWith { item ->
            (continuationAssociationElement("V", item))
        }
        val indexed = sequence.associateBy(
            keySelector = { keyItem ->
                (continuationPairedValue("K", keyItem) / 10L % 2L)
            },
            valueTransform = { valueItem ->
                if (mode == 1L && valueItem == 4L) return "halt:$continuationTrace" // sequence association nonlocal exit
                (continuationPairedValue("T", valueItem))
            },
        )
        val grouped = sequence.groupBy(
            keySelector = { keyItem ->
                (continuationPairedValue("G", keyItem) / 10L % 2L)
            },
            valueTransform = { valueItem ->
                (continuationGroupedValue(valueItem))
            },
        )
        val lazy = sequence.onEach { item ->
            (continuationAssociationElement("L", item))
        }.take(1).toList()
        return "$paired:$valued:$indexed:$grouped:$lazy:$continuationTrace" // after sequence materialization
    }

    private fun continuationSequenceMapped(key: String, value: Long): String {
        continuationTrace += key
        return "$key=$value"
    }

    fun kotlin_sequence_destination_transforms(populate: Boolean): String {
        continuationTrace = ""
        val items = if (populate) listOf("a" to 3L, "b" to 4L, "c" to 5L) else emptyList()
        val sequence = items.asSequence()
        val destination = mutableListOf("seed")
        val mapped = sequence.mapIndexedTo(destination) { position, (key, value) ->
            (continuationSequenceMapped(key, value + position)) // sequence destination map
        }
        val optionalDestination = mutableListOf("base")
        val optional = sequence.mapNotNullTo(optionalDestination) { (key, value) ->
            (continuationNullableTransform(key, value, "b")) // sequence destination optional
        }
        val filteredDestination = mutableListOf("seed" to 0L)
        val filtered = sequence.filterNotTo(filteredDestination) { (key, value) ->
            (continuationFilterValue(key, value, "b")) // sequence destination filter
        }
        val first = sequence.firstNotNullOfOrNull { (key, value) ->
            (continuationNullableTransform(key, value, "b")) // sequence first mapped
        }
        val strict = try {
            sequence.firstNotNullOf { (key, value) ->
                (continuationNullableTransform(key, value, "missing")) // sequence missing mapped
            }
        } catch (_: NoSuchElementException) {
            "missing"
        }
        val lazy = sequence.mapNotNull { (key, value) ->
            (continuationNullableTransform(key, value, "a")) // sequence deferred transform
        }.firstOrNull()
        val identities = mapped === destination && optional === optionalDestination && filtered === filteredDestination
        return "$mapped:$optional:$filtered:$first:$strict:$lazy:$identities:$continuationTrace" // after sequence destination
    }

    fun kotlin_sequence_map_destinations(mode: Long): String {
        continuationTrace = ""
        val items = if (mode == 0L) emptyList() else listOf(3L, 4L, 5L)
        val sequence = items.asSequence()
        val pairs = linkedMapOf(9L to 90L)
        val associated = sequence.associateTo(pairs) { item ->
            (item % 2L to continuationAssociationElement("A", item))
        }
        val keys = linkedMapOf(9L to 90L)
        val indexed = sequence.associateByTo(keys,
            keySelector = { keyItem ->
                (continuationPairedValue("K", keyItem) / 10L % 2L)
            },
            valueTransform = { valueItem ->
                if (mode == 1L && valueItem == 4L) return "halt:$pairs:$keys:$continuationTrace"
                (continuationPairedValue("T", valueItem))
            },
        )
        val buckets = linkedMapOf<Long, MutableList<Long?>>(1L to mutableListOf(99L))
        val grouped = sequence.groupByTo(buckets,
            keySelector = { keyItem ->
                (continuationPairedValue("G", keyItem) / 10L % 2L)
            },
            valueTransform = { valueItem ->
                (continuationGroupedValue(valueItem))
            },
        )
        val control = sequence.onEach { item ->
            (continuationAssociationElement("L", item))
        }.take(1).toList()
        val identities = associated === pairs && indexed === keys && grouped === buckets
        return "$associated:$indexed:$grouped:$control:$identities:$continuationTrace" // after map destinations
    }

    fun kotlin_debug_integer_dictionary(mode: String): String {
        var keyCalls = 0
        val custom = object {
            override fun hashCode(): Int { keyCalls++; return 17 }
            override fun equals(other: Any?): Boolean { keyCalls++; return this === other }
            override fun toString(): String { keyCalls++; return "custom" }
        }
        val rows: Map<Any, String> = when (mode) {
            "collision" -> linkedMapOf<Any, String>(1 to "Int", 1L to "Long")
            "custom" -> linkedMapOf<Any, String>(custom to "custom")
            "budget" -> LinkedHashMap<Any, String>().apply { repeat(65) { put(it, "value") } }
            else -> linkedMapOf<Any, String>(Long.MIN_VALUE to "low", Long.MAX_VALUE to "high", "text" to "mixed")
        }
        val start = keyCalls
        return "${rows.size}:${keyCalls - start}" // inspect native integer dictionary
    }

    private fun continuationTextCharacter(letter: Char, expected: Char): Boolean {
        continuationTrace += letter
        return letter == expected
    }

    fun kotlin_text_predicates(populate: Boolean): String {
        continuationTrace = ""
        val text = if (populate) "a中ba" else ""
        val characters: CharSequence = text
        val index = text.indexOfLast { letter ->
            (continuationTextCharacter(letter, '中')) // text reverse index
        }
        val count = characters.count { letter ->
            (continuationTextCharacter(letter, 'a')) // text count
        }
        val selected = text.filterIndexed { position, letter ->
            (continuationTextCharacter(letter, 'a')) || position == 1 // text indexed filter
        }
        val partitioned = characters.partition { letter ->
            (continuationTextCharacter(letter, '中')) // text partition
        }
        val absent = try {
            text.first { letter ->
                (continuationTextCharacter(letter, 'z')) // text missing first
            }.toString()
        } catch (_: NoSuchElementException) {
            "missing"
        }
        return "$index:$count:$selected:$partitioned:$absent:$continuationTrace" // after text predicates
    }

    private fun continuationTextRender(letter: Char, position: Int): String {
        continuationTrace += letter
        return "$position=$letter"
    }

    private fun continuationTextOptional(letter: Char, position: Int): String? {
        val rendered = continuationTextRender(letter, position)
        return rendered.takeUnless { letter == 'b' }
    }

    fun kotlin_text_transforms(populate: Boolean): String {
        continuationTrace = ""
        val text = if (populate) "a中ba" else ""
        val characters: CharSequence = text
        val mapped = text.map { letter ->
            (continuationTextRender(letter, 0)) // text map transform
        }
        val indexed = characters.mapIndexed { position, letter ->
            (continuationTextRender(letter, position)) // text indexed transform
        }
        val seeded = mutableListOf("seed")
        val appended = text.mapNotNullTo(seeded) { letter ->
            (continuationTextOptional(letter, 0)) // text optional destination
        }
        val sparse = characters.mapIndexedNotNull { position, letter ->
            (continuationTextOptional(letter, position)) // text optional indexed
        }
        val deferred = text.asSequence().map { letter ->
            (continuationTextRender(letter, 9)) // text deferred map
        }.firstOrNull()
        return "$mapped:$indexed:$appended:$sparse:$deferred:${appended === seeded}:$continuationTrace" // after text transforms
    }

    private fun continuationTextAccumulate(tag: String, accumulator: String, position: Int, letter: Char): String {
        continuationTrace += "$tag$letter"
        return "$accumulator$position$letter"
    }

    private fun continuationTextReduce(tag: String, position: Int, accumulator: Char, letter: Char): Char {
        continuationTrace += "$tag$position$accumulator$letter"
        return maxOf(accumulator, letter)
    }

    fun kotlin_text_accumulation(mode: Long): String {
        continuationTrace = ""
        val text: CharSequence = when (mode) {
            2L -> "a中b"
            1L -> "a"
            else -> ""
        }
        val forward = text.foldIndexed("seed") { position, accumulator, letter ->
            (continuationTextAccumulate("F", accumulator, position, letter))
        }
        val reverse = text.foldRightIndexed("seed") { position, letter, accumulator ->
            (continuationTextAccumulate("R", accumulator, position, letter))
        }
        val optional = text.reduceRightIndexedOrNull { position, letter, accumulator ->
            (continuationTextReduce("N", position, accumulator, letter))
        }
        val required = try {
            text.reduceIndexed { position, accumulator, letter ->
                (continuationTextReduce("Q", position, accumulator, letter))
            }.toString()
        } catch (_: UnsupportedOperationException) {
            "missing"
        }
        val scan = text.scanIndexed("seed") { position, accumulator, letter ->
            (continuationTextAccumulate("S", accumulator, position, letter))
        }
        val lazy = text.asSequence().scanIndexed("seed") { position, accumulator, letter ->
            (continuationTextAccumulate("L", accumulator, position, letter))
        }.take(2).toList()
        return "$forward:$reverse:$optional:$required:$scan:$lazy:$continuationTrace" // after text accumulation
    }

    private fun continuationTextKey(tag: String, letter: Char): Int {
        continuationTrace += "$tag$letter"
        return if (letter == '中') 1 else 0
    }

    private fun continuationTextGroup(letter: Char): String? {
        continuationTrace += "V$letter"
        return if (letter == 'b') null else letter.toString()
    }

    fun kotlin_text_associations(mode: Long): String {
        continuationTrace = ""
        val text: CharSequence = if (mode == 0L) "" else "a中ba"
        val paired = text.associate { letter ->
            (letter to continuationTextRender(letter, 0))
        }
        val indexed = text.associateBy { letter ->
            (continuationTextKey("K", letter))
        }
        val buckets = linkedMapOf<Int, MutableList<String?>>(0 to mutableListOf("seed"))
        val grouped = text.groupByTo(buckets,
            keySelector = { keyLetter ->
                (continuationTextKey("G", keyLetter))
            },
            valueTransform = { valueLetter ->
                if (mode == 1L && valueLetter == 'b') return "halt:$buckets:$continuationTrace"
                (continuationTextGroup(valueLetter))
            },
        )
        val lazy = text.asSequence().map { letter ->
            (continuationTextRender(letter, 9)) // deferred text association control
        }.firstOrNull()
        return "$paired:$indexed:$grouped:$lazy:${grouped === buckets}:$continuationTrace" // after text associations
    }

    private fun continuationTextScore(tag: String, letter: Char): Int {
        continuationTrace += "$tag$letter"
        return when (letter) {
            '中' -> 8
            'b' -> -1
            else -> 2
        }
    }

    fun kotlin_text_extrema(mode: Long): String {
        continuationTrace = ""
        val text: CharSequence = when (mode) {
            2L -> "a中ba"
            1L -> "中"
            else -> ""
        }
        val lowest = text.minByOrNull { letter ->
            (continuationTextScore("B", letter))
        }
        val high = try {
            text.maxOf { letter ->
                (continuationTextScore("M", letter).toDouble())
            }.toString()
        } catch (_: NoSuchElementException) {
            "empty"
        }
        val low = text.minOfOrNull { letter ->
            (continuationTextScore("O", letter))
        }
        val lazy = text.asSequence().map { letter ->
            (continuationTextScore("L", letter))
        }.firstOrNull()
        return "$lowest:$high:$low:$lazy:$continuationTrace" // after text extrema
    }

    fun kotlin_text_actions(mode: Long): String {
        continuationTrace = ""
        val text: CharSequence = if (mode == 0L) "" else "a中b"
        text.forEach { letter ->
            listOf(0,
                continuationTextScore("F", letter), // text forEach action
            ).sum()
        }
        text.forEachIndexed { position, letter ->
            listOf(0,
                continuationTextScore("I", letter) + position, // text indexed action
            ).sum()
        }
        val observed = text.onEach { letter ->
            listOf(0,
                continuationTextScore("O", letter), // text onEach action
            ).sum()
        }
        val replayed = observed.onEachIndexed { position, letter ->
            if (mode == 1L && position == 1) return "halt:$continuationTrace"
            listOf(0,
                continuationTextScore("P", letter) + position, // text indexed onEach action
            ).sum()
        }
        val lazy = text.asSequence().onEach { letter ->
            listOf(0,
                continuationTextScore("L", letter), // text deferred onEach action
            ).sum()
        }.firstOrNull()
        return "${observed === text}:${replayed === text}:$lazy:$continuationTrace" // after text actions
    }

    fun kotlin_sequence_actions(mode: Long): String {
        continuationTrace = ""
        val sequence = (if (mode == 0L) emptyList() else listOf(3L, 5L, 7L)).asSequence()
        var total = 0L
        sequence.forEach { item ->
            listOf(0L,
                continuationReduceElement("F", 0, total, item), // sequence forEach action
            ).sum()
            total += item
        }
        sequence.forEachIndexed { position, item ->
            if (mode == 1L && position == 1) return "halt:$total:$continuationTrace"
            listOf(0L,
                continuationReduceElement("I", position, total, item), // sequence indexed action
            ).sum()
            total += item
        }
        val lazy = sequence.onEachIndexed { position, item ->
            (continuationReduceElement("L", position, total, item))
        }.firstOrNull()
        return "$total:$lazy:$continuationTrace" // after sequence actions
    }

    fun kotlin_collection_unit_actions(mode: Long): String {
        continuationTrace = ""
        val entries = if (mode == 0L) emptyMap() else linkedMapOf("a" to 3L, "中" to 5L, "b" to 7L)
        var total = 0L
        entries.forEach { (key, item) ->
            listOf(0L,
                continuationIterationValue(key, item + total), // map action argument
            ).sum()
            total += item
        }
        val items = entries.values.toLongArray()
        items.forEachIndexed { position, item ->
            if (mode == 1L && position == 1) return "halt:$total:$continuationTrace"
            listOf(0L,
                continuationReduceElement("I", position, total, item), // primitive array action argument
            ).sum()
            total += item
        }
        return "$total:$continuationTrace" // after collection Unit actions
    }

    private fun continuationTransferText(tag: String, position: Int, item: Long): String {
        continuationTrace += tag
        return "$tag:$position:$item"
    }

    fun kotlin_callback_transfer_locals(mode: Long): String {
        continuationTrace = ""
        val inputs = if (mode == 0L) emptyList() else listOf(3L, 5L)
        try {
            val values = inputs.mapIndexed selection@{ position, item ->
                if (position == 0) return@selection (
                    continuationTransferText("l", position, item) // local callback return operand
                )
                if (mode == 1L) return (
                    if (item == 5L) continuationTransferText("n", position, item) // nonlocal callback return operand
                    else continuationTransferText("x", position, item)
                )
                if (mode == 2L) throw (
                    IllegalArgumentException(continuationTransferText("e", position, item)) // callback throw operand
                )
                continuationTransferText("p", position, item)
            }
            return "$values:$continuationTrace" // after callback transfers
        } catch (error: IllegalArgumentException) {
            return "${error.message}:$continuationTrace" // callback transfer catch
        } finally {
            continuationTrace += "f"
        }
    }

    private fun continuationBranchItem(tag: String, position: Int, item: Long): Long {
        continuationTrace += "$tag$position=$item;"
        return item + position
    }

    fun kotlin_callback_branch_locals(mode: Long): String {
        continuationTrace = ""
        val items = if (mode == 0L) emptyList() else listOf(3L, 5L)
        var total = 0L
        val mapped = items.mapIndexed { position, item ->
            val before = listOf(1L,
                continuationBranchItem("a", position, item), // callback initializer operand
            ).sum()
            if (mode == 1L) {
                val item = item + 10L
                val alternate = listOf(2L,
                    continuationBranchItem("b", position, item), // callback shadowed branch operand
                ).sum()
                total += alternate
            } else {
                total += before
            }
            (continuationBranchItem("c", position, item)) // callback final result
        }
        return "$mapped:$total:$continuationTrace" // after callback branch
    }

    private fun continuationCallbackSource(tag: String, text: String?): String? {
        continuationTrace += tag
        return text
    }

    private fun continuationCallbackComparison(tag: String, value: Long): Long {
        continuationTrace += tag
        return value
    }

    private fun continuationCallbackAny(value: String?): Any? {
        continuationTrace += "a"
        return value
    }

    fun kotlin_callback_operand_locals(mode: Long): String {
        continuationTrace = ""
        val items = if (mode == 0L) emptyList() else listOf(3L, 5L)
        val mapped = items.mapIndexed { position, item ->
            val source = if (mode == 2L || position == 0) " $item " else null
            val selected = continuationCallbackSource("s", source)
                ?.trim() // callback safe selector after receiver
            val compared = continuationCallbackComparison("l", item) <
                continuationCallbackComparison("r", 4L) // callback split comparison after left
            val cast = continuationCallbackAny(selected) as?
                String // callback split type after operand
            "$selected:$compared:$cast"
        }
        return "$mapped:$continuationTrace" // after callback operands
    }

    fun kotlin_nested_callback_bindings(mode: Long): String {
        continuationTrace = ""
        val items = if (mode == 0L) emptyList() else listOf(3L, 5L)
        val values = items.mapIndexed { position, item ->
            val shadowed = run {
                val item = item + 10L
                listOf(0L,
                    continuationBranchItem("n", position, item), // nested callback shadow
                ).sum()
            }
            val restored = run {
                listOf(0L,
                    continuationBranchItem("r", position, item), // nested callback restored capture
                ).sum()
            }
            val deferred = sequenceOf(item).map { current ->
                (continuationBranchItem("d", position, current)) // deferred nested callback control
            }.first()
            (continuationBranchItem("f", position, item)) + shadowed + restored + deferred
        }
        return "$values:$continuationTrace" // after nested callback bindings
    }

    fun kotlin_inline_parameter_shadow(mode: Long): String {
        continuationTrace = ""
        val items = if (mode == 0L) emptyList() else listOf(3L, 5L)
        val values = items.mapIndexed { position, item ->
            val transformed = if (mode == 2L && position == 1) null else item + 10L
            val shadowed = transformed.let { item ->
                listOf(0L,
                    continuationBranchItem("i", position, item ?: -1L), // inline formal shadow operand
                ).sum()
            }
            val original = listOf(0L,
                continuationBranchItem("o", position, item), // original formal restored
            ).sum()
            shadowed + original
        }
        return "$values:$continuationTrace" // after inline formal scope
    }

    fun kotlin_standalone_inline_formals(mode: Long): String {
        continuationTrace = ""
        if (mode == 0L) return "skip"
        val item = 3L
        // Keeping listOf on the callback header line leaves its next argument to the IR continuation.
        val outer = (item + 10L).let { item ->
            val inner = (if (mode == 2L) null else item + 2L).let { selected -> listOf(0L,
                continuationBranchItem("i", 0, item + (selected ?: -1L)), // standalone nested formals
            ).sum() }
            listOf(inner,
                continuationBranchItem("o", 0, item), // standalone parent formal
            ).sum()
        }
        val restored = listOf(outer,
            continuationBranchItem("r", 0, item), // standalone caller local
        ).sum()
        return "$restored:$continuationTrace" // after standalone inline formals
    }

    fun kotlin_standalone_destructured_formals(mode: Long): String {
        continuationTrace = ""
        if (mode == 0L) return "skip"
        val item = 3L
        val outer = (item + 10L).let { item ->
            val fields = Triple(if (mode == 2L) null else item + 2L, -30L, item + 7L)
            val inner = fields.let { (item, _, third) -> listOf(0L,
                continuationBranchItem("i", 0, (item ?: -1L) + third), // destructured inline formals
            ).sum() }
            listOf(inner,
                continuationBranchItem("o", 0, item), // callback formal restored after destructuring
            ).sum()
        }
        val restored = listOf(outer,
            continuationBranchItem("r", 0, item), // caller local restored after destructuring
        ).sum()
        return "$restored:$continuationTrace" // after destructured inline formals
    }

    fun kotlin_unsupported_inline_shadows(mode: Long): String {
        continuationTrace = ""
        if (mode == 0L) return "skip"
        val item = 3L
        val payload = listOf(19L)
        val regular = payload.let { item -> listOf(0L,
            continuationBranchItem("p", 0, item.single()), // unsupported regular formal shadow
        ).sum() }
        val destructured = Pair(payload, 7L).let { (item, addend) -> listOf(0L,
            continuationBranchItem("d", 0, item.single() + addend), // unsupported destructured formal shadow
        ).sum() }
        val restored = listOf(regular + destructured,
            continuationBranchItem("r", 0, item), // supported caller binding restored
        ).sum()
        return "$restored:$continuationTrace" // after unsupported inline shadows
    }

    fun kotlin_inline_local_shadows(mode: Long): String {
        continuationTrace = ""
        if (mode == 0L) return "skip"
        val item = 3L
        val payload = listOf(19L)
        val ordinary = payload.let { boxed -> val item = boxed; listOf(0L,
            continuationBranchItem("v", 0, item.single()), // unsupported inline local shadow
        ).sum() }
        val delegated = payload.let { boxed -> val item by lazy { continuationBranchItem("l", 0, boxed.single() + 7L) }; listOf(0L,
            continuationBranchItem("d", 0, item), // delegated inline local shadow
        ).sum() }
        val restored = listOf(ordinary + delegated,
            continuationBranchItem("r", 0, item), // caller after the local shadows
        ).sum()
        return "$restored:$continuationTrace" // after inline local shadows
    }

    fun kotlin_inline_initialized_values(mode: Long): String {
        continuationTrace = ""
        if (mode == 0L) return "skip"
        val item = 3L
        val result = 19L.let { seed -> val item: Long? = if (mode == 2L) null else seed; val fresh = seed + 7L; listOf(0L,
            continuationBranchItem("i", 0, (item ?: -1L) + fresh), // initialized inline scalar locals
        ).sum() }
        val restored = listOf(result,
            continuationBranchItem("r", 0, item), // caller after initialized inline scalar locals
        ).sum()
        return "$restored:$continuationTrace" // after initialized inline values
    }

    fun kotlin_inline_assignment_visibility(mode: Long): String {
        continuationTrace = ""
        if (mode == 0L) return "skip"
        val item = 3L
        val result = 19L.let { seed -> val item: Long?; item = listOf(0L,
            continuationBranchItem("a", 0, seed), // inline assignment before the write
        ).sum().takeIf { mode != 2L }; listOf(0L,
            continuationBranchItem("i", 0, item ?: -1L), // inline assignment after the write
        ).sum() }
        val restored = listOf(result,
            continuationBranchItem("r", 0, item), // outer value after inline assignment
        ).sum()
        return "$restored:$continuationTrace" // after inline assignment visibility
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

    fun kotlin_eager_iteration_actions(mode: Long): String {
        continuationTrace = ""
        val values = if (mode != 0L) listOf(3L, 4L) else emptyList()
        val objects = values.toTypedArray()
        val primitive = values.toLongArray()
        val entries = if (mode != 0L) linkedMapOf("a" to 3L, "bb" to 4L) else emptyMap()
        var total = 0L
        val sameValues = values.onEachIndexed { index, item ->
            var pending = 0L
            listOf(
                run { pending += item; total += item; 0L },
                continuationIterationValue("L", item + index),
            ).sum()
        }
        val sameObjects = objects.onEach { item ->
            var pending = 0L
            listOf(
                run { pending += item; total += item; 0L },
                continuationIterationValue("A", item + 10L),
            ).sum()
        }
        val samePrimitive = primitive.onEachIndexed { index, item ->
            if (mode == 1L && index == 1) return "halt:$total:$continuationTrace"
            var pending = 0L
            listOf(
                run { pending += item; total += item; 0L },
                continuationIterationValue("P", item * 2L + index),
            ).sum()
        }
        val sameEntries = entries.onEach { (key, item) ->
            var pending = 0L
            listOf(
                run { pending += item; total += item; 0L },
                continuationIterationValue("M", item + key.length),
            ).sum()
        }
        val lazy = values.asSequence().onEachIndexed { index, item ->
            (continuationIterationValue("S", item + index))
            total += item
        }
        val before = "$total:$continuationTrace"
        val consumed = lazy.take(1).sum()
        return "${sameValues === values}:${sameObjects === objects}:${samePrimitive === primitive}:" + // after eager actions
            "${sameEntries === entries}:$before:$consumed:$total:$continuationTrace"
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

    private fun continuationFlattenValues(tag: String, item: Long?, position: String = "-"): List<Long> {
        continuationTrace += "$tag$position=$item;"
        return when {
            item == null -> emptyList()
            item % 2L == 0L -> listOf(item, item + 10L)
            else -> listOf(item)
        }
    }

    private fun continuationFlattenSequence(position: Int, item: Long?): Sequence<Long> {
        continuationTrace += "A$position=$item;"
        return sequence {
            continuationTrace += "D$position=$item;"
            if (item != null) yield(item + position)
        }
    }

    private fun continuationFlattenDestination(position: Int, item: Long): Sequence<Long> =
        continuationFlattenValues("S", item, position.toString()).asSequence()

    fun kotlin_collection_flattening(mode: Long): String {
        continuationTrace = ""
        val values = when (mode) {
            2L -> listOf(2L, 3L)
            1L -> listOf(3L)
            else -> emptyList()
        }
        val boxed = if (mode == 2L) arrayOf(2L, null) else values.toTypedArray<Long?>()
        val entries = values.mapIndexed { i, value -> "k$i" to value }.toMap()
        var calls = 0L
        val iterable = values.flatMap { item ->
            calls += 1L
            (continuationFlattenValues("I", item))
        }
        val indexed = boxed.flatMapIndexed { position, item ->
            calls += 1L
            (continuationFlattenSequence(position, item))
        }
        val mapped = entries.flatMap { (key, value) ->
            calls += 1L
            (continuationFlattenValues("M", value, key))
        }
        val destination = mutableListOf(100L)
        val appended = values.toLongArray().flatMapTo(destination) { item ->
            calls += 1L
            (continuationFlattenValues("P", item))
        }
        val fromSequence = values.asSequence().flatMapIndexedTo(destination) { position, item ->
            calls += 1L
            (continuationFlattenDestination(position, item))
        }
        val lazy = values.asSequence().flatMap { item ->
            calls += 1L
            (continuationFlattenValues("L", item))
        }
        val beforeLazy = calls
        val consumed = lazy.toList()
        val same = appended === destination && fromSequence === destination
        val result = "$iterable:$indexed:$mapped:$same:$destination:$consumed:$beforeLazy/$calls:$continuationTrace"
        return result
    }

    private fun continuationGroupingKey(item: Long): String {
        continuationTrace += "K$item;"
        return if (item % 2L == 0L) "e" else "o"
    }

    private fun continuationGroupingAggregate(
        tag: String, team: String, accumulator: Long?, item: Long, first: Boolean,
    ): Long? {
        continuationTrace += "$tag$team/$accumulator/$item/$first;"
        return if (tag == "A" && first && item == 1L) null else (accumulator ?: 0L) + item
    }

    private fun continuationGroupingSeed(tag: String, team: String, item: Long): Long {
        continuationTrace += "$tag$team/$item;"
        return item * 10L
    }

    private fun continuationGroupingAdd(tag: String, team: String, accumulator: Long, item: Long): Long {
        continuationTrace += "$tag$team/$accumulator/$item;"
        return accumulator + item
    }

    fun kotlin_collection_grouping(mode: Long): String {
        continuationTrace = ""
        val values = when (mode) {
            2L -> listOf(1L, 2L, 3L)
            1L -> listOf(3L)
            else -> emptyList()
        }
        val groups = values.groupingBy { item ->
            (continuationGroupingKey(item))
        }
        val deferred = continuationTrace.isEmpty()
        val aggregated = groups.aggregate { team, accumulator: Long?, item, first ->
            (continuationGroupingAggregate("A", team, accumulator, item, first))
        }
        val aggregateDest = linkedMapOf<String, Long?>("o" to null)
        val aggregatedTo = groups.aggregateTo(aggregateDest) { team, accumulator, item, first ->
            (continuationGroupingAggregate("T", team, accumulator, item, first))
        }
        val plain = groups.fold(10L) { accumulator, item ->
            (continuationGroupingAdd("F", "-", accumulator, item))
        }
        val plainDest = linkedMapOf("o" to 20L)
        val plainTo = groups.foldTo(plainDest, 10L) { accumulator, item ->
            (continuationGroupingAdd("U", "-", accumulator, item))
        }
        val folded = groups.fold(initialValueSelector = { team, item ->
            (continuationGroupingSeed("S", team, item))
        }, operation = { team, accumulator, item ->
            (continuationGroupingAdd("P", team, accumulator, item))
        })
        val foldDest = linkedMapOf("o" to 20L)
        val foldedTo = groups.foldTo(foldDest, initialValueSelector = { team, item ->
            (continuationGroupingSeed("B", team, item))
        }, operation = { team, accumulator, item ->
            (continuationGroupingAdd("O", team, accumulator, item))
        })
        val reduced = groups.reduce { team, accumulator, item ->
            (continuationGroupingAdd("R", team, accumulator, item))
        }
        val reduceDest = linkedMapOf("o" to 20L)
        val reducedTo = groups.reduceTo(reduceDest) { team, accumulator, item ->
            (continuationGroupingAdd("V", team, accumulator, item))
        }
        val same = aggregateDest === aggregatedTo && plainDest === plainTo && foldDest === foldedTo && reduceDest === reducedTo
        val result = "$deferred/$same:$aggregated:$aggregateDest:$plain:$plainDest:$folded:$foldDest:$reduced:$reduceDest:$continuationTrace"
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

    fun kotlin_late_initialized_tail(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var count = 91L
        var total = 0L
        do {
            var count: Long
            val expected: Long
            if (total == 0L) {
                count = 4L
                expected = 7L
            } else {
                count = 5L
                expected = 9L
            }
            total += 1L
            if (total == 1L) {
                count += expected + 1L
                continuationTrace += "C"
                continue
            }
            count += expected
            continuationTrace += "N"
        } while (
            /* Late-assigned condition locals */ continuationScopedTail(count, expected, total)
        )
        return "$count:$total:$continuationTrace"
    }

    fun kotlin_finally_initialized_tail(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var count = 93L
        var total = 0L
        do {
            var count: Long
            val expected: Long
            try {
                if (total == 0L) throw IllegalStateException("first")
                count = 13L
                continuationTrace += "T"
            } catch (_: IllegalStateException) {
                count = 11L
                continuationTrace += "K"
            } finally {
                expected = 5L + total
                continuationTrace += "F"
            }
            count += expected
            total += 1L
            if (total == 1L) continue
            continuationTrace += "N"
        } while (
            /* Try and finally settle condition locals */ continuationScopedTail(count, expected, total)
        )
        return "$count:$total:$continuationTrace"
    }

    fun kotlin_late_tail_continue_control(): String {
        continuationTrace = ""
        var total = 0L
        do {
            var waiting: Long
            total += 1L
            if (total == 1L) continue
            waiting = 9L
            continuationTrace += "W$waiting;"
        } while (
            /* A continue can skip the late value */ continuationScopedTail(total, 0L, total)
        )
        return "$total:$continuationTrace"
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

    fun kotlin_when_dynamic_labels(mode: Long): String {
        continuationTrace = ""
        var observed = 1L
        fun label(mark: String, value: Long): Long {
            continuationTrace += mark
            observed += 2L
            return value
        }
        fun bounds(mark: String, from: Long, to: Long): LongRange {
            continuationTrace += mark
            observed += 4L
            return from..to
        }
        val declared = when (val selected = label("s", mode)) {
            /* first value label */ (label("a", 1L)),
            /* second value label */ (label("b", 2L)) -> "listed"
            /* range label */ in bounds("r", 3L, 4L) -> "range"
            /* negated range label */ !in bounds("n", 5L, 6L) -> "outside"
            else -> "fallback"
        }
        val temporary = when (label("t", mode)) {
            /* simple value label */ label("c", 2L) -> "two"
            /* temporary range label */ in bounds("d", 3L, 6L) -> "inside"
            else -> "other"
        }
        return "$declared:$temporary:$observed:$continuationTrace"
    }

    fun kotlin_when_ieee_labels(mode: Long): String {
        continuationTrace = ""
        var observed = 1L
        fun label(mark: String, value: Double): Double {
            continuationTrace += mark
            observed += 2L
            return value
        }
        val input = if (mode == 1L) -0.0 else 4.0
        val matched = when (label("s", input)) {
            /* zero label */ (label("z", 0.0)) -> "zero"
            /* nan label */ (label("n", Double.NaN)) -> "nan"
            else -> "other"
        }
        return "$matched:$observed:$continuationTrace"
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

    fun kotlin_inline_subject_selected_callbacks(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val reads = longArrayOf(0L)
        val chosen = continuationModuleSubjectSelection(mode, 7L, { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "a"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // subject selection left
            ).sum()
        }, { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "b"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // subject selection right
            ).sum()
        })
        val control = continuationModuleImpureSubjectSelection(mode, 11L, reads, { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "x"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // impure subject selection left
            ).sum()
        }, { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "y"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // impure subject selection right
            ).sum()
        })
        return "$chosen:$control:$calls:${reads[0]}:$continuationTrace" // after subject selection
    }

    fun kotlin_inline_ordered_guard_argument(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val divisor = if (mode == 0L) 0L else 4L
        val alternate = if (mode == 1L) 0L else 3L
        val chosen = continuationModuleOrderedGuardArgument(24L, divisor, alternate) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "p"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // ordered guard live argument
            ).sum()
        }
        val control = continuationModuleUnprovedOrderedGuardArgument(24L, divisor, if (mode == 2L) -3L else 2L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // ordered guard fallback argument
            ).sum()
        }
        return "$chosen:$control:$calls:$continuationTrace" // after ordered guard arguments
    }

    fun kotlin_inline_branch_guard_divisor(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val divisor = if (mode == 0L) 0L else 4L
        val alternate = if (mode == 1L) 0L else 3L
        val chosen = continuationModuleBranchDivisor(24L, divisor, alternate) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "p"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // branch guard live argument
            ).sum()
        }
        val control = continuationModuleOrDivisorControl(24L, divisor, mode == 2L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // branch guard fallback argument
            ).sum()
        }
        return "$chosen:$control:$calls:$continuationTrace" // after branch guard arguments
    }

    fun kotlin_inline_relay_guard_divisor(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val divisor = if (mode == 0L) 0L else 4L
        val alternate = if (mode == 1L) 0L else 3L
        val chosen = continuationModuleRelayBranchDivisor(24L, divisor, alternate) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "p"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // relay guard live argument
            ).sum()
        }
        val control = continuationModuleRelayOrDivisorControl(24L, divisor, mode == 2L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // relay guard fallback argument
            ).sum()
        }
        return "$chosen:$control:$calls:$continuationTrace" // after relay guard arguments
    }

    fun kotlin_inline_alias_guard_divisor(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val divisor = if (mode == 0L) 0L else 4L
        val alternate = if (mode == 1L) 0L else 3L
        val chosen = continuationModuleNestedGuardAlias(24L, divisor, alternate) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "p"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // alias guard live argument
            ).sum()
        }
        val control = continuationModuleOrGuardAlias(24L, divisor, mode == 2L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // alias guard fallback argument
            ).sum()
        }
        return "$chosen:$control:$calls:$continuationTrace" // after alias guard arguments
    }

    fun kotlin_inline_subject_guard_divisor(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val divisor = if (mode == 0L) 0L else 4L
        val alternate = if (mode == 1L) 0L else 3L
        val chosen = continuationModuleSubjectGuardDivisor(24L, divisor, alternate) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "p"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // subject guard live argument
            ).sum()
        }
        val control = continuationModuleSubjectLabelControl(24L, if (mode == 0L) 1L else divisor) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // subject guard fallback argument
            ).sum()
        }
        return "$chosen:$control:$calls:$continuationTrace" // after subject guard arguments
    }

    fun kotlin_inline_range_guard_divisor(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val divisor = if (mode == 0L) 0L else 4L
        val alternate = if (mode == 1L) 0L else 3L
        val chosen = continuationModuleRangeGuardDivisor(24L, divisor, alternate) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "p"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // range guard live argument
            ).sum()
        }
        val control = continuationModuleRangeGuardControl(24L, if (mode == 0L) 1L else divisor) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // range guard fallback argument
            ).sum()
        }
        return "$chosen:$control:$calls:$continuationTrace" // after range guard arguments
    }

    fun kotlin_do_while_definite_assignment(input: Long): String {
        continuationTrace = ""
        var count = 1L
        var established: Long
        do {
            continuationTrace += "d"
            count += 2L
            established =
                continuationFinallyValue(input + 10L) // before do while assignment
            if (input == 1L) {
                continuationTrace += "c"
                continue
            }
            continuationTrace += "a"
        } while (count < 0L)

        var pending: Long
        do {
            if (input == 2L) {
                continuationTrace += "b"
                break
            }
            pending = 19L
            continuationTrace += "w"
        } while (false)
        val result = listOf(
            continuationFinallyValue(established + count), // after do while assignment
        ).sum()
        return "$result:$count:$continuationTrace"
    }

    private fun continuationDefiniteAbort(): Nothing = error("handled")

    private fun continuationNullableNoValue(): Nothing? {
        continuationTrace += "n"
        return null
    }

    fun kotlin_nonreturning_definite_assignment(input: Long): String {
        continuationTrace = ""
        var count = 1L
        var resolved: Long
        val before = listOf(
            continuationFinallyValue(count), // before nonreturning assignment
        ).sum()
        try {
            continuationTrace += "t"
            count += 2L
            when (input) {
                0L -> resolved = 11L
                1L -> resolved = 12L
                else -> continuationDefiniteAbort()
            }
        } catch (_: IllegalStateException) {
            continuationTrace += "c"
            count += 4L
            if (input == 2L) resolved = 13L else error("unexpected")
        }
        var pending: Long
        if (input == 1L) pending = 24L else continuationNullableNoValue()
        val result = listOf(
            continuationFinallyValue(resolved + count), // after nonreturning assignment
        ).sum()
        return "$result:$before:$count:$continuationTrace"
    }

    fun kotlin_labeled_loop_definite_assignment(input: Long): String {
        continuationTrace = ""
        var observed = 1L
        var measured: Long
        outer@ do {
            var turn = 0L
            inner@ do {
                turn += 1L
                observed += 1L
                continuationTrace += "i"
                if (turn == 1L) continue@inner
                if (input == 1L) {
                    continuationTrace += "b"
                    break@inner
                }
                continuationTrace += "s"
            } while (turn < 2L)
            measured =
                continuationFinallyValue(input + 11L) // before labeled loop assignment
            continuationTrace += "w"
            if (input == 2L) {
                continuationTrace += "c"
                continue@outer
            }
        } while (false)

        var optional: Long
        guarded@ do {
            nested@ do {
                if (input == 2L) {
                    continuationTrace += "x"
                    break@guarded
                }
                continuationTrace += "n"
            } while (false)
            optional = 25L
            continuationTrace += "p"
        } while (false)
        val result = listOf(
            continuationFinallyValue(measured + observed), // after labeled loop assignment
        ).sum()
        return "$result:$observed:$continuationTrace"
    }

    fun kotlin_branch_loop_definite_assignment(input: Long): String {
        continuationTrace = ""
        var observed = 1L
        var committed: Long
        write@ do {
            observed += 2L
            if (input == 0L) {
                continuationTrace += "a"
                committed =
                    continuationFinallyValue(11L) // before branch break assignment
                continuationTrace += "b"
                break@write
            } else {
                continuationTrace += "c"
                committed =
                    continuationFinallyValue(12L + input) // before branch continue assignment
                continuationTrace += "d"
                continue@write
            }
        } while (false)
        var pending: Long
        guarded@ do {
            if (input == 2L) {
                continuationTrace += "x"
                break@guarded
            } else {
                pending = 27L
                continuationTrace += "p"
                continue@guarded
            }
        } while (false)
        val result = listOf(
            continuationFinallyValue(committed + observed), // after branch loop assignment
        ).sum()
        return "$result:$observed:$continuationTrace"
    }

    fun kotlin_finally_loop_definite_assignment(input: Long): String {
        continuationTrace = ""
        var observed = 1L
        var settled: Long
        completed@ do {
            try {
                observed += 2L
                continuationTrace += "t"
                if (input == 2L) error("handled")
                if (input == 0L) {
                    continuationTrace += "b"
                    break@completed
                }
                continuationTrace += "c"
                continue@completed
            } catch (_: IllegalStateException) {
                continuationTrace += "e"
                break@completed
            } finally {
                continuationTrace += "f"
                settled =
                    continuationFinallyValue(input + 20L) // before finally loop assignment
            }
        } while (false)
        var pending: Long
        guarded@ do {
            try {
                if (input == 2L) {
                    continuationTrace += "x"
                    break@guarded
                }
                continuationTrace += "a"
            } finally {
                if (input != 2L) pending = 31L
                continuationTrace += "n"
            }
        } while (false)
        val result = listOf(
            continuationFinallyValue(settled + observed), // after finally loop assignment
        ).sum()
        return "$result:$observed:$continuationTrace"
    }

    fun kotlin_constant_while_definite_assignment(input: Long): String {
        continuationTrace = ""
        var observed = 1L
        var established: Long
        while (true) {
            observed += 1L
            if (observed == 2L) {
                continuationTrace += "c"
                continue
            }
            continuationTrace += "w"
            established =
                continuationFinallyValue(input + 30L) // before constant while assignment
            continuationTrace += "b"
            break
        }
        var pending: Long
        while (true) {
            if (input == 2L) {
                continuationTrace += "x"
                break
            }
            pending = 40L
            continuationTrace += "p"
            break
        }
        var conditional: Long
        while (input != 2L) {
            conditional = 99L
            continuationTrace += "q"
            break
        }
        val result = listOf(
            continuationFinallyValue(established + observed), // after constant while assignment
        ).sum()
        return "$result:$observed:$continuationTrace"
    }

    fun kotlin_closing_type_operands(enabled: Boolean): String {
        continuationTrace = ""
        var observed = 1L
        fun value(mark: String): Any {
            continuationTrace += mark
            observed += 2L
            return if (enabled) "ok" else 3L
        }
        val safe = ((
            value("s")
        )) as? String // closing safe cast type
        continuationTrace += "q"
        val tested = ((
            value("i")
        )) is String // closing positive test type
        val rejected = ((
            value("n")
        )) !is String // closing negative test type
        val hard = try {
            ((
                value("h")
            )) as String // closing checked cast type
        } catch (_: ClassCastException) {
            continuationTrace += "e"
            "caught"
        }
        val ordinary = value("o") is String // ordinary inline type control
        return "$safe:$tested:$rejected:$hard:$ordinary:$observed:$continuationTrace"
    }

    fun kotlin_grouped_type_operands(enabled: Boolean): String {
        continuationTrace = ""
        var observed = 1L
        fun value(mark: String): Any {
            continuationTrace += mark
            observed += 2L
            return if (enabled) "ok" else 3L
        }
        val safe = ((
            value("s")
        )) as?
            /* grouped safe cast type */ String
        val tested = ((value("i"))) is
            /* grouped positive test type */ String
        val rejected = (value("n") /* closing trivia */) !is
            /* grouped negative test type */ String
        val hard = try {
            (value("h")) as
                /* grouped checked cast type */ String
        } catch (_: ClassCastException) {
            continuationTrace += "e"
            "caught"
        }
        val optional = enabled && (((value("t"))) is
            /* grouped optional test type */ String)
        return "$safe:$tested:$rejected:$hard:$optional:$observed:$continuationTrace"
    }

    fun kotlin_grouped_operator_receivers(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var observed = 7L
        class Cell {
            var stored = 20L

            operator fun get(index: Int): Long {
                continuationTrace += "g"
                return stored + index
            }

            operator fun set(index: Int, value: Long) {
                continuationTrace += "s"
                stored = value - index
            }
        }

        val cell = Cell()
        fun board(mark: String): Cell {
            continuationTrace += mark
            return cell
        }

        fun index(mark: String, value: Int): Int {
            continuationTrace += mark
            return value
        }

        val member = ((
            continuationInfixValue("a", 10L)
        )) combine
            /* grouped receiver member */ (run { observed += 2L; continuationRangeEnd("b", observed) })
        val extension = ((continuationInfixValue("A", 30L) /* receiver trivia */)) `with offset`
            /* grouped receiver extension */ (
                run { observed += 4L; continuationRangeEnd("B", observed) }
            )
        val read = ((board("o")))[
            /* grouped receiver get */ (run { observed += 8L; index("i", 2) }),
        ]
        ((board("p") /* bracket receiver trivia */))[
            /* grouped receiver set */ (
                run { observed += 16L; index("j", 1) }
            ),
        ] = 53L
        val explicit = ((board("u"))).get(
            /* explicit grouped receiver dot call */ (index("v", 3))
        )
        return "$member:$extension:$read:${cell.stored}:$explicit:$observed:$continuationTrace"
    }

    fun kotlin_split_bound_references(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var observed = 1L
        class Target {
            fun act(): Long { continuationTrace += "f"; observed += 4L; return observed }
            val amount: Long get() { continuationTrace += "g"; observed += 8L; return observed }
        }
        fun receiver(mark: String): Target {
            continuationTrace += mark
            observed += 2L
            return Target()
        }
        val method = ((receiver("a")))::
            /* split bound method name */ act
        val property = (receiver("b"))::
            /* split bound property name */ amount
        return "${method()}:${property()}:${observed}:${continuationTrace}"
    }

    fun kotlin_split_class_references(enabled: Boolean): String {
        continuationTrace = ""
        if (!enabled) return "disabled:"
        var observed = 1L
        fun value(mark: String): Any {
            continuationTrace += mark
            observed += 2L
            return if (mark == "a") "text" else 8L
        }
        val first = ((value("a")))::
            /* split dynamic class name */ class
        val second = (value("b") /* cast source trivia */)::
            /* split second dynamic class name */ class
        val control = String::
            /* split static class control */ class
        return "${first == control}:${second == Long::class}:$observed:$continuationTrace"
    }

    fun kotlin_split_unbound_references(enabled: Boolean): String {
        continuationTrace = ""
        var observed = 1L
        if (!enabled) return "disabled:$observed"
        val top = ::
            /* split top-level function name */ debugReferenceTop
        observed += top(3L)
        continuationTrace += "t"
        val method = DebugReferenceSample::
            /* split unbound method name */ add
        observed += method(DebugReferenceSample(4L), 2L)
        continuationTrace += "m"
        val property = DebugReferenceSample::
            /* split unbound property name */ amount
        val factory = ::
            /* split constructor reference name */ DebugReferenceSample
        observed += property(factory(5L))
        continuationTrace += "p"
        val klass = kotlin.String::
            /* split unbound class name */ class
        val sameLine = DebugReferenceSample::amount // ordinary reference control
        return "$observed:$continuationTrace:${klass == String::class}:${sameLine(factory(8L))}"
    }

    fun kotlin_closing_reference_receivers(enabled: Boolean): String {
        continuationTrace = ""
        var observed = 1L
        if (!enabled) return "disabled:$observed"
        fun receiver(mark: String): DebugReferenceSample {
            continuationTrace += mark
            observed += 2L
            return DebugReferenceSample(observed)
        }
        val method = receiver(
            "m"
        )::add // closing receiver method
        observed += method(5L)
        val property = (receiver(
            "p"
        ))::amount // closing receiver property
        val value = property()
        observed += value
        val dynamic = receiver(
            "c"
        )::class // closing receiver class
        val control = receiver("s")::amount // single line receiver control
        return "$observed:$continuationTrace:${dynamic == DebugReferenceSample::class}:$value:${control()}"
    }

    fun kotlin_leading_reference_operators(enabled: Boolean): String {
        continuationTrace = ""
        var observed = 1L
        if (!enabled) return "disabled:$observed"
        fun receiver(mark: String): DebugReferenceSample {
            continuationTrace += mark
            observed += 2L
            return DebugReferenceSample(observed)
        }
        val method = (((receiver("a")))
            /* leading bound method operator */ ::add)
        observed += method(5L)
        val property = (DebugReferenceSample
            /* leading unbound property operator */ ::amount)
        observed += property(DebugReferenceSample(4L))
        continuationTrace += "u"
        val dynamic = ((receiver("d"))
            /* leading dynamic class operator */ ::class)
        val statik = (DebugReferenceSample
            /* leading static class operator */ ::class)
        val trailing = ((receiver("t"))::
            /* trailing bound operator control */ amount)
        val control = DebugReferenceSample::amount // same-line operator control
        return "$observed:$continuationTrace:${dynamic == statik}:${trailing()}:${control(DebugReferenceSample(6L))}"
    }

    fun kotlin_split_parameterized_references(enabled: Boolean): String {
        continuationTrace = ""
        var observed = 1L
        if (!enabled) return "disabled:$observed"
        val nested = List<List<String?>>::
            /* split parameterized method name */ isEmpty
        if (nested(emptyList())) observed += 2L
        continuationTrace += "n"
        val projected = List<*>::
            /* split projected property name */ size
        observed += projected(listOf(4L, 5L))
        continuationTrace += "p"
        val callback = DebugParameterizedReference<(Long) -> Long>::
            /* split functional type argument name */ read
        observed += callback(DebugParameterizedReference { it + 1L })(5L)
        continuationTrace += "f"
        val control = List<String>::size // ordinary parameterized reference control
        return "$observed:$continuationTrace:${control(listOf("x"))}"
    }

    fun kotlin_lowest_bit_divisor_continuations(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val intBits = if (mode == 2L) Int.MIN_VALUE else if (mode == 1L) 6 else 0
        val longBits = if (mode == 2L) Long.MIN_VALUE else intBits.toLong()
        val narrow = continuationModuleLowestIntBit(24, intBits) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "i"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // int lowest bit
            ).sum()
        }
        val wide = continuationModuleLowestLongBit(24L, longBits) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "l"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // long lowest bit
            ).sum()
        }
        val control = continuationModuleDifferentBitOperands(24L, longBits, 2L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // different bit control
            ).sum()
        }
        return "$narrow:$wide:$control:$calls:$continuationTrace" // after lowest bit calls
    }

    fun kotlin_offset_xor_divisor_continuations(mode: Long): String {
        continuationTrace = ""
        var calls = 0L
        val intBits = if (mode == 2L) Int.MIN_VALUE else if (mode == 1L) 6 else 0
        val longBits = if (mode == 2L) Long.MAX_VALUE else intBits.toLong()
        val narrow = continuationModuleOffsetIntXor(24, intBits) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "i"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // int offset xor
            ).sum()
        }
        val wide = continuationModuleOffsetLongXor(24L, longBits) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "l"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // long offset xor
            ).sum()
        }
        val control = continuationModuleDifferentOffsetXor(24L, longBits, 2L) { selected ->
            var delta = 2L
            listOf(
                run { continuationTrace += "c"; calls += 1L; delta += 5L; selected },
                continuationBoundedDivisorScalar(selected + calls + delta), // different xor control
            ).sum()
        }
        return "$narrow:$wide:$control:$calls:$continuationTrace" // after offset xor calls
    }

    fun kotlin_named_local_capture_shadow(observed: Long): String {
        continuationTrace = ""
        var count = 2L
        fun nested(observed: Long?): Long {
            continuationTrace += "i" // named local argument
            count += observed ?: 3L // captured counter
            return count
        }
        count += 5L
        val result = nested(if (observed == 1L) null else 9L)
        return "$observed:$count:$result:$continuationTrace" // restored engine argument
    }

    private operator fun ContinuationMemberAmount.plus(value: Long): ContinuationMemberAmount {
        continuationTrace += "p"
        if (value == -99L) error("private value addition body")
        return ContinuationMemberAmount(number + value)
    }

    private inline operator fun InlineContinuationMemberAmount.plus(value: Long): InlineContinuationMemberAmount {
        continuationTrace += "i" // inline value addition body
        return InlineContinuationMemberAmount(number + value)
    }

    fun kotlin_private_member_value_plus_frames(mode: Long): String {
        continuationTrace = ""
        var observed = 20L
        fun amount(): ContinuationMemberAmount {
            continuationTrace += "l"
            observed += 1L
            return ContinuationMemberAmount(8L)
        }
        fun right(tag: String, value: Long): Long {
            continuationTrace += tag
            observed += 1L
            if (mode == 2L && tag == "r") error("private value addition right")
            return value
        }
        val result = try {
            amount() +
                (/* private value addition grouped */ right("r", if (mode == 3L) -99L else 5L))
        } catch (failure: IllegalStateException) {
            check(failure.message == if (mode == 2L) "private value addition right" else "private value addition body")
            continuationTrace += "!"
            ContinuationMemberAmount(8L)
        }
        val explicit = result.plus((right("x", 2L))) // private explicit value addition
        return "${result.number}:${explicit.number}:$observed:$continuationTrace"
    }

    fun kotlin_private_member_value_plus_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val result = with(foreign) { ContinuationMemberAmount(8L) + 4L }
        val inlined = InlineContinuationMemberAmount(3L) + 5L
        return "${result.number}:${inlined.number}:$continuationTrace:${foreign.continuationTrace}" // value addition negative resume
    }

    private operator fun ContinuationMemberCell.plusAssign(value: Long) {
        continuationTrace += "m"
        if (value == -99L) error("private addition body")
        number += value
    }

    private inline operator fun InlineContinuationMemberCell.plusAssign(value: Long) {
        continuationTrace += "i" // inline assignment body
        number += value
    }

    fun kotlin_private_member_plusassign_frames(mode: Long): String {
        continuationTrace = ""
        var observed = 20L
        val cell = ContinuationMemberCell(8L)
        fun right(tag: String, value: Long): Long {
            continuationTrace += tag
            observed += 1L
            if (mode == 2L && tag == "r") error("private addition right")
            return value
        }
        try {
            cell +=
                (/* private assignment right */ right("r", if (mode == 3L) -99L else 5L))
        } catch (failure: IllegalStateException) {
            check(failure.message == if (mode == 2L) "private addition right" else "private addition body")
            continuationTrace += "!"
        }
        val after = cell.number
        cell.plusAssign((right("x", 2L))) // private explicit assignment
        return "$after:${cell.number}:$observed:$continuationTrace"
    }

    fun kotlin_private_member_plusassign_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val cell = ContinuationMemberCell(8L)
        with(foreign) { cell += 4L }
        val inlined = InlineContinuationMemberCell(3L)
        inlined += 5L
        return "${cell.number}:${inlined.number}:$continuationTrace:${foreign.continuationTrace}" // assignment negative resume
    }

    private operator fun ContinuationMemberCell.minusAssign(value: Long) {
        continuationTrace += "m"
        if (value == -99L) error("private minusAssign body")
        number -= value
    }

    private inline operator fun InlineContinuationMemberCell.minusAssign(value: Long) {
        continuationTrace += "i" // inline assignment body
        number -= value
    }

    fun kotlin_private_member_minusassign_frames(mode: Long): String {
        continuationTrace = ""
        var observed = 20L
        val cell = ContinuationMemberCell(8L)
        fun right(tag: String, value: Long): Long {
            continuationTrace += tag
            observed += 1L
            if (mode == 2L && tag == "r") error("private minusAssign right")
            return value
        }
        try {
            cell -=
                (/* private assignment right */ right("r", if (mode == 3L) -99L else 5L))
        } catch (failure: IllegalStateException) {
            check(failure.message == if (mode == 2L) "private minusAssign right" else "private minusAssign body")
            continuationTrace += "!"
        }
        val after = cell.number
        cell.minusAssign((right("x", 2L))) // private explicit assignment
        return "$after:${cell.number}:$observed:$continuationTrace"
    }

    fun kotlin_private_member_minusassign_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val cell = ContinuationMemberCell(8L)
        with(foreign) { cell -= 4L }
        val inlined = InlineContinuationMemberCell(3L)
        inlined -= 5L
        return "${cell.number}:${inlined.number}:$continuationTrace:${foreign.continuationTrace}" // assignment negative resume
    }

    private operator fun ContinuationMemberCell.timesAssign(value: Long) {
        continuationTrace += "m"
        if (value == -99L) error("private timesAssign body")
        number *= value
    }

    private inline operator fun InlineContinuationMemberCell.timesAssign(value: Long) {
        continuationTrace += "i" // inline assignment body
        number *= value
    }

    fun kotlin_private_member_timesassign_frames(mode: Long): String {
        continuationTrace = ""
        var observed = 20L
        val cell = ContinuationMemberCell(8L)
        fun right(tag: String, value: Long): Long {
            continuationTrace += tag
            observed += 1L
            if (mode == 2L && tag == "r") error("private timesAssign right")
            return value
        }
        try {
            cell *=
                (/* private assignment right */ right("r", if (mode == 3L) -99L else 5L))
        } catch (failure: IllegalStateException) {
            check(failure.message == if (mode == 2L) "private timesAssign right" else "private timesAssign body")
            continuationTrace += "!"
        }
        val after = cell.number
        cell.timesAssign((right("x", 2L))) // private explicit assignment
        return "$after:${cell.number}:$observed:$continuationTrace"
    }

    fun kotlin_private_member_timesassign_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val cell = ContinuationMemberCell(8L)
        with(foreign) { cell *= 4L }
        val inlined = InlineContinuationMemberCell(3L)
        inlined *= 5L
        return "${cell.number}:${inlined.number}:$continuationTrace:${foreign.continuationTrace}" // assignment negative resume
    }

    private operator fun ContinuationMemberCell.divAssign(value: Long) {
        continuationTrace += "m"
        if (value == -99L) error("private divAssign body")
        number /= value
    }

    private inline operator fun InlineContinuationMemberCell.divAssign(value: Long) {
        continuationTrace += "i" // inline assignment body
        number /= value
    }

    fun kotlin_private_member_divassign_frames(mode: Long): String {
        continuationTrace = ""
        var observed = 20L
        val cell = ContinuationMemberCell(8L)
        fun right(tag: String, value: Long): Long {
            continuationTrace += tag
            observed += 1L
            if (mode == 2L && tag == "r") error("private divAssign right")
            return value
        }
        try {
            cell /=
                (/* private assignment right */ right("r", if (mode == 3L) -99L else 5L))
        } catch (failure: IllegalStateException) {
            check(failure.message == if (mode == 2L) "private divAssign right" else "private divAssign body")
            continuationTrace += "!"
        }
        val after = cell.number
        cell.divAssign((right("x", 2L))) // private explicit assignment
        return "$after:${cell.number}:$observed:$continuationTrace"
    }

    fun kotlin_private_member_divassign_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val cell = ContinuationMemberCell(8L)
        with(foreign) { cell /= 4L }
        val inlined = InlineContinuationMemberCell(3L)
        inlined /= 5L
        return "${cell.number}:${inlined.number}:$continuationTrace:${foreign.continuationTrace}" // assignment negative resume
    }

    private operator fun ContinuationMemberCell.remAssign(value: Long) {
        continuationTrace += "m"
        if (value == -99L) error("private remAssign body")
        number %= value
    }

    private inline operator fun InlineContinuationMemberCell.remAssign(value: Long) {
        continuationTrace += "i" // inline assignment body
        number %= value
    }

    fun kotlin_private_member_remassign_frames(mode: Long): String {
        continuationTrace = ""
        var observed = 20L
        val cell = ContinuationMemberCell(8L)
        fun right(tag: String, value: Long): Long {
            continuationTrace += tag
            observed += 1L
            if (mode == 2L && tag == "r") error("private remAssign right")
            return value
        }
        try {
            cell %=
                (/* private assignment right */ right("r", if (mode == 3L) -99L else 5L))
        } catch (failure: IllegalStateException) {
            check(failure.message == if (mode == 2L) "private remAssign right" else "private remAssign body")
            continuationTrace += "!"
        }
        val after = cell.number
        cell.remAssign((right("x", 2L))) // private explicit assignment
        return "$after:${cell.number}:$observed:$continuationTrace"
    }

    fun kotlin_private_member_remassign_negative(): String {
        continuationTrace = ""
        val foreign = BreakStore()
        val cell = ContinuationMemberCell(8L)
        with(foreign) { cell %= 4L }
        val inlined = InlineContinuationMemberCell(3L)
        inlined %= 5L
        return "${cell.number}:${inlined.number}:$continuationTrace:${foreign.continuationTrace}" // assignment negative resume
    }

    fun kotlin_member_extension_compounds(mode: Long): String {
        continuationTrace = ""
        var observed = 200L
        fun amount(mark: String, number: Long): ContinuationMemberAmount {
            continuationTrace += mark
            observed += 1L
            return ContinuationMemberAmount(number)
        }
        fun delta(mark: String, number: Long): Long {
            continuationTrace += mark
            observed += 1L
            return number
        }
        if (mode == 1L) {
            val result = amount("a", 10L) +
                (/* member extension direct group */
                    delta("b", 5L)
                )
            return "${result.number}:$observed:$continuationTrace"
        }
        if (mode == 2L) {
            var value = amount("c", 12L)
            value +=
                (/* member extension local group */
                    if (mode == 2L) delta("d", 3L) else delta("e", 0L)
                )
            return "${value.number}:$observed:$continuationTrace"
        }
        if (mode == 3L) {
            val holder = ContinuationMemberHolder { mark ->
                continuationTrace += mark
                observed += 2L
            }
            fun owner(): ContinuationMemberHolder {
                continuationTrace += "o"
                observed += 1L
                return holder
            }
            owner().value +=
                (/* member extension property group */
                    delta("x", 5L)
                )
            return "${holder.stored.number}:$observed:$continuationTrace"
        }
        if (mode == 4L) {
            val cell = ContinuationMemberCell(8L)
            cell +=
                (/* member extension in-place group */
                    delta("y", 5L)
                )
            return "${cell.number}:$observed:$continuationTrace"
        }
        if (mode == 5L) {
            val result = amount("u", 7L).plus(
                (/* member extension explicit group */
                    delta("v", 4L)
                )
            )
            return "${result.number}:$observed:$continuationTrace"
        }
        if (mode == 6L) {
            val board = ContinuationMemberBoard { mark ->
                continuationTrace += mark
                observed += 2L
            }
            fun row(): Int {
                continuationTrace += "r"
                observed += 1L
                return 1
            }
            board[row()] +=
                (/* member extension indexed group */
                    delta("z", 5L)
                )
            return "${board.stored.number}:$observed:$continuationTrace"
        }
        return "disabled"
    }

    fun kotlin_stored_lambda_snapshot(mode: Long): String {
        continuationTrace = ""
        var observed = 300L
        val holder = ContinuationStoredLambda { privateMarker ->
            continuationTrace += privateMarker
            observed += 5L // stored lambda inner
            if (mode == 2L) throw IllegalStateException("fixture handled")
        }
        fun rhs(): Long {
            continuationTrace += "v"
            observed += 1L
            return 4L
        }
        val result = holder.recoveringValue +
            (/* stored lambda return group */
                rhs()
            )
        return "${result.number}:$observed:$continuationTrace"
    }
    private var foreignLambda: ((String, Callable) -> Unit)? = null

    fun kotlin_foreign_lambda_store(mode: Long): String {
        continuationTrace = ""
        var captured = 400L
        foreignLambda = { foreignMarker, nested ->
            continuationTrace += foreignMarker // unrelated lambda statement
            nested.callWith(captured)
            captured += 5L
            if (mode == 2L) throw IllegalStateException("fixture handled")
        }
        return "stored"
    }

    fun kotlin_foreign_lambda_invoke(mode: Long, nested: Callable): String {
        var invokerLocal = 500L
        val action = checkNotNull(foreignLambda)
        val holder = ContinuationStoredLambda { action(it, nested) }
        fun rhs(): Long {
            continuationTrace += "v"
            invokerLocal += mode
            return 4L
        }
        val result = holder.recoveringValue +
            (/* foreign lambda caller resumed group */
                rhs()
            )
        foreignLambda = null
        return "${result.number}:$invokerLocal:$continuationTrace"
    }

    fun kotlin_foreign_lambda_nested(value: Long): String {
        continuationTrace += "n" // actual nested engine frame
        return value.toString()
    }

    private var returningLambda: ((String, Callable) -> Long?)? = null

    fun kotlin_returning_lambda_store(mode: Long): String {
        continuationTrace = ""
        var captured = 40L
        returningLambda = value@{ foreignMarker, nested ->
            continuationTrace += foreignMarker // unrelated value lambda statement
            nested.callWith(captured)
            captured += 5L
            if (mode == 2L) throw IllegalStateException("fixture handled")
            if (mode == 3L) return@value null
            captured
        }
        return "stored-returning"
    }

    fun kotlin_returning_lambda_invoke(mode: Long, nested: Callable): String {
        var invokerLocal = 500L
        val action = checkNotNull(returningLambda)
        val chosen = try {
            action("q", nested) ?: -8L
        } catch (_: IllegalStateException) {
            -7L
        }
        fun rhs(): Long {
            continuationTrace += "v"
            invokerLocal += mode
            return 4L
        }
        val result = ContinuationMemberAmount(chosen) +
            (/* returning lambda caller resumed group */
                rhs()
            )
        returningLambda = null
        return "${result.number}:$invokerLocal:$continuationTrace"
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
    private var referenceSetterTrace = ""
    private var engineSetterObserved = false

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

    private var objectSetterTrace = ""

    private var borrowedObjectSetter: godot.scripting.GodotObject?
        get() = null
        set(objectInput) {
            objectSetterTrace += ":${objectInput?.isAlive == true}" // node setter object
        }

    private var concreteReferenceSetter: godot.api.LabelSettings?
        get() = null
        set(referenceInput) {
            referenceSetterTrace += ":${referenceInput?.isAlive == true}" // node setter ref
        }

    private var engineMainLoopSetter: godot.api.MainLoop?
        get() = null
        set(loopInput) {
            engineSetterObserved = loopInput?.isAlive == true // node setter loop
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
            borrowedObjectSetter = node2D // node setter call object
            node2D.name = "owner-still-live"
            node2D.name
        } finally {
            node2D.free()
            println("AUTHORED_CONDITIONS_FREED_NODE ${node2D.instanceId}")
        }
        borrowedObjectSetter = node2D // node setter call dead object
        borrowedObjectSetter = null // node setter call nil object
        val resource = godot.scripting.Godot.instantiateRef("LabelSettings", this)
        val reference = godot.api.LabelSettings.wrap(resource.instanceId)
        val referenceId = reference.instanceId
        try {
            println("AUTHORED_CONDITIONS_CONCRETE_REFERENCE $referenceId")
            concreteReferenceSetter = reference // node setter call ref
            check(resource.isAlive)
        } finally {
            resource.release()
        }
        check(!reference.isAlive)
        println("AUTHORED_CONDITIONS_CONCRETE_REFERENCE_FREED $referenceId")
        concreteReferenceSetter = reference // node setter call dead ref
        concreteReferenceSetter = null // node setter call nil ref
        val loop = checkNotNull(godot.api.Engine.getMainLoop())
        println("AUTHORED_CONDITIONS_CONCRETE_LOOP ${loop.instanceId}")
        engineMainLoopSetter = loop // node setter call loop
        check(loop.isAlive)
        val allReleased = !node.isAlive && !node2D.isAlive && !resource.isAlive
        return "$nodeSetterState:$node2DSetterState:$nameAfterStop$referenceSetterTrace:$engineSetterObserved:$allReleased:$nodeInput$objectSetterTrace" // node setter caller
    }

    fun kotlin_debug_collection_inspection(): String {
        var customReads = 0
        val liveList = listOf(7, null)
        val liveMap = linkedMapOf("plain" to 13, "optional" to null)
        val customList = object : AbstractList<Int>() {
            override val size: Int get() { customReads++; return 1 }
            override fun get(index: Int): Int { customReads++; return 5 }
            override fun toString(): String { customReads++; return "author list" }
        }
        val customMap = object : AbstractMap<String, Int>() {
            override val entries: Set<Map.Entry<String, Int>>
                get() { customReads++; return emptySet() }
            override fun toString(): String { customReads++; return "author map" }
        }
        val mixedList = arrayListOf<Any>(8, customList, customMap)
        val mixedMap = linkedMapOf<String, Any>("inner" to customList, "n" to 9)
        check(liveList.size + liveMap.size + mixedList.size + mixedMap.size == 9)
        return customReads.toString() // ordinary collection debugger stop
    }

    fun kotlin_debug_text_builder_boundaries(): String {
        var authorReads = 0
        val exact = StringBuilder("β".repeat(4096))
        val oversized = StringBuilder("x".repeat(4097))
        val malformed = StringBuilder().append('\uD800')
        val custom: CharSequence = object : CharSequence {
            override val length: Int get() { authorReads++; return 1 }
            override fun get(index: Int): Char { authorReads++; return 'z' }
            override fun subSequence(startIndex: Int, endIndex: Int): CharSequence { authorReads++; return "z" }
            override fun toString(): String { authorReads++; return "custom" }
        }
        val nested = listOf(StringBuilder("雪"), StringBuilder("β"))
        val tuple = Triple(StringBuilder("雪\uFEFFβ"), arrayOf(StringBuilder("応")), mapOf("part" to StringBuilder("ok")))
        val tooMuch = Pair(StringBuilder("a".repeat(4095)), StringBuilder("ββ"))
        val invalidTuple = Pair(custom, 7)
        val malformedArray = arrayOf(StringBuilder().append('\uD800'))
        val bom = StringBuilder("\uFEFFhead")
        val bomArray = arrayOf(bom)
        val plainText = "雪\uFEFFβ"
        val plainNul = "before\u0000after"
        val plainBom = "\uFEFFstart"
        val plainOversized = "β".repeat(4097)
        val unpaired = '\uD800'
        val brokenTexts = listOf("valid", plainNul)
        val brokenTuple = Pair(plainBom, 7)
        val plainMixed = Pair(plainText, arrayOf("🙂"))
        val validNames = listOf(godot.scripting.StringName(plainText), godot.scripting.NodePath("Root/雪:属性"))
        val invalidName = godot.scripting.StringName(plainNul)
        val invalidPath = godot.scripting.NodePath(plainBom)
        val tooLongPath = godot.scripting.NodePath(plainOversized)
        val invalidPacked = godot.scripting.PackedStringArray(listOf("intact", plainNul))
        val invalidDynamicPacked = godot.scripting.PackedArray.strings(listOf("intact", plainBom))
        val oversizePacked = godot.scripting.PackedStringArray(listOf(plainOversized))
        val invalidKey = Pair(mapOf(plainBom to 7), 8)
        val packedLimits = listOf(
            godot.scripting.PackedArray.bytes(listOf(0L, 255L)),
            godot.scripting.PackedArray.int32(listOf(Int.MIN_VALUE.toLong(), Int.MAX_VALUE.toLong())),
            godot.scripting.PackedArray.float32(listOf(1.25, Double.NEGATIVE_INFINITY)),
        )
        val badByte = godot.scripting.PackedArray.bytes(listOf(255L, 256L))
        val badInt = godot.scripting.PackedArray.int32(listOf(Int.MIN_VALUE.toLong() - 1L))
        val badFloat = godot.scripting.PackedArray.float32(listOf(Double.MAX_VALUE))
        val badVector = godot.scripting.PackedVector2Array(listOf(godot.scripting.Vector2(Double.MAX_VALUE, 0.0)))
        val packedOverflow = Pair(badFloat, 7)
        check(packedLimits.size == 3 && badByte.size == 2 && badInt.size == 1 &&
            badVector.values.size == 1 && packedOverflow.second == 7)
        check(validNames.size == 2 && invalidName.text == plainNul && invalidPath.path == plainBom &&
            tooLongPath.path == plainOversized && invalidPacked.values.size == 2 && invalidDynamicPacked.size == 2 &&
            oversizePacked.values.size == 1 && invalidKey.second == 8)
        check(plainNul.length == 12 && plainOversized.length == 4097 && unpaired.isSurrogate() &&
            brokenTexts.size == 2 && brokenTuple.second == 7 && plainMixed.first == plainText)
        check(custom !== exact && tuple.first.length == 3 && tooMuch.second.length == 2 &&
            invalidTuple.second == 7 && malformedArray.size == 1 && bomArray.size == 1)
        return "$authorReads:${exact.length}:${oversized.length}:${malformed.length}:${nested.size}" // debug StringBuilder boundary locals
    }

    fun kotlin_debug_signed_range_boundaries(): String {
        val exact = Long.MIN_VALUE..(Long.MIN_VALUE + 63)
        val fullSpan = Long.MIN_VALUE..Long.MAX_VALUE
        val empty = 5L..4L
        val descending = 5 downTo 1 step 2
        val nearMax = (Long.MAX_VALUE - 4)..Long.MAX_VALUE step 2L
        val nested = listOf(1..2, 5L downTo 1L step 2L)
        check(fullSpan.first == Long.MIN_VALUE && nearMax.last == Long.MAX_VALUE)
        return "${exact.count()}:${empty.isEmpty()}:${descending.count()}:${nested.size}" // debug signed range boundary locals
    }

    fun kotlin_debug_char_unsigned_range_boundaries(): String {
        val characters = 'β' downTo 'α'
        val exact = 0u..63u
        val unsigned = UInt.MAX_VALUE downTo (UInt.MAX_VALUE - 4u) step 2
        val longLimit = Long.MAX_VALUE.toULong()
        val longValues = (longLimit - 2uL)..longLimit
        val overflow = longLimit..(longLimit + 1uL)
        val fullSpan = UInt.MIN_VALUE..UInt.MAX_VALUE
        val malformed = '\uD800'..'\uD801'
        val empty = 5uL..4uL
        val nested = listOf('雪'..'雪', 9uL downTo 5uL step 2L)
        check(overflow.last == longLimit + 1uL && fullSpan.last == UInt.MAX_VALUE)
        return "${characters.first}:${exact.count()}:${unsigned.count()}:${empty.isEmpty()}:${nested.size}" // debug char and unsigned range boundary locals
    }

    fun kotlin_debug_floating_range_boundaries(): String {
        var reads = 0
        val closedFloat = 1.25f..2.5f
        val closedDouble = -3.5..-1.25
        val openFloat = 2.25f..<3.5f
        val openDouble = 0.125..<0.125
        val nonfinite = 1.5..Double.POSITIVE_INFINITY
        val nested = listOf(5.5..4.25, 2.25..<2.5)
        val custom = object : ClosedFloatingPointRange<Double> {
            override val start: Double get() { reads++; return 1.0 }
            override val endInclusive: Double get() { reads++; return 2.0 }
            override fun lessThanOrEquals(a: Double, b: Double): Boolean { reads++; return a <= b }
        }
        val tuple = Triple(1..3, 1.25f..<2.75f, listOf('a'..'b'))
        val array = arrayOf(-1.25..2.5, 5u downTo 1u step 2)
        val oversizedArray = arrayOf(0..64)
        val unavailableTuple = Pair(custom, 7)
        val packedTuple = Triple(
            godot.scripting.PackedArray.int64(listOf(Long.MIN_VALUE, 9007199254740995L)),
            godot.scripting.PackedStringArray(listOf("雪", "")),
            mapOf("coords" to godot.scripting.PackedVector2Array(listOf(godot.scripting.Vector2(3.0, 4.0)))),
        )
        val packedArray = arrayOf(godot.scripting.PackedArray.strings(listOf("alpha", "β")))
        val oversizedPacked = Pair(godot.scripting.PackedInt64Array(List(63) { it.toLong() }), 7)
        val oversizedPackedText = arrayOf(godot.scripting.PackedStringArray(listOf("x".repeat(4097))))
        val setTuple = Triple(linkedSetOf(9L, 2L, 5L), setOf("雪"), mapOf("empty" to emptySet<Int>()))
        val setArray = arrayOf(linkedSetOf(3..4, 7..8))
        val oversizedSet = Pair(linkedSetOf(*Array(63) { it }), 7)
        val customSet = object : Set<Int> by emptySet() {
            override val size: Int get() { reads++; return 0 }
            override fun iterator(): Iterator<Int> { reads++; return emptySet<Int>().iterator() }
        }
        val rejectedSet = Pair(customSet, 7)
        check(setTuple.first.size == 3 && setArray.size == 1 && oversizedSet.second == rejectedSet.second)
        check(packedTuple.first.size == 2 && packedArray.size == 1 &&
            oversizedPacked.first.values.last() == 62L && oversizedPackedText.size == 1)
        check(tuple.first.first == 1 && array.size == 2 && oversizedArray.size == 1 && unavailableTuple.second == 7)
        check(custom !== closedDouble && nonfinite.endInclusive == Double.POSITIVE_INFINITY)
        return "$reads:${1.25f in closedFloat}:${-1.25 in closedDouble}:${3.5f in openFloat}:${openDouble.isEmpty()}:${nested.size}" // debug floating range boundary locals
    }

    private var scalarContainerSteps = 0
    private var customDebugContainerReads = 0
    private var mutateDebugContainer = false

    private var scalarListFixture: List<Int?>?
        get() = null
        set(listInput) {
            scalarContainerSteps++ // collection setter list before
            if (mutateDebugContainer) (listInput as MutableList<Int?>)[0] = 91
            scalarContainerSteps++ // collection setter list after
        }

    private var scalarMapFixture: Map<String, String?>?
        get() = null
        set(mapInput) {
            scalarContainerSteps++ // collection setter map before
            if (mutateDebugContainer) (mapInput as MutableMap<String, String?>)["first"] = "after"
            scalarContainerSteps++ // collection setter map after
        }

    private var nestedListFixture: List<List<Int>>?
        get() = null
        set(nestedInput) {
            scalarContainerSteps += if (nestedInput == null) 0 else 1 // collection setter nested
        }

    fun kotlin_debug_scalar_collection_setter_arguments(): String {
        val list = arrayListOf(7, null)
        val map = linkedMapOf("first" to "初", "optional" to null)
        mutateDebugContainer = true
        scalarListFixture = list // collection setter call list live
        scalarMapFixture = map // collection setter call map live
        mutateDebugContainer = false
        check(list == listOf(91, null) && map["first"] == "after")
        scalarListFixture = emptyList() // collection setter call list empty
        scalarListFixture = null // collection setter call list nil
        scalarListFixture = ArrayList(List(65) { it }) // collection setter call list many
        val customList = object : AbstractList<Int?>() {
            override val size: Int get() { customDebugContainerReads++; return 1 }
            override fun get(index: Int): Int? { customDebugContainerReads++; return 5 }
        }
        scalarListFixture = customList // collection setter call list custom
        scalarMapFixture = emptyMap() // collection setter call map empty
        scalarMapFixture = linkedMapOf("x".repeat(4097) to "value") // collection setter call map long
        val customMap = object : AbstractMap<String, String?>() {
            override val entries: Set<Map.Entry<String, String?>>
                get() { customDebugContainerReads++; return emptySet() }
        }
        scalarMapFixture = customMap // collection setter call map custom
        nestedListFixture = listOf(listOf(5)) // collection setter call nested
        return "$scalarContainerSteps:$customDebugContainerReads" // collection setter caller
    }

    private var mixedSnapshotSteps = 0
    private var mixedSnapshotCallbacks = 0
    private var mutateMixedSnapshot = false

    private var mixedSnapshotFixture: List<Map<String, Any?>>?
        get() = null
        set(records) {
            mixedSnapshotSteps++ // mixed debug setter open
            if (mutateMixedSnapshot) {
                (records!!.first() as MutableMap<String, Any?>)["n"] = 41L
            }
            mixedSnapshotSteps++ // mixed debug setter close
        }

    private var typedSnapshotFixture: Map<String, List<Int?>>?
        get() = null
        set(grouped) {
            check(grouped == null || grouped.size == 1) // mixed debug typed setter
        }

    fun kotlin_debug_mixed_setter_snapshots(): String {
        mixedSnapshotSteps = 0
        mixedSnapshotCallbacks = 0
        val first = linkedMapOf<String, Any?>("n" to 7L, "flags" to arrayListOf(true, null))
        mutateMixedSnapshot = true
        mixedSnapshotFixture = arrayListOf(first) // mixed debug live call
        mutateMixedSnapshot = false
        check(first["n"] == 41L)
        typedSnapshotFixture = linkedMapOf("cells" to listOf(5, null)) // mixed debug typed call
        mixedSnapshotFixture = null // mixed debug null call
        mixedSnapshotFixture = emptyList() // mixed debug empty call
        val custom = object : AbstractList<Int>() {
            override val size: Int get() { mixedSnapshotCallbacks++; return 1 }
            override fun get(index: Int): Int { mixedSnapshotCallbacks++; return 5 }
            override fun toString(): String { mixedSnapshotCallbacks++; return "unexpected" }
        }
        mixedSnapshotFixture = arrayListOf(linkedMapOf("value" to custom)) // mixed debug custom call
        val cycle = linkedMapOf<String, Any?>()
        cycle["self"] = cycle
        mixedSnapshotFixture = arrayListOf(cycle) // mixed debug cycle call
        mixedSnapshotFixture = arrayListOf(linkedMapOf("value" to ArrayList(List(63) { 1 }))) // mixed debug budget call
        mixedSnapshotFixture = arrayListOf(linkedMapOf("value" to "x".repeat(4096))) // mixed debug text call
        val unknown = object {
            override fun toString(): String { mixedSnapshotCallbacks++; return "unexpected" }
        }
        mixedSnapshotFixture = arrayListOf(linkedMapOf("value" to unknown)) // mixed debug unknown call
        return "$mixedSnapshotSteps:$mixedSnapshotCallbacks" // mixed debug caller
    }

    private var packedSetterCount = 0

    private var packedByteFixture: godot.scripting.PackedByteArray?
        get() = null
        set(byteInput) {
            packedSetterCount += byteInput?.values?.size ?: 0 // packed setter byte
        }

    private var packedInt32Fixture: godot.scripting.PackedInt32Array?
        get() = null
        set(int32Input) {
            packedSetterCount += int32Input?.values?.size ?: 0 // packed setter int32
        }

    private var packedInt64Fixture: godot.scripting.PackedInt64Array?
        get() = null
        set(int64Input) {
            packedSetterCount += int64Input?.values?.size ?: 0 // packed setter int64
        }

    private var packedFloat32Fixture: godot.scripting.PackedFloat32Array?
        get() = null
        set(float32Input) {
            packedSetterCount += float32Input?.values?.size ?: 0 // packed setter float32
        }

    private var packedFloat64Fixture: godot.scripting.PackedFloat64Array?
        get() = null
        set(float64Input) {
            packedSetterCount += float64Input?.values?.size ?: 0 // packed setter float64
        }

    private var packedStringFixture: godot.scripting.PackedStringArray?
        get() = null
        set(stringInput) {
            packedSetterCount += stringInput?.values?.size ?: 0 // packed setter string
        }

    private var packedVector2Fixture: godot.scripting.PackedVector2Array?
        get() = null
        set(vector2Input) {
            packedSetterCount += vector2Input?.values?.size ?: 0 // packed setter vector2
        }

    private var packedVector3Fixture: godot.scripting.PackedVector3Array?
        get() = null
        set(vector3Input) {
            packedSetterCount += vector3Input?.values?.size ?: 0 // packed setter vector3
        }

    private var packedVector4Fixture: godot.scripting.PackedVector4Array?
        get() = null
        set(vector4Input) {
            packedSetterCount += vector4Input?.values?.size ?: 0 // packed setter vector4
        }

    private var packedColorFixture: godot.scripting.PackedColorArray?
        get() = null
        set(colorInput) {
            packedSetterCount += colorInput?.values?.size ?: 0 // packed setter color
        }

    fun kotlin_debug_packed_setter_arguments(): Long {
        packedByteFixture = godot.scripting.PackedByteArray(listOf(1u, 255u)) // packed setter call byte
        packedInt32Fixture = godot.scripting.PackedInt32Array(listOf(-2147483647, 2147483647)) // packed setter call int32
        packedInt64Fixture = godot.scripting.PackedInt64Array(listOf(-4294967297L, 4294967297L)) // packed setter call int64
        packedFloat32Fixture = godot.scripting.PackedFloat32Array(listOf(1.25f, -2.5f)) // packed setter call float32
        packedFloat64Fixture = godot.scripting.PackedFloat64Array(listOf(1.25, -2.5)) // packed setter call float64
        packedStringFixture = godot.scripting.PackedStringArray(listOf("编辑", "quote")) // packed setter call string
        packedVector2Fixture = godot.scripting.PackedVector2Array(listOf(godot.scripting.Vector2(1.0, 2.0), godot.scripting.Vector2(3.0, 4.0))) // packed setter call vector2
        packedVector3Fixture = godot.scripting.PackedVector3Array(listOf(godot.scripting.Vector3(1.0, 2.0, 3.0), godot.scripting.Vector3(4.0, 5.0, 6.0))) // packed setter call vector3
        packedVector4Fixture = godot.scripting.PackedVector4Array(listOf(godot.scripting.Vector4(1.0, 2.0, 3.0, 4.0), godot.scripting.Vector4(5.0, 6.0, 7.0, 8.0))) // packed setter call vector4
        packedColorFixture = godot.scripting.PackedColorArray(listOf(godot.scripting.Color(0.25, 0.5, 0.75, 1.0), godot.scripting.Color(1.0, 0.75, 0.5, 0.25))) // packed setter call color
        packedStringFixture = godot.scripting.PackedStringArray(listOf("x".repeat(4097))) // packed setter call text bound
        packedInt64Fixture = godot.scripting.PackedInt64Array(List(65) { it.toLong() }) // packed setter call size bound
        packedInt64Fixture = godot.scripting.PackedInt64Array(emptyList()) // packed setter call empty
        packedInt64Fixture = null // packed setter call nil
        return packedSetterCount.toLong() // packed setter caller
    }

    private var callableSetterTrace = ""
    private var releaseCallableAfterStop = false

    private var callableSetterFixture: Callable?
        get() = null
        set(callableInput) {
            callableSetterTrace += ":${callableInput?.isValid() == true}" // callable setter before
            if (releaseCallableAfterStop) check(callableInput?.release() == true)
            callableSetterTrace += ":${callableInput?.isValid() == true}" // callable setter after
        }

    fun kotlin_debug_callable_probe_target(value: Long) {
        hits += value
    }

    fun kotlin_debug_callable_setter_arguments(incoming: Callable): String {
        val callableInput = 89L
        val foreign = BreakStore()
        foreign.callableSetterFixture = null
        callableSetterFixture = null // callable setter call nil
        callableSetterFixture = incoming // callable setter call borrowed
        check(incoming.isValid())
        val retained = incoming.retainFor(this)
        val handed = godot.scripting.Godot.makeCallable(this, "debug setter") { hits++ }
        try {
            releaseCallableAfterStop = true
            callableSetterFixture = retained // callable setter call retained
            check(!retained.isValid() && incoming.isValid())
            releaseCallableAfterStop = false
            callableSetterFixture = retained // callable setter call stale
            releaseCallableAfterStop = true
            callableSetterFixture = handed // callable setter call handout
            check(!handed.isValid())
        } finally {
            releaseCallableAfterStop = false
            retained.release()
            handed.release()
        }
        return "$callableSetterTrace:$callableInput:$hits" // callable setter caller
    }

    private var signalSetterOwner: godot.scripting.RefCounted? = null
    private var signalSetterTrace = ""

    private var signalSetterFixture: godot.scripting.GodotSignal?
        get() = null
        set(signalInput) {
            signalSetterTrace += ":before=${signalInput?.isNull == false}" // signal setter before
            signalSetterOwner?.let { owner ->
                check(owner.referenceCount == 1L)
                check(owner.release())
            }
            signalSetterOwner = null
            signalSetterTrace += ":after=${signalInput?.isNull == false}" // signal setter after
        }

    fun kotlin_debug_signal_setter_arguments(): String {
        val signalInput = 97L
        val other = BreakStore()
        other.signalSetterFixture = null
        signalSetterFixture = null // signal setter call nil
        val owner = godot.scripting.Godot.instantiateRef("Resource", this)
        val id = owner.instanceId
        try {
            signalSetterOwner = owner
            println("AUTHORED_CONDITIONS_SIGNAL_OWNER $id")
            signalSetterFixture = godot.scripting.GodotSignal.of(owner, "changed") // signal setter call owner
            check(!owner.ownsReference && !owner.isAlive)
            println("AUTHORED_CONDITIONS_SIGNAL_OWNER_FREED $id")
        } finally {
            signalSetterOwner = null
            owner.release()
        }
        val released = !owner.isAlive
        return "$signalSetterTrace:$released:$signalInput" // signal setter caller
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

    private var topLevelExtensionRaw = 0L

    fun readTopLevelExtensionFixture(): Long = topLevelExtensionRaw * 10L

    fun writeTopLevelExtensionFixture(value: Long) {
        topLevelExtensionRaw = value
    }

    fun kotlin_debug_top_level_extension_accessors(): String {
        val callerLocal = 71L
        val foreign = BreakStore()
        foreign.topLevelExtensionFixture = 2L
        val foreignResult = foreign.topLevelExtensionFixture
        topLevelExtensionFixture = 7L // top-level extension call setter
        val result = topLevelExtensionFixture // top-level extension call getter
        val nullable: BreakStore? = this
        val nullableResult = nullable.nullableTopLevelExtensionFixture // top-level extension call nullable getter
        nullable.nullableTopLevelExtensionFixture = 8L // top-level extension call nullable setter
        val updated = readTopLevelExtensionFixture()
        val foreignNullable: BreakStore? = foreign
        val foreignNullableResult = foreignNullable.nullableTopLevelExtensionFixture
        foreignNullable.nullableTopLevelExtensionFixture = 6L
        val foreignUpdated = foreign.readTopLevelExtensionFixture()
        val none: BreakStore? = null
        val missing = none.nullableTopLevelExtensionFixture
        nullTopLevelExtensionWrite = 0L
        none.nullableTopLevelExtensionFixture = 3L
        val scalar = 9L.scalarTopLevelExtensionFixture
        return "$result:$foreignResult:$nullableResult:$updated:$foreignNullableResult:$foreignUpdated:" +
            "$missing:$nullTopLevelExtensionWrite:$scalar:$callerLocal" // top-level extension caller
    }

    fun kotlin_debug_inline_top_level_extension_accessors(): String {
        val callerLocal = 73L
        val foreign: BreakStore? = BreakStore()
        foreign.inlineTopLevelFixture = 2L
        val foreignResult = foreign.inlineTopLevelFixture
        val active: BreakStore? = this
        active.inlineTopLevelFixture = 7L // inline top-level call setter
        val result = active.inlineTopLevelFixture // inline top-level call getter
        val absent: BreakStore? = null
        absent.inlineTopLevelFixture = 8L
        val nullResult = absent.inlineTopLevelFixture
        val sameObject = inlineTopLevelObject === this
        return "$result:$foreignResult:$nullResult:$nullTopLevelExtensionWrite:$sameObject:$callerLocal" // inline top-level caller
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

    private var vectorExtensionTrace = 0L

    private var godot.scripting.Vector2i.vectorExtensionOffset: Long
        get() {
            val xPart = x.toLong() * 10L // value extension getter
            return xPart + y + vectorExtensionTrace // value extension getter step
        }
        set(entered) {
            val yPart = y.toLong() // value extension setter
            vectorExtensionTrace = x.toLong() * 100L + yPart * 10L + entered
        }

    private val godot.scripting.Color?.colorExtensionAlpha: Long
        get() {
            return this?.let { (it.a * 100.0).toLong() } ?: -1L // value extension nullable
        }

    private fun valueExtensionForeign(vector: godot.scripting.Vector2i): Long {
        vector.vectorExtensionOffset = 4L
        return vector.vectorExtensionOffset
    }

    fun kotlin_debug_value_member_extensions(): String {
        val point = godot.scripting.Vector2i(3, 7)
        val foreignResult = BreakStore().valueExtensionForeign(point)
        point.vectorExtensionOffset = 8L // value extension set invoke
        val result = point.vectorExtensionOffset // value extension get invoke
        val none: godot.scripting.Color? = null
        val absent = none.colorExtensionAlpha // value extension null invoke
        val tint = godot.scripting.Color(0.25, 0.5, 0.75, 0.5)
        val present = tint.colorExtensionAlpha // value extension tint invoke
        return "$result:$foreignResult:$absent:$present:$vectorExtensionTrace" // value extension caller
    }

    private var backingWriteTrace = ""
    private var backingWriteThrows = false

    private var backingWriteFixture = 2L
        set(replaced) {
            if (replaced == 0L) {
                field = 2L
                return
            }
            val prior = field
            field =
                markBackingWrite("A", prior + replaced) // backing write simple
            field = // backing write conditional owner
                if (replaced > 0L) { // backing write conditional
                    markBackingWrite("B", field * 2L)
                } else {
                    markBackingWrite("C", field - 1L)
                }
            field =
                try { // backing write try
                    if (backingWriteThrows) throw IllegalStateException("backing field fixture")
                    markBackingWrite("D", field + 1L)
                } finally {
                    backingWriteTrace += "F"
                }
            backingWriteTrace += if (field > 0L) "E" else "X"
        }

    private fun markBackingWrite(mark: String, value: Long): Long {
        backingWriteTrace += mark
        return value
    }

    fun kotlin_debug_backing_field_writes(throwing: Boolean): String {
        val foreign = BreakStore()
        foreign.backingWriteFixture = 1L
        val foreignValue = foreign.backingWriteFixture
        backingWriteFixture = 0L
        backingWriteTrace = ""
        backingWriteThrows = throwing
        val caught = try {
            backingWriteFixture = if (throwing) -3L else 3L // backing write invoke
            false
        } catch (_: IllegalStateException) {
            true
        } finally {
            backingWriteThrows = false
        }
        return "$backingWriteTrace:$backingWriteFixture:$foreignValue:$caught" // backing write caller
    }

    private var compoundWriteTrace = ""
    private var compoundWriteThrows = false

    private var compoundWriteValue = 2L
        set(replaced) {
            if (replaced == 0L) {
                field = 2L
                return
            }
            field +=
                ( // compound backing plus
                    if (replaced > 0L) markCompoundWrite("A", replaced)
                    else markCompoundWrite("a", -replaced)
                )
            field -=
                ( // compound backing minus
                    try { markCompoundWrite("B", 2L) } finally { compoundWriteTrace += "F" }
                )
            field *=
                ( // compound backing times
                    markCompoundWrite("C", 3L)
                )
            field /= // compound backing divide owner
                ( // compound backing divide
                    if (compoundWriteThrows) throw IllegalStateException("compound field fixture")
                    else markCompoundWrite("D", 2L)
                )
            field %=
                ( // compound backing remainder
                    markCompoundWrite("E", 5L)
                )
        }

    private var compoundWriteCounter = BackingCompoundCounter(0L) { compoundWriteTrace += it }
        set(incoming) {
            field = incoming
            field +=
                ( // compound backing in place
                    if (field.value > 0L) markCompoundWrite("U", 4L)
                    else markCompoundWrite("Z", 0L)
                )
        }

    private fun markCompoundWrite(mark: String, value: Long): Long {
        compoundWriteTrace += mark
        return value
    }

    fun kotlin_debug_backing_field_compounds(throwing: Boolean): String {
        val foreign = BreakStore()
        foreign.compoundWriteValue = 4L
        val foreignValue = foreign.compoundWriteValue
        compoundWriteValue = 0L
        compoundWriteTrace = ""
        compoundWriteThrows = throwing
        val caught = try {
            compoundWriteValue = if (throwing) -5L else 5L // compound backing invoke
            false
        } catch (_: IllegalStateException) {
            true
        } finally {
            compoundWriteThrows = false
        }
        compoundWriteCounter = BackingCompoundCounter(20L) { compoundWriteTrace += it } // compound backing invoke in place
        return "$compoundWriteTrace:$compoundWriteValue:$foreignValue:${compoundWriteCounter.value}:$caught" // compound backing caller
    }

    private var updateWriteTrace = ""
    private var updateWriteValue = 10L
        set(replaced) {
            field = replaced
            val grown = (++ // backing update prefix increment owner
                field) // backing update prefix increment
            val prior = field-- // backing update post decrement
            val reduced = (-- // backing update prefix decrement owner
                field) // backing update prefix decrement
            val old = field++ // backing update post increment
            updateWriteTrace = "$grown:$prior:$reduced:$old" // backing update result
        }

    fun kotlin_debug_backing_field_updates(): String {
        val foreign = BreakStore()
        foreign.updateWriteValue = 20L
        val foreignValue = foreign.updateWriteValue
        updateWriteValue = 10L // backing update invoke
        return "$updateWriteTrace:$updateWriteValue:$foreignValue" // backing update caller
    }

    private var inlineMathOrigin = godot.scripting.Vector2i(1, 2)
    private var inlineMathThrows = false
    private var inlineMathTint: godot.scripting.Color? = null

    private var inlineCameraOffset: godot.scripting.Vector2i
        inline get() {
            val xPosition = inlineMathOrigin.x.toLong() + 1L // inline math getter
            return godot.scripting.Vector2i(xPosition.toInt(), inlineMathOrigin.y) // inline math step
        }
        inline set(offset) {
            val previous = inlineMathOrigin.x.toLong()
            val nextX = previous + offset.x // inline math setter
            if (inlineMathThrows) throw IllegalStateException("inline math fixture")
            inlineMathOrigin = godot.scripting.Vector2i(nextX.toInt(), inlineMathOrigin.y + offset.y)
        }

    private val inlineMaterialTint: godot.scripting.Color?
        inline get() =
            inlineMathTint // inline math tint

    fun kotlin_debug_inline_math_accessors(throwing: Boolean): String {
        inlineMathOrigin = godot.scripting.Vector2i(1, 2)
        inlineMathTint = if (throwing) null else godot.scripting.Color(0.25, 0.5, 0.75, 0.5)
        val foreign = BreakStore()
        foreign.inlineCameraOffset = godot.scripting.Vector2i(10, 20)
        val foreignValue = foreign.inlineCameraOffset
        inlineMathThrows = throwing
        val caught = try {
            inlineCameraOffset = godot.scripting.Vector2i(3, 7) // inline math write
            false
        } catch (_: IllegalStateException) {
            true
        } finally {
            inlineMathThrows = false
        }
        val point = inlineCameraOffset // inline math read
        val tint = inlineMaterialTint // inline math read tint
        return "${point.x}:${point.y}:${foreignValue.x}:${foreignValue.y}:${tint?.a ?: -1.0}:$caught" // inline math caller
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

    private var inlineVectorExtensionTrace = godot.scripting.Vector2i(0, 0)

    private var godot.scripting.Vector2i.inlineVectorExtensionFixture: godot.scripting.Vector2i
        inline get() {
            val base = x.toLong() + y
            check(base == 10L) // inline value extension getter
            return godot.scripting.Vector2i(x + inlineVectorExtensionTrace.x, y + inlineVectorExtensionTrace.y)
        }
        inline set(entered) {
            val delta = entered.x.toLong() - x
            inlineVectorExtensionTrace = godot.scripting.Vector2i(delta.toInt(), y + entered.y) // inline value extension setter
        }

    private val godot.scripting.Color?.inlineColorExtensionFixture: Long
        inline get() =
            this?.let { (it.a * 100.0).toLong() } ?: -1L // inline value extension nullable

    private fun callInlineValueExtensionAsForeign(point: godot.scripting.Vector2i): godot.scripting.Vector2i {
        point.inlineVectorExtensionFixture = godot.scripting.Vector2i(5, 1)
        return point.inlineVectorExtensionFixture
    }

    fun kotlin_debug_inline_value_member_extensions(): String {
        val assigned = 97L
        val point = godot.scripting.Vector2i(3, 7)
        val foreign = BreakStore().callInlineValueExtensionAsForeign(point)
        point.inlineVectorExtensionFixture = godot.scripting.Vector2i(2, 9) // inline value extension set invoke
        val result = point.inlineVectorExtensionFixture // inline value extension get invoke
        val none: godot.scripting.Color? = null
        val absent = none.inlineColorExtensionFixture // inline value extension null invoke
        val tint: godot.scripting.Color? = godot.scripting.Color(0.25, 0.5, 0.75, 0.5)
        val present = tint.inlineColorExtensionFixture // inline value extension tint invoke
        return "${result.x}:${result.y}:${foreign.x}:${foreign.y}:$absent:$present:$assigned" // inline value extension caller
    }

    private var objectExtensionTrace = 0L

    private var godot.api.Sprite2D.objectExtensionFixture: Long
        get() {
            val result = objectExtensionTrace
            check(isAlive) // object extension getter
            return result
        }
        set(entered) {
            val live = isAlive
            objectExtensionTrace = entered // object extension setter
            free()
            check(live && !isAlive) // object extension released
        }

    private val godot.api.LabelSettings?.inlineReferenceExtensionFixture: Long
        inline get() =
            if (this?.isAlive == true) 17L else -1L // object extension reference

    private fun readForeignReferenceFixture(reference: godot.api.LabelSettings): Long =
        reference.inlineReferenceExtensionFixture

    fun kotlin_debug_object_member_extensions(): String {
        val node = godot.scripting.Godot.instantiate2D("Sprite2D")
        val nodeWrapper = godot.api.Sprite2D.wrap(node.instanceId)
        nodeWrapper.objectExtensionFixture = 31L // object extension set invoke
        check(!node.isAlive)

        val second = godot.scripting.Godot.instantiate2D("Sprite2D")
        val secondWrapper = godot.api.Sprite2D.wrap(second.instanceId)
        val observed = try {
            secondWrapper.objectExtensionFixture // object extension get invoke
        } finally {
            second.free()
        }

        val resource = godot.scripting.Godot.instantiateRef("LabelSettings", this)
        val reference = godot.api.LabelSettings.wrap(resource.instanceId)
        val foreign = BreakStore().readForeignReferenceFixture(reference)
        val live = try {
            reference.inlineReferenceExtensionFixture // object extension live invoke
        } finally {
            resource.release()
        }
        check(!reference.isAlive)
        val dead = reference.inlineReferenceExtensionFixture // object extension dead invoke
        val none: godot.api.LabelSettings? = null
        val absent = none.inlineReferenceExtensionFixture // object extension nil invoke
        return "$observed:$live:$dead:$absent:$foreign" // object extension caller
    }

    var visibleInlineState = 4L

    var visibleInlinePublic: Long
        inline get() {
            val published = visibleInlineState + 2L
            check(published >= 0L) // visible inline public getter
            return published
        }
        inline set(newValue) {
            val doubled = newValue * 2L
            visibleInlineState = doubled // visible inline public setter
        }

    private var visibleInlineVectorValue = godot.scripting.Vector2i(0, 0)

    internal var godot.scripting.Vector2i.visibleInlineVector: godot.scripting.Vector2i
        inline get() {
            val base = x.toLong() + y
            check(base == 10L) // visible inline internal getter
            return godot.scripting.Vector2i(x + visibleInlineVectorValue.x, y + visibleInlineVectorValue.y)
        }
        inline set(entered) {
            val delta = (entered.x - x).toLong()
            visibleInlineVectorValue = godot.scripting.Vector2i(delta.toInt(), y + entered.y) // visible inline internal setter
        }

    fun kotlin_debug_visible_inline_accessors(): String {
        val foreign = BreakStore()
        foreign.visibleInlinePublic = 7L
        val foreignValue = foreign.visibleInlinePublic
        visibleInlinePublic = 21L // visible inline public set invoke
        val observed = visibleInlinePublic // visible inline public get invoke
        val point = godot.scripting.Vector2i(3, 7)
        point.visibleInlineVector = godot.scripting.Vector2i(2, 9) // visible inline internal set invoke
        val vector = point.visibleInlineVector // visible inline internal get invoke
        visibleInlineState = -5L
        val caught = try {
            visibleInlinePublic // visible inline throws invoke
            false
        } catch (_: IllegalStateException) {
            true
        } finally {
            visibleInlineState = observed - 2L
        }
        return "$observed:$foreignValue:${vector.x}:${vector.y}:$caught:$visibleInlineState" // visible inline caller
    }

    protected var protectedInlineNode: godot.scripting.Node?
        inline get() {
            val observed = visibleInlineState
            check(observed >= 0L) // inline structured node get
            return null
        }
        inline set(nodeInput) {
            val wasAlive = nodeInput?.isAlive == true
            check(wasAlive || nodeInput == null) // inline structured node before
            nodeInput?.free()
            check(nodeInput?.isAlive != true) // inline structured node after
        }

    var publicInlineValues: MutableList<Map<String, Any?>>?
        inline get() {
            val observed = visibleInlineState
            check(observed in 0L..9L) // inline structured collection get
            return arrayListOf(mapOf("count" to observed))
        }
        inline set(values) {
            val count = values?.size ?: 0
            check(count in 0..1) // inline structured collection before
            values?.clear()
            visibleInlineState += count.toLong() // inline structured collection after
        }

    fun kotlin_debug_inline_structured_accessors(concrete: Boolean): String {
        visibleInlineState = 4L
        val foreign = BreakStore()
        foreign.protectedInlineNode = null
        foreign.publicInlineValues = null
        val node = if (concrete) godot.scripting.Godot.instantiate("Node") else null
        val records: MutableList<Map<String, Any?>>? =
            if (concrete) arrayListOf(mapOf("count" to 7, "flags" to listOf(true, null))) else null
        protectedInlineNode = node // inline structured call node
        val absent = protectedInlineNode // inline structured read node
        publicInlineValues = records // inline structured call collection
        val group = publicInlineValues // inline structured read collection
        return "${node?.isAlive != true}:${absent == null}:${records?.size ?: -1}:${group?.first()?.get("count")}" // inline structured caller
    }

    private var MutableList<Map<String, Any?>>?.inlineContainerReceiver: Long
        inline get() {
            val rows = this?.size ?: -1
            check(rows >= -1) // collection receiver get
            return rows.toLong()
        }
        inline set(limit) {
            val before = this?.size ?: -1
            check(limit >= 0L) // collection receiver before
            this?.clear()
            check(this?.isEmpty() != false) // collection receiver after
        }

    private val godot.scripting.PackedInt32Array.packedReceiverCount: Long
        get() {
            val count = values.size
            check(count >= 0) // collection receiver packed
            return count.toLong()
        }

    fun kotlin_debug_container_accessor_receivers(mode: String): String {
        var suspectReads = 0
        val suspect = object : AbstractList<Int>() {
            override val size: Int get() {
                suspectReads++
                return 1
            }
            override fun get(index: Int): Int {
                suspectReads++
                return index
            }
        }
        val rows: MutableList<Map<String, Any?>>? = when (mode) {
            "live" -> arrayListOf(mapOf("number" to 3, "values" to listOf(5, null)))
            "custom" -> arrayListOf(mapOf("values" to suspect))
            "budget" -> arrayListOf(mapOf("values" to List(70) { it }))
            else -> null
        }
        val original = rows.inlineContainerReceiver // collection receiver read
        rows.inlineContainerReceiver = 7L // collection receiver write
        val packed = godot.scripting.PackedInt32Array(listOf(-27, 0, 19))
        val count = packed.packedReceiverCount // collection receiver read packed
        return "$original:${rows?.size ?: -1}:$count:$suspectReads" // collection receiver caller
    }

    fun kotlin_debug_complex_lambda_headers(): String {
        val evaluate: ((Long) -> Long, Pair<Long, Long>) -> Long = {
            compute: (Long) -> Long,
            operands: Pair<Long, Long> ->
            val total = operands.first + operands.second
            compute(total) // complex lambda header function argument
        }
        val computed = evaluate({ value -> value + 7L }, 3L to 5L)
        val destructured = listOf(2L to 5L, 7L to 1L).sumOf {
            (
                first,
                second
            ): Pair<Long, Long> ->
            val total = first + second
            total * 2L // complex lambda header destructuring
        }
        return "$computed:$destructured" // complex lambda header caller
    }

    private var storedTuples: ((Pair<Long?, String>, Triple<Long, Boolean?, Double>?) -> String)? = null

    fun kotlin_debug_store_tuple_callback(): String {
        storedTuples = {
            pair: Pair<Long?, String>,
            triple: Triple<Long, Boolean?, Double>? ->
            val amount = (pair.first ?: 0L) + (triple?.first ?: 0L)
            check(amount >= 0L) // tuple callback stop
            if (pair.second == "throw") error("tuple fixture")
            "$amount:${pair.second}:${triple?.second}:${triple?.third}"
        }
        return "stored"
    }

    fun kotlin_debug_invoke_tuple_callback(mode: String): String {
        val active = checkNotNull(storedTuples)
        val reply = try {
            active((if (mode == "nil") null else 3L) to mode,
                   if (mode == "nil") null else Triple(6L, null, 0.25)) // tuple callback call
        } catch (_: IllegalStateException) {
            "recovered"
        }
        return reply // tuple callback caller
    }

    fun kotlin_debug_clear_tuple_callback(): String {
        storedTuples = null
        return "cleared"
    }

    private var storedMathTuple:
        ((Triple<godot.scripting.Vector2i?, Pair<godot.scripting.Vector2i, String>, Pair<Long, godot.scripting.Color?>>?, String) -> String)? = null

    fun kotlin_debug_store_math_tuple_callback(): String {
        storedMathTuple = {
            sample: Triple<godot.scripting.Vector2i?, Pair<godot.scripting.Vector2i, String>, Pair<Long, godot.scripting.Color?>>?,
            mode: String ->
            val total = (sample?.first?.x ?: 0) + (sample?.second?.first?.y ?: 0) +
                ((sample?.third?.second?.a ?: 0.0) * 10.0).toLong()
            check(total >= 0L) // math tuple callback stop
            if (mode == "throw") error("math tuple fixture")
            "$mode:$total"
        }
        return "stored"
    }

    fun kotlin_debug_invoke_math_tuple_callback(mode: String): String {
        val active = checkNotNull(storedMathTuple)
        val sample = if (mode == "nil") null else Triple(
            godot.scripting.Vector2i(3, 5),
            godot.scripting.Vector2i(7, 11) to if (mode == "budget") "x".repeat(4100) else "caption",
            4L to godot.scripting.Color(0.25, 0.5, 0.75, 0.5),
        )
        val reply = try {
            active(sample, mode) // math tuple callback call
        } catch (failure: IllegalStateException) {
            check(failure.message == "math tuple fixture")
            "recovered"
        }
        return reply // math tuple callback caller
    }

    fun kotlin_debug_clear_math_tuple_callback(): String {
        storedMathTuple = null
        return "cleared"
    }

    private var storedAnyObject: ((godot.scripting.GodotObject?, Boolean) -> Int)? = null

    fun kotlin_debug_store_general_object_callback(): String {
        storedAnyObject = { source: godot.scripting.GodotObject?, fail: Boolean ->
            val alias = source
            val before = alias != null && godot.binding.NodeAccess.isAlive(alias.instanceId)
            check(before || alias?.instanceId in listOf(null, 0L)) // general object callback before
            if (before && alias != null) godot.binding.NodeAccess.destroy(alias.instanceId)
            check(alias == null || !godot.binding.NodeAccess.isAlive(alias.instanceId)) // general object callback after
            if (fail) error("object callback fixture")
            if (before) 1 else 0
        }
        return "stored"
    }

    fun kotlin_debug_invoke_general_object_callback(mode: String): String {
        val payload = when (mode) {
            "plain", "throw" -> godot.api.ClassDB.instantiate(godot.scripting.StringName("Object")) as godot.scripting.GodotObject
            "unattached" -> object : godot.scripting.GodotObject() {
                override val isAlive: Boolean get() = error("debugger read an author property")
            }
            else -> null
        }
        val held = checkNotNull(storedAnyObject)
        val reply = try {
            held(payload, mode == "throw") // general object callback call
        } catch (failure: IllegalStateException) {
            check(failure.message == "object callback fixture")
            -1
        } finally {
            if (payload != null && godot.binding.NodeAccess.isAlive(payload.instanceId))
                godot.binding.NodeAccess.destroy(payload.instanceId)
        }
        return "$reply:${payload == null || !godot.binding.NodeAccess.isAlive(payload.instanceId)}" // general object callback caller
    }

    fun kotlin_debug_clear_general_object_callback(): String {
        storedAnyObject = null
        return "cleared"
    }

    private var detachedMathNodeCallback:
        ((godot.scripting.Vector2i, godot.scripting.Color?, godot.scripting.Node?) -> Long)? = null

    fun kotlin_debug_store_typed_math_callback(throwing: Boolean): String {
        val bias = 40L
        detachedMathNodeCallback = { point: godot.scripting.Vector2i, tint: godot.scripting.Color?, node: godot.scripting.Node? ->
            val tintAlias = tint
            val amount = bias + point.x - point.y + (tintAlias?.let { (it.a * 100.0).toLong() } ?: 5L) +
                if (node?.isAlive == true) 1L else 0L
            check(amount > 0L) // typed callback before
            node?.free()
            check(node?.isAlive != true) // typed callback after
            if (throwing) throw IllegalStateException("typed callback fixture")
            amount
        }
        return "stored-math"
    }

    fun kotlin_debug_invoke_typed_math_callback(withNode: Boolean): String {
        val callerLocal = 91L
        val action = checkNotNull(detachedMathNodeCallback)
        val node = if (withNode) godot.scripting.Godot.instantiate("Node") else null
        val result = try {
            action(godot.scripting.Vector2i(3, 7), if (withNode) godot.scripting.Color(0.25, 0.5, 0.75, 0.5) else null, node) // typed callback invoke
        } catch (_: IllegalStateException) {
            -1L
        } finally {
            if (node?.isAlive == true) node.free()
        }
        return "$result:$callerLocal:${node?.isAlive != true}" // typed callback caller
    }

    fun kotlin_debug_clear_typed_math_callback(): String {
        detachedMathNodeCallback = null
        return "cleared-math"
    }

    private var storedDestructured: ((Pair<Long, Long>, Boolean) -> Long)? = null

    fun kotlin_debug_store_destructured_callback(): String {
        storedDestructured = {
            (left, right): Pair<Long, Long>,
            fail: Boolean ->
            val total = left * 10L + right
            check(total >= 0L) // stored destructured callback before
            if (fail) error("destructured fixture")
            total
        }
        return "stored"
    }

    fun kotlin_debug_invoke_destructured_callback(fail: Boolean): String {
        val active = checkNotNull(storedDestructured)
        val reply = try {
            active(6L to 9L, fail) // stored destructured callback call
        } catch (failure: IllegalStateException) {
            check(failure.message == "destructured fixture")
            -1L
        }
        return "$reply" // stored destructured callback caller
    }

    fun kotlin_debug_clear_destructured_callback(): String {
        storedDestructured = null
        return "cleared"
    }

    private var storedColoredTuple: ((Triple<Long, String, godot.scripting.Color?>) -> Double)? = null

    fun kotlin_debug_store_colored_tuple(): String {
        storedColoredTuple = {
            (index, _, tint): Triple<Long, String, godot.scripting.Color?> ->
            val alpha = tint?.a ?: 0.0
            check(index >= 0L && alpha >= 0.0) // colored tuple stop
            index.toDouble() + alpha
        }
        return "stored"
    }

    fun kotlin_debug_invoke_colored_tuple(live: Boolean): String {
        val active = checkNotNull(storedColoredTuple)
        val tint = if (live) godot.scripting.Color(0.25, 0.5, 0.75, 0.5) else null
        val reply = active(Triple(6L, "not a debugger variable", tint)) // colored tuple call
        return "$reply" // colored tuple caller
    }

    fun kotlin_debug_clear_colored_tuple(): String {
        storedColoredTuple = null
        return "cleared"
    }

    private var storedMathRows:
        ((MutableList<Map<String, godot.scripting.Vector2i?>>?, Boolean) -> Int)? = null

    fun kotlin_debug_store_math_rows(): String {
        storedMathRows = { rows: MutableList<Map<String, godot.scripting.Vector2i?>>?, fail: Boolean ->
            val rowCount = rows?.size ?: 0
            check(rowCount >= 0) // math rows before
            rows?.clear()
            check(rows?.isEmpty() != false) // math rows after
            if (fail) error("math rows fixture")
            rowCount
        }
        return "stored"
    }

    fun kotlin_debug_invoke_math_rows(mode: String): String {
        var customReads = 0
        val custom = object : AbstractMap<String, godot.scripting.Vector2i?>() {
            override val entries: Set<Map.Entry<String, godot.scripting.Vector2i?>>
                get() {
                    customReads++
                    error("author map must not be inspected")
                }
        }
        val rows: MutableList<Map<String, godot.scripting.Vector2i?>>? = when (mode) {
            "nil" -> null
            "custom" -> arrayListOf(custom)
            "budget" -> ArrayList(List(65) { mapOf("axis" to godot.scripting.Vector2i(3, 5)) })
            else -> arrayListOf(linkedMapOf("axis" to godot.scripting.Vector2i(3, 5), "optional" to null))
        }
        val applyRows = checkNotNull(storedMathRows)
        val reply = try {
            applyRows(rows, mode == "throw") // math rows call
        } catch (failure: IllegalStateException) {
            check(failure.message == "math rows fixture")
            -1
        }
        return "$reply:${rows?.size ?: -1}:$customReads" // math rows caller
    }

    fun kotlin_debug_clear_math_rows(): String {
        storedMathRows = null
        return "cleared"
    }

    private var storedZeroArguments: (() -> Long)? = null
    private var storedImplicitArgument: ((Long) -> Long)? = null

    fun kotlin_debug_store_zero_arguments(explicit: Boolean): String {
        if (explicit) {
            storedZeroArguments = { ->
                val stamp = 7L
                check(stamp == 7L) // zero callback explicit
                stamp
            }
        } else {
            storedZeroArguments = {
                val stamp = 11L
                check(stamp == 11L) // zero callback bare
                if (!explicit) error("zero callback fixture")
                stamp
            }
        }
        return "stored"
    }

    fun kotlin_debug_invoke_zero_arguments(): String {
        val action = checkNotNull(storedZeroArguments)
        val reply = try {
            action() // zero callback call
        } catch (failure: IllegalStateException) {
            check(failure.message == "zero callback fixture")
            -1L
        }
        return "$reply" // zero callback caller
    }

    fun kotlin_debug_clear_zero_arguments(): String {
        storedZeroArguments = null
        return "cleared"
    }

    fun kotlin_debug_store_implicit_argument(): String {
        storedImplicitArgument = {
            val score = it * 4L
            check(score % 4L == 0L) // implicit callback stop
            if (it < 0L) error("implicit callback fixture")
            score
        }
        return "stored"
    }

    fun kotlin_debug_invoke_implicit_argument(value: Long): String {
        val action = checkNotNull(storedImplicitArgument)
        val reply = try {
            action(value) // implicit callback call
        } catch (failure: IllegalStateException) {
            check(failure.message == "implicit callback fixture")
            -1L
        }
        return "$reply" // implicit callback caller
    }

    fun kotlin_debug_clear_implicit_argument(): String {
        storedImplicitArgument = null
        return "cleared"
    }

    private var detachedContainerCallback:
        ((MutableList<Map<String, Any?>>?, Map<String, List<Int?>>, godot.scripting.PackedInt32Array) -> Int)? = null

    fun kotlin_debug_store_container_callback(throwing: Boolean): String {
        detachedContainerCallback = {
            payload: MutableList<Map<String, Any?>>?,
            groups: Map<String, List<Int?>>,
            metrics: godot.scripting.PackedInt32Array ->
            val n = payload?.size ?: 0
            check(n >= 0) // container callback before
            payload?.clear()
            check(payload?.size != n || n == 0) // container callback after
            if (throwing) throw IllegalStateException("container callback fixture")
            n + groups.size + metrics.values.size
        }
        return "stored-containers"
    }

    fun kotlin_debug_invoke_container_callback(mode: String): String {
        var customReads = 0
        val custom = object : AbstractList<Int>() {
            override val size: Int get() {
                customReads++
                return 1
            }
            override fun get(index: Int): Int {
                customReads++
                return index
            }
        }
        val cycle = linkedMapOf<String, Any?>()
        cycle["cycle"] = cycle
        val payload: MutableList<Map<String, Any?>>? = when (mode) {
            "live", "throw" -> arrayListOf(mapOf("n" to 7, "flags" to listOf(true, null)))
            "custom" -> arrayListOf(mapOf("custom" to custom))
            "cycle" -> arrayListOf(cycle)
            "budget" -> arrayListOf(mapOf("oversize" to ArrayList(List(65) { 1 })))
            else -> null
        }
        val groups = linkedMapOf("cells" to listOf(5, null))
        val metrics = godot.scripting.PackedInt32Array(listOf(-2, 9))
        val callback = checkNotNull(detachedContainerCallback)
        val result = try {
            callback(payload, groups, metrics) // container callback invoke
        } catch (_: IllegalStateException) {
            -1
        }
        return "$result:${payload?.size ?: -1}:$customReads" // container callback caller
    }

    fun kotlin_debug_clear_container_callback(): String {
        detachedContainerCallback = null
        return "cleared-containers"
    }

    private var storedMixedSnapshots:
        ((Pair<MutableList<godot.scripting.Vector2i>, Map<String, godot.scripting.Color?>>?,
        List<Pair<Long, godot.scripting.Vector2i?>>, Boolean) -> Int)? = null

    fun kotlin_debug_store_mixed_snapshots(): String {
        storedMixedSnapshots = {
            pack: Pair<MutableList<godot.scripting.Vector2i>, Map<String, godot.scripting.Color?>>?,
            tags: List<Pair<Long, godot.scripting.Vector2i?>>,
            fail: Boolean ->
            val count = pack?.first?.size ?: 0
            check(count >= 0) // mixed snapshot callback before
            pack?.first?.clear()
            check(pack?.first?.isEmpty() != false) // mixed snapshot callback after
            if (fail) error("mixed snapshot fixture")
            count + tags.size
        }
        return "stored"
    }

    fun kotlin_debug_invoke_mixed_snapshots(mode: String): String {
        var customReads = 0
        val custom = object : AbstractMap<String, godot.scripting.Color?>() {
            override val entries: Set<Map.Entry<String, godot.scripting.Color?>>
                get() {
                    customReads++
                    error("author map must not be read")
                }
        }
        val tint = godot.scripting.Color(0.25, 0.5, 0.75, 0.5)
        val rows = if (mode == "budget") ArrayList(List(40) { godot.scripting.Vector2i(3, 5) })
            else arrayListOf(godot.scripting.Vector2i(3, 5), godot.scripting.Vector2i(7, 9))
        val palette = when (mode) {
            "custom" -> custom
            "budget" -> (0 until 30).associate { "entry$it" to tint }
            else -> linkedMapOf("tint" to tint, "optional" to null)
        }
        val pack = if (mode == "nil") null else rows to palette
        val tags = arrayListOf(7L to godot.scripting.Vector2i(1, 2), 9L to null)
        val active = checkNotNull(storedMixedSnapshots)
        val reply = try {
            active(pack, tags, mode == "throw") // mixed snapshot callback call
        } catch (failure: IllegalStateException) {
            check(failure.message == "mixed snapshot fixture")
            -1
        }
        return "$reply:${pack?.first?.size ?: -1}:$customReads" // mixed snapshot callback caller
    }

    private var valueReceiverTrace = ""

    private inline val godot.scripting.NodePath.nativeDebugSocket: godot.scripting.StringName
        get() {
            val pathLength = path.length
            check(pathLength > 0) // native value accessor path
            return godot.scripting.StringName("socket:$path")
        }

    private inline val godot.scripting.StringName.nativeDebugPath: godot.scripting.NodePath
        get() {
            val nameLength = text.length
            check(nameLength > 0) // native value accessor label
            return godot.scripting.NodePath("route/$text")
        }

    private inline var godot.scripting.RID.nativeDebugOwner: godot.scripting.NodePath
        get() = godot.scripting.NodePath(valueReceiverTrace)
        set(value) {
            val description = if (isValid) "live" else "invalid"
            check(value.path.isNotEmpty()) // native value accessor shape
            valueReceiverTrace += "$description:${value.path};"
        }

    fun kotlin_debug_native_value_accessors(): String {
        valueReceiverTrace = ""
        val base = godot.scripting.NodePath("root/socket")
        val name = base.nativeDebugSocket // native value accessor read path
        val route = name.nativeDebugPath // native value accessor read name
        val shape = godot.api.PhysicsServer2D.circleShapeCreate()
        try {
            check(shape.isValid)
            println("AUTHORED_CONDITIONS_RID_ALLOCATED ${shape.id}")
            shape.nativeDebugOwner = route // native value accessor set live
        } finally {
            godot.api.PhysicsServer2D.freeRid(shape)
            println("AUTHORED_CONDITIONS_RID_RELEASED ${shape.id}")
        }
        godot.scripting.RID(0L).nativeDebugOwner = godot.scripting.NodePath("fallback") // native value accessor set invalid
        return valueReceiverTrace // native value accessor caller
    }

    private var nativeValueCallback: (godot.scripting.NodePath.(
        godot.scripting.StringName?, godot.scripting.RID,
        Pair<godot.scripting.StringName, godot.scripting.NodePath?>,
    ) -> Int)? = null

    fun kotlin_debug_store_native_values(): String {
        nativeValueCallback = { name, token, route ->
            val score = (if (path.isNotEmpty()) 1 else 0) + (if (name != null) 2 else 0) +
                (if (token.isValid) 4 else 0) + (if (route.second != null) 8 else 0)
            check(score > 0) // native value callback stop
            score
        }
        return "stored"
    }

    fun kotlin_debug_invoke_native_values(): String {
        val callback = nativeValueCallback ?: return "cleared"
        val base = godot.scripting.NodePath("/root/World:transform:origin")
        val anchor = godot.scripting.StringName("socket/next")
        val allocated = godot.api.PhysicsServer2D.circleShapeCreate()
        check(allocated.isValid)
        val initialized = try {
            godot.api.PhysicsServer2D.shapeSetData(allocated, 11.0)
            println("AUTHORED_CONDITIONS_RID_ALLOCATED ${allocated.id}")
            val route = anchor to godot.scripting.NodePath("route/branch:socket")
            base.callback(godot.scripting.StringName("层级/ready"), allocated, route) // native value callback live
        } finally {
            godot.api.PhysicsServer2D.freeRid(allocated)
            println("AUTHORED_CONDITIONS_RID_RELEASED ${allocated.id}")
        }
        val invalid = base.callback(null, godot.scripting.RID(0L), anchor to null) // native value callback invalid
        return "$initialized:$invalid" // native value callback caller
    }

    fun kotlin_debug_clear_native_values(): String {
        nativeValueCallback = null
        return "cleared"
    }

    private var fixedArrayCallback: (IntArray.(Array<Pair<godot.scripting.Vector2i, String?>>, BooleanArray) -> Int)? = null

    fun kotlin_debug_store_fixed_arrays(): String {
        fixedArrayCallback = { rows, flags ->
            var amount = this[0] + (rows.firstOrNull()?.first?.x ?: 0) + if (flags[0]) 1 else 0
            check(amount > 0) // fixed array callback before
            this[0] = 20
            if (rows.isNotEmpty()) rows[0] = godot.scripting.Vector2i(99, 99) to "changed"
            flags[0] = !flags[0]
            amount += this[0] // fixed array callback after
            amount
        }
        return "stored"
    }

    fun kotlin_debug_invoke_fixed_arrays(mode: String): String {
        val callback = fixedArrayCallback ?: return "cleared"
        val ints = intArrayOf(2, 5)
        val rows = Array(if (mode == "budget") 24 else 2) { i -> godot.scripting.Vector2i(i + 3, 9) to null as String? }
        val flags = booleanArrayOf(true, false)
        val result = ints.callback(rows, flags) // fixed array callback call
        return "$result:${ints[0]}:${rows[0].first.x}:${flags[0]}" // fixed array callback caller
    }

    fun kotlin_debug_clear_fixed_arrays(): String {
        fixedArrayCallback = null
        return "cleared"
    }

    private var unsignedArrayCallback: (UIntArray.(UShortArray, UByteArray) -> Long)? = null

    fun kotlin_debug_store_unsigned_arrays(): String {
        unsignedArrayCallback = { shorts, bytes ->
            var amount = this[0].toLong() + shorts[0].toLong() + bytes[0].toLong()
            check(amount > 0L) // unsigned array callback before
            this[0] = 11u
            shorts[0] = 17u
            bytes[0] = 23u
            amount += this[0].toLong() // unsigned array callback after
            amount
        }
        return "stored"
    }

    fun kotlin_debug_invoke_unsigned_arrays(mode: String): String {
        val callback = unsignedArrayCallback ?: return "cleared"
        val ints = uintArrayOf(UInt.MAX_VALUE, 5u)
        val shorts = UShortArray(if (mode == "budget") 65 else 2) { UShort.MAX_VALUE }
        val bytes = ubyteArrayOf(UByte.MAX_VALUE, 0u)
        val result = ints.callback(shorts, bytes) // unsigned array callback call
        return "$result:${ints[0]}:${shorts[0]}:${bytes[0]}" // unsigned array callback caller
    }

    fun kotlin_debug_clear_unsigned_arrays(): String {
        unsignedArrayCallback = null
        return "cleared"
    }

    private var unsignedLongArrayCallback: (ULongArray.(ULongArray) -> Long)? = null

    fun kotlin_debug_store_unsigned_longs(): String {
        unsignedLongArrayCallback = { values ->
            var amount = 7L
            check(values[0] == 0uL) // unsigned long array callback before
            this[0] = 13uL
            values[0] = 1uL shl 63
            amount += 1L // unsigned long array callback after
            amount
        }
        return "stored"
    }

    fun kotlin_debug_invoke_unsigned_longs(mode: String): String {
        val callback = unsignedLongArrayCallback ?: return "cleared"
        val wide = 1uL shl 63
        val receiver = ulongArrayOf(ULong.MAX_VALUE, wide, wide - 1uL)
        val values = if (mode == "budget") ULongArray(65) else ulongArrayOf(0uL, wide - 1uL, ULong.MAX_VALUE)
        val result = receiver.callback(values) // unsigned long array callback call
        return "$result:${receiver[0]}:${values[0]}" // unsigned long array callback caller
    }

    fun kotlin_debug_clear_unsigned_longs(): String {
        unsignedLongArrayCallback = null
        return "cleared"
    }

    private var packedReceiverCallback: (godot.scripting.PackedInt64Array.(godot.scripting.PackedVector2Array) -> Long)? = null

    fun kotlin_debug_store_packed_receiver(): String {
        packedReceiverCallback = { points ->
            var amount = points.values[0].x.toLong() + points.values[1].y.toLong()
            check(values[0] == Long.MIN_VALUE) // packed receiver callback before
            amount += 1L // packed receiver callback after
            amount
        }
        return "stored"
    }

    fun kotlin_debug_invoke_packed_receiver(mode: String): String {
        val callback = packedReceiverCallback ?: return "cleared"
        val receiver = godot.scripting.PackedInt64Array(
            if (mode == "budget") List(65) { Long.MIN_VALUE }
            else listOf(Long.MIN_VALUE, 9007199254740993L, Long.MAX_VALUE),
        )
        val points = godot.scripting.PackedVector2Array(
            listOf(godot.scripting.Vector2(3.0, 9.0), godot.scripting.Vector2(5.0, 4.0)),
        )
        val result = receiver.callback(points) // packed receiver callback call
        return "$result:${receiver.values.size}:${points.values.size}" // packed receiver callback caller
    }

    fun kotlin_debug_clear_packed_receiver(): String {
        packedReceiverCallback = null
        return "cleared"
    }

    fun kotlin_debug_clear_mixed_snapshots(): String {
        storedMixedSnapshots = null
        return "cleared"
    }

    private var storedPsiCallback: ((Long) -> Long)? = null

    fun kotlin_debug_store_psi_callback(mode: String): String {
        if (mode == "escaped") {
            storedPsiCallback = { `phase-key`: Long ->
                val changed = `phase-key` + 1L
                check(changed > 0L) // PSI callback explicit escaped
                changed
            }
        } else {
            storedPsiCallback = { require(it != 0L)
                val changed = it * 3L
                check(changed > 0L) // PSI callback inline implicit
                changed
            }
        }
        return "stored"
    }

    fun kotlin_debug_invoke_psi_callback(value: String): String {
        val active = checkNotNull(storedPsiCallback)
        val reply = active(value.toLong()) // PSI callback call
        return "$reply" // PSI callback caller
    }

    fun kotlin_debug_clear_psi_callback(): String {
        storedPsiCallback = null
        return "cleared"
    }

    private var storedBorrowedReceiver: (godot.scripting.GodotObject.(Boolean) -> Long)? = null
    private var storedMathReceiver: (godot.scripting.Color.() -> Double)? = null

    fun kotlin_debug_store_object_receiver_callback(): String {
        storedBorrowedReceiver = { fail: Boolean ->
            val valid = godot.binding.NodeAccess.isAlive(instanceId)
            check(valid) // stored object receiver before
            godot.binding.NodeAccess.destroy(instanceId)
            check(!godot.binding.NodeAccess.isAlive(instanceId)) // stored object receiver after
            if (fail) error("object receiver fixture")
            9L
        }
        return "stored"
    }

    fun kotlin_debug_invoke_object_receiver_callback(fail: Boolean): String {
        val active = checkNotNull(storedBorrowedReceiver)
        val instance = godot.api.ClassDB.instantiate(godot.scripting.StringName("Object")) as godot.scripting.GodotObject
        val reply = try {
            active(instance, fail) // stored object receiver call
        } catch (failure: IllegalStateException) {
            check(failure.message == "object receiver fixture")
            -1L
        } finally {
            if (godot.binding.NodeAccess.isAlive(instance.instanceId)) godot.binding.NodeAccess.destroy(instance.instanceId)
        }
        return "$reply:${!godot.binding.NodeAccess.isAlive(instance.instanceId)}" // stored object receiver caller
    }

    fun kotlin_debug_clear_object_receiver_callback(): String {
        storedBorrowedReceiver = null
        return "cleared"
    }

    fun kotlin_debug_store_math_receiver_callback(): String {
        storedMathReceiver = {
            val sum = r + a
            check(sum >= 0.0) // stored math receiver stop
            sum
        }
        return "stored"
    }

    fun kotlin_debug_invoke_math_receiver_callback(): String {
        val active = checkNotNull(storedMathReceiver)
        val reply = active(godot.scripting.Color(0.25, 0.5, 0.75, 0.5)) // stored math receiver call
        return "$reply" // stored math receiver caller
    }

    fun kotlin_debug_clear_math_receiver_callback(): String {
        storedMathReceiver = null
        return "cleared"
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

    fun kotlin_debug_store_wrapper_callback(throwing: Boolean): String {
        detachedWrapperCallback = { value, node, resource ->
            val nodeAlias = node
            val resourceAlias = resource
            val unsafeAlias = listOf(node, resource)
            val callbackLocal = value + (if (node?.isAlive == true) 2L else 0L) +
                (if (resource?.isAlive == true) 3L else 0L)
            check(unsafeAlias.size == 2 && (resource == null || resource.referenceCount == 1L)) // detached wrapper before
            node?.free()
            if (resource != null) check(resource.release())
            check(nodeAlias?.isAlive != true && resourceAlias?.isAlive != true) // detached wrapper after
            if (throwing) throw IllegalStateException("detached wrapper fixture")
            callbackLocal
        }
        return "stored-wrappers"
    }

    fun kotlin_debug_invoke_wrapper_callback(useObjects: Boolean): String {
        val callerLocal = 73L
        val action = checkNotNull(detachedWrapperCallback)
        val node = if (useObjects) godot.scripting.Godot.instantiate("Control").asControl() else null
        val resource = if (useObjects) {
            val original = godot.scripting.Godot.instantiateRef("Resource", this)
            try {
                checkNotNull(original.asResource().duplicate(this))
            } finally {
                original.release()
            }
        } else null
        try {
            println("AUTHORED_CONDITIONS_CALLBACK_NODE ${node?.instanceId ?: 0L}")
            println("AUTHORED_CONDITIONS_CALLBACK_RESOURCE ${resource?.instanceId ?: 0L}")
            val result = try {
                action(7L, node, resource) // detached wrapper invoke
            } catch (_: IllegalStateException) {
                -1L
            }
            check(node?.isAlive != true && resource?.isAlive != true)
            return "$result:$callerLocal" // detached wrapper resumes
        } finally {
            if (node?.isAlive == true) node.free()
            resource?.release()
        }
    }

    fun kotlin_debug_clear_wrapper_callback(): String {
        detachedWrapperCallback = null
        return "cleared-wrappers"
    }

    private var accessorFixtureRaw = 10L
    private var accessorFixtureThrows = false
    private var debugPropertyFixture: Long
        get() {
            val getterLocal = accessorFixtureRaw + 5L
            if (accessorFixtureThrows) throw IllegalStateException("accessor fixture") // accessor getter statement
            return getterLocal
        }
        set(value) {
            val setterLocal = value + 2L
            continuationTrace += "s" // accessor setter statement
            accessorFixtureRaw = setterLocal
        }

    fun kotlin_debug_property_frame(throwing: Boolean): String {
        continuationTrace = ""
        accessorFixtureThrows = throwing
        val callerLocal = 7L
        debugPropertyFixture = 20L // accessor setter invocation
        val value = try {
            debugPropertyFixture // accessor getter invocation
        } catch (_: IllegalStateException) {
            -1L
        }
        continuationTrace += "r" // accessor caller resumes
        return "$value:$callerLocal:$continuationTrace"
    }
}

private class ContinuationMemberAmount(val number: Long)
private class InlineContinuationMemberAmount(val number: Long)

private class ContinuationMemberCell(var number: Long)
private class InlineContinuationMemberCell(var number: Long)

private class ContinuationMemberHolder(private val effect: (String) -> Unit) {
    var stored = ContinuationMemberAmount(20L)
        private set

    var value: ContinuationMemberAmount
        get() { effect("g"); return stored }
        set(value) { effect("s"); stored = value }
}

private class ContinuationMemberBoard(private val effect: (String) -> Unit) {
    var stored = ContinuationMemberAmount(20L)
        private set

    operator fun get(row: Int): ContinuationMemberAmount {
        check(row == 1)
        effect("g")
        return stored
    }

    operator fun set(row: Int, value: ContinuationMemberAmount) {
        check(row == 1)
        effect("s")
        stored = value
    }
}

private class ContinuationStoredLambda(private val effect: (String) -> Unit) {
    val recoveringValue: ContinuationMemberAmount
        get() = try {
            effect("l")
            ContinuationMemberAmount(10L)
        } catch (failure: IllegalStateException) {
            check(failure.message == "fixture handled")
            ContinuationMemberAmount(20L)
        }
}

private class ContinuationMembership(private val limit: Int, private val effect: () -> Unit) {
    operator fun contains(value: Int): Boolean {
        effect()
        return value < limit
    }
}

private class ContinuationExtensionMembership(val limit: Int)

private class InlineMemberRangeStart(val lower: Long)
private class ContinuationMemberRangeStart(val lower: Long)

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

internal class BackingCompoundCounter(var value: Long, private val effect: (String) -> Unit) {
    operator fun plusAssign(amount: Long) {
        effect("A")
        value += amount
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

private class MemberOrdering(val value: Long) {
    override fun toString(): String = error("private comparison argument must stay in Kotlin")
}
private class InlineMemberOrdering(val value: Long)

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

private class MemberBinaryFrameValue(val value: Long)
private class InlineMemberBinaryFrameValue(val value: Long)
private class MemberArithmeticFrameValue(val value: Long)
private class InlineMemberArithmeticFrameValue(val value: Long)
private class MemberScalarOrdering(val value: Long)
private class InlineMemberScalarOrdering(val value: Long)
private class MemberReadFrameValue(val limit: Int)
private class InlineMemberReadFrameValue(val limit: Int)
private class MemberWriteFrameBoard(var stored: Long)
private class InlineMemberWriteFrameBoard(var stored: Long)
private class MemberPrefixValue(val value: Long)
private class InlineMemberPrefixValue(val value: Long)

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

private class ContinuationMutableCell(private val effect: (String) -> Unit) {
    var stored = 10L
        private set

    operator fun plusAssign(value: Long) {
        effect("p")
        stored += value
    }
}

private class ContinuationMutableBoard(
    private val cell: ContinuationMutableCell,
    private val effect: (String) -> Unit,
) {
    operator fun get(row: Int, column: Int): ContinuationMutableCell {
        check(row == 1 && column == 2)
        effect("h")
        return cell
    }
}

private class ContinuationCompoundHolder(private val effect: (String) -> Unit) {
    var stored = 22L
        private set

    var value: Long
        get() { effect("g"); return stored }
        set(value) { effect("s"); stored = value }

    private val mutable = ContinuationCompoundCell(effect)
    val cell: ContinuationCompoundCell
        get() { effect("h"); return mutable }
    val cellStored: Long get() = mutable.stored
}

private class ContinuationCompoundCell(private val effect: (String) -> Unit) {
    var stored = 10L
        private set

    operator fun plusAssign(delta: Long) {
        effect("p")
        stored += delta
    }
}

private object DebugTemplateSingleton {
    override fun toString(): String = "one"
}

private enum class DebugTemplateChoice { READY }

private fun debugReferenceTop(value: Long): Long = value * 2L

private class DebugParameterizedReference<T>(private val payload: T) {
    fun read(): T = payload
}

private class DebugReferenceSample(val amount: Long) {
    fun add(delta: Long): Long = amount + delta
}

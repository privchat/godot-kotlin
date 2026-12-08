// Signal-closure driver for scene/closure_probe.gd (M2-C: capture, explicit disconnect, teardown).
//
// Every case goes through the public script API — Godot.connect/disconnect/isConnected/callConnection — so the
// acceptance measures what a game script can write, not a binding-internal helper. The handlers below are the
// interesting part: they are Kotlin closures that capture their enclosing arguments, and the engine holds them
// as `Callable`s it can emit to.
package test.project

import godot.scripting.Export
import godot.scripting.Godot
import godot.scripting.GodotScript
import godot.scripting.Node

class ClosureStore : GodotScript() {
    @Export var label: String = "closurestore"

    var total = 0L
    var hits = 0L
    var started = 0L

    var boom = "closure-boom"

    fun kotlin_connect(target: Node, seed: Long): String {
        return kotlin_connect_named(target, "kotlin_damaged", seed)
    }

    /**
     * `[seed]` is captured, `[v]` comes from the signal, so the sum answers whether the closure kept the value it
     * was built with. Two calls to this one method make two closures with different captures.
     */
    fun kotlin_connect_named(target: Node, signal: String, seed: Long): String {
        val id = Godot.connect(target, signal, this) { v -> hits = hits + 1 ; total = total + v + seed }
        return "conn=" + id + " connected=" + Godot.isConnected(id)
    }

    /** The handler that faults: it records that it ran, then throws on the way to the arithmetic. */
    fun kotlin_connect_boom(target: Node): String {
        val id = Godot.connect(target, "kotlin_damaged", this) { v -> started = started + 1 ; total = boom.toLong() + v }
        return "conn=" + id + " connected=" + Godot.isConnected(id)
    }

    fun kotlin_totals(): String {
        return "hits=" + hits + " total=" + total + " started=" + started
    }

    fun kotlin_reset(): String {
        hits = 0
        total = 0
        started = 0
        return "reset"
    }

    fun kotlin_connected(connection: Long): Boolean {
        return Godot.isConnected(connection)
    }

    /** The live-object table, so the driver's teardown checks are the engine's answer and not a Kotlin-side guess. */
    fun kotlin_alive(id: Long): Boolean {
        return Godot.isAlive(id)
    }

    fun kotlin_disconnect(connection: Long): String {
        val gaveUp = Godot.disconnect(connection)
        return "disconnected=" + gaveUp + " connected=" + Godot.isConnected(connection)
    }

    /** A stored connection fired from Kotlin, which is what a timer or a queued event does with one. */
    fun kotlin_deferred(connection: Long, value: Long): String {
        val called = Godot.callConnection(connection, value)
        return "called=" + called + " hits=" + hits + " total=" + total
    }

    fun kotlin_state(): String {
        return "id=$instanceId script=$scriptName label=$label hits=$hits total=$total started=$started"
    }
}

internal inline fun continuationModuleInvoke(value: Long, body: (Long) -> Long): Long {
    val forwarded = value
    val alias = forwarded
    return body(alias)
}

internal inline fun continuationModuleBridge(value: Long, body: (Long) -> Long): Long =
    continuationModuleInvoke(value, body)

internal inline fun continuationModuleTransformed(value: Long, noinline before: () -> Unit,
                                                  body: (Long) -> Long): Long =
    continuationModuleEffect(value, before, body)

private inline fun continuationModuleEffect(value: Long, noinline before: () -> Unit,
                                            body: (Long) -> Long): Long {
    before()
    return body(value)
}

internal inline fun continuationModuleBranch(flag: Boolean, yes: Long, no: Long, body: (Long) -> Long): Long {
    val choose = flag
    return if (choose) {
        val matched = yes
        body(matched)
    } else {
        val unmatched = no
        body(unmatched)
    }
}

internal inline fun continuationModuleNested(first: Boolean, second: Boolean, yes: Long, other: Long,
                                            no: Long, body: (Long) -> Long): Long {
    val selected = if (first) yes else when {
        second -> other
        else -> no
    }
    return continuationModuleBridge(selected, body)
}

internal inline fun continuationModuleComputed(first: Boolean, second: Boolean, third: Boolean, yes: Long,
                                              no: Long, body: (Long) -> Long): Long =
    if ((!first && second) || third) body(yes) else body(no)

internal inline fun continuationModuleSubject(selector: Long, first: Long, second: Long,
                                             other: Long, body: (Long) -> Long): Long =
    when (selector) {
        1L -> body(first)
        2L -> body(second)
        else -> body(other)
    }

internal inline fun continuationModuleIntSubject(selector: Int, matched: Long, other: Long, body: (Long) -> Long): Long =
    when (selector) {
        1, 3 -> body(matched)
        else -> body(other)
    }

internal inline fun continuationModuleCharSubject(selector: Char, matched: Long, other: Long, body: (Long) -> Long): Long =
    when (selector) {
        'a', 'b' -> body(matched)
        else -> body(other)
    }

internal inline fun continuationModuleRangeSubject(selector: Long, first: Long, second: Long,
                                                  other: Long, body: (Long) -> Long): Long =
    when (selector) {
        in 1L..3L -> body(first)
        !in 5L..8L -> body(second)
        else -> body(other)
    }

internal inline fun continuationModuleIntRange(selector: Int, matched: Long, other: Long, body: (Long) -> Long): Long =
    when (selector) {
        in 1..3 -> body(matched)
        else -> body(other)
    }

internal inline fun continuationModuleCharRange(selector: Char, matched: Long, other: Long, body: (Long) -> Long): Long =
    when (selector) {
        in 'a'..<'d' -> body(matched)
        else -> body(other)
    }

internal inline fun continuationModuleLongRange(selector: Long, matched: Long, other: Long, body: (Long) -> Long): Long =
    when (selector) {
        !in 1L..<4L -> body(matched)
        else -> body(other)
    }

internal inline fun continuationModuleParameterRange(selector: Long, lower: Long, split: Long, upper: Long,
                                                    first: Long, second: Long, other: Long, body: (Long) -> Long): Long =
    when (selector) {
        in lower..split -> body(first)
        !in split..<upper -> body(second)
        else -> body(other)
    }

internal inline fun continuationModuleTypeSubject(selector: Any?, first: Long, second: Long,
                                                 other: Long, body: (Long) -> Long): Long =
    when (selector) {
        is String -> body(first)
        !is Long? -> body(second)
        else -> body(other)
    }

internal inline fun continuationModuleComputedRange(selector: Long, lower: Long, split: Long, upper: Long,
                                                   first: Long, second: Long, other: Long, body: (Long) -> Long): Long =
    when (selector) {
        in (-lower + 1L)..(split - 1L) -> body(first)
        !in (split + 1L)..<(upper + 1L) -> body(second)
        else -> body(other)
    }

internal inline fun <reified T> continuationModuleReifiedSubject(selector: Any?, present: Boolean, first: Long,
                                                                second: Long, other: Long, body: (Long) -> Long): Long =
    continuationModuleReifiedBridge<T>(selector, present, first, second, other, body)

internal inline fun <reified Element> continuationModuleReifiedMap(selector: Any?, present: Boolean, first: Long,
                                                                  second: Long, other: Long, body: (Long) -> Long): Long =
    continuationModuleReifiedBridge<Map<String, List<Element>>?>(selector, present, first, second, other, body)

private inline fun <reified Middle> continuationModuleReifiedBridge(selector: Any?, present: Boolean, first: Long,
                                                                   second: Long, other: Long, body: (Long) -> Long): Long =
    continuationModuleReifiedLeaf<Middle>(selector, present, first, second, other, body)

private inline fun <reified Gate> continuationModuleReifiedLeaf(selector: Any?, present: Boolean, first: Long,
                                                               second: Long, other: Long, body: (Long) -> Long): Long =
    when (when {
        present -> selector
        else -> null
    }) {
        is Gate -> body(first)
        !is Long? -> body(second)
        else -> body(other)
    }

internal inline fun continuationModuleIntProductRange(selector: Int, start: Int, factor: Int, end: Int,
                                                      matched: Long, other: Long, body: (Long) -> Long): Long =
    when (selector) {
        in (start * factor)..<end -> body(matched)
        else -> body(other)
    }

internal inline fun continuationModuleLongProductRange(selector: Long, start: Long, factor: Long, end: Long,
                                                       matched: Long, other: Long, body: (Long) -> Long): Long =
    when (selector) {
        in (start * factor)..end -> body(matched)
        else -> body(other)
    }

internal inline fun continuationModuleIntDivisionRange(selector: Int, start: Int, end: Int,
                                                       hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in (start / -1)..<(end % 2) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleLongDivisionRange(selector: Long, start: Long, end: Long,
                                                        hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in (start / -1L)..(end % 5L) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleDynamicDivisionRange(selector: Long, start: Long, divisor: Long, end: Long,
                                                           hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in (start / divisor)..end -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleIntBitwiseRange(selector: Int, start: Int, mask: Int, end: Int,
                                                       hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in ((start xor mask).inv() and 3)..<(end or 1) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleLongBitwiseRange(selector: Long, start: Long, mask: Long, end: Long,
                                                        hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in (start xor mask).inv()..((end and 6L) or 1L) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleIntShiftRange(selector: Int, start: Int, distance: Int, end: Int,
                                                     hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in (start shl distance)..<((end ushr (distance - 3)) shr 1) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleLongShiftRange(selector: Long, start: Long, distance: Int, end: Long,
                                                      hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in (start shr (3 - distance))..((end ushr (distance - 3)) shl distance) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueShiftRange(selector: Long, start: Long, end: Long,
                                                        hit: Long, miss: Long, distance: () -> Int,
                                                        block: (Long) -> Long): Long =
    when (selector) {
        in (start shl distance())..end -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleNarrowedRange(selector: Int, start: Long, end: Long,
                                                    hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in (start + 1L).toInt()..<end.toInt() -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleWidenedRange(selector: Long, start: Int, end: Int,
                                                   hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in start.toLong()..(end - 1).toLong() -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueConversionRange(selector: Long, end: Long,
                                                            hit: Long, miss: Long, start: () -> Int,
                                                            block: (Long) -> Long): Long =
    when (selector) {
        in start().toLong()..end -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleIntRelation(selector: Int, start: Int, end: Int,
                                                   hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (selector >= start + 1 && selector < end) block(hit) else block(miss)

internal inline fun continuationModuleLongRelation(selector: Long, start: Long, end: Long,
                                                    hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (selector > start && selector <= end - 1L) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueRelation(selector: Long, end: Long,
                                                      hit: Long, miss: Long, flag: () -> Boolean,
                                                      block: (Long) -> Long): Long =
    if (selector <= end && flag()) block(hit) else block(miss)

internal inline fun continuationModuleIntEquality(selector: Int, start: Int, end: Int,
                                                   hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (selector == start + 1 || selector == end) block(hit) else block(miss)

internal inline fun continuationModuleLongEquality(selector: Long, start: Long, end: Long,
                                                    hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (selector != start && selector != end - 1L) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueEquality(selector: Long, end: Long, subject: Any, target: Any,
                                                      hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (selector != end && subject == target) block(hit) else block(miss)

internal inline fun continuationModuleBooleanEquality(first: Boolean, second: Boolean, required: Boolean,
                                                       hit: Long, miss: Long, block: (Long) -> Long): Long =
    if ((!first && second) == required) block(hit) else block(miss)

internal inline fun continuationModuleCharEquality(selector: Char, excluded: Char, required: Char,
                                                    hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (selector != excluded && selector == required) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueBooleanEquality(enabled: Boolean, excluded: Boolean,
                                                             hit: Long, miss: Long, flag: () -> Boolean,
                                                             block: (Long) -> Long): Long =
    if (enabled && flag() != excluded) block(hit) else block(miss)

internal inline fun continuationModuleNumericNull(first: Int?, second: Long?,
                                                   hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (first == null || null != second) block(hit) else block(miss)

internal inline fun continuationModuleBooleanCharNull(first: Boolean?, second: Char?,
                                                       hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (first != null && null == second) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueNull(enabled: Boolean, hit: Long, miss: Long,
                                                  value: () -> Long?, block: (Long) -> Long): Long =
    if (enabled && value() == null) block(hit) else block(miss)

internal inline fun continuationModuleIntComputedSubject(selector: Int, hit: Long, miss: Long,
                                                         block: (Long) -> Long): Long =
    when (selector + 1) {
        -1, 2 -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleLongComputedSubject(selector: Int, lower: Long, upper: Long,
                                                          hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (val subject = selector.toLong() * 2L) {
        in lower..upper -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueSubject(enabled: Boolean, hit: Long, miss: Long,
                                                     value: () -> Long, block: (Long) -> Long): Long =
    when (if (enabled) value() else 0L) {
        2L -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleIntComputedLabel(selector: Int, first: Int, second: Int,
                                                       hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        first + 1, second * 2 -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleLongComputedLabel(selector: Long, first: Int, second: Int,
                                                        hit: Long, alternate: Long, miss: Long,
                                                        block: (Long) -> Long): Long =
    when (selector) {
        first.toLong() -> block(hit)
        (second - 1).toLong() -> block(alternate)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueLabel(selector: Long, staticLabel: Long, hit: Long, miss: Long,
                                                   dynamicLabel: () -> Long, block: (Long) -> Long): Long =
    when (selector) {
        staticLabel -> block(hit)
        dynamicLabel() -> block(hit)
        else -> block(miss)
    }

internal inline fun <reified T> continuationModuleOpaqueReifiedSubject(enabled: Boolean, hit: Long, miss: Long,
                                                                      value: () -> Any?,
                                                                      block: (Long) -> Long): Long =
    when (if (enabled) value() else null) {
        is T -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleLongIntRange(selector: Long, start: Long, end: Long, offset: Int,
                                                   hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in (start + offset)..<(end - offset) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleIntLongRange(selector: Long, scale: Int, factor: Long, offset: Int,
                                                   end: Long, hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in (scale * factor)..(offset + end) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueMixedRange(selector: Long, start: Long, end: Long,
                                                        hit: Long, miss: Long, offset: () -> Int,
                                                        block: (Long) -> Long): Long =
    when (selector) {
        3L -> block(miss)
        in (start + offset())..end -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleLongIntQuotientRange(selector: Long, start: Long, end: Long,
                                                           hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in (start / -1)..<(end % 4) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleIntLongQuotientRange(selector: Long, start: Int, end: Int,
                                                           hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in (start / 3L)..(end % -5L) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueQuotientRange(selector: Long, start: Long, end: Long,
                                                          hit: Long, miss: Long, divisor: () -> Int,
                                                          block: (Long) -> Long): Long =
    when (selector) {
        3L -> block(miss)
        in (start / divisor())..end -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleComputedCharRange(selector: Char, start: Char, end: Char, offset: Int,
                                                        hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in (start + offset)..<(end - offset) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleWrappedCharRange(selector: Char, start: Char, end: Char, offset: Int,
                                                       hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        in (start + offset)..(end - offset) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueCharRange(selector: Char, start: Char, end: Char,
                                                      hit: Long, miss: Long, offset: () -> Int,
                                                      block: (Long) -> Long): Long =
    when (selector) {
        '\uffff' -> block(miss)
        in (start + offset())..end -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleComputedCharSubject(selector: Char, offset: Int, hit: Long, miss: Long,
                                                          block: (Long) -> Long): Long =
    when (val subject = selector + offset) {
        '\u0000', 'c' -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleComputedCharLabel(selector: Char, first: Char, second: Char, offset: Int,
                                                        hit: Long, alternate: Long, miss: Long,
                                                        block: (Long) -> Long): Long =
    when (selector) {
        first + offset -> block(hit)
        second - offset -> block(alternate)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueCharLabel(selector: Char, base: Char, hit: Long, miss: Long,
                                                      offset: () -> Int, block: (Long) -> Long): Long =
    when (selector) {
        '\uffff' -> block(hit)
        base + offset() -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleComputedBooleanSubject(first: Boolean, second: Boolean,
                                                             hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (val subject = first && !second) {
        true -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleComputedBooleanLabel(selector: Boolean, first: Boolean, second: Boolean,
                                                           hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (selector) {
        (first || !second) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueBooleanLabel(selector: Boolean, hit: Long, miss: Long,
                                                         value: () -> Boolean, block: (Long) -> Long): Long =
    when (selector) {
        true -> block(hit)
        value() -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleDirectTypeGuard(value: Any?, hit: Long, miss: Long,
                                                     block: (Long) -> Long): Long =
    when {
        value is String || value is Boolean -> block(hit)
        else -> block(miss)
    }

internal inline fun <reified T> continuationModuleReifiedTypeGuard(value: Any?, present: Boolean, enabled: Boolean,
                                                                  hit: Long, miss: Long,
                                                                  block: (Long) -> Long): Long =
    continuationModuleReifiedTypeGuardLeaf<T>(value, present, enabled, hit, miss, block)

private inline fun <reified Gate> continuationModuleReifiedTypeGuardLeaf(value: Any?, present: Boolean, enabled: Boolean,
                                                                       hit: Long, miss: Long,
                                                                       block: (Long) -> Long): Long =
    if ((if (present) value else null) !is Gate && enabled) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueTypeGuard(enabled: Boolean, hit: Long, miss: Long,
                                                     value: () -> Any?, block: (Long) -> Long): Long =
    if (enabled && value() is String) block(hit) else block(miss)

internal inline fun continuationModuleStarSubject(value: Any?, present: Boolean, hit: Long, miss: Long,
                                                   block: (Long) -> Long): Long =
    when (if (present) value else null) {
        is List<*>, is Map<*, *> -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleStarGuard(value: Any?, enabled: Boolean, hit: Long, miss: Long,
                                                block: (Long) -> Long): Long =
    if (enabled && value !is Map<*, *> && value is List<*>) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueStarGuard(enabled: Boolean, hit: Long, miss: Long,
                                                      value: () -> Any?, block: (Long) -> Long): Long =
    if (enabled && value() is Map<*, *>) block(hit) else block(miss)

internal inline fun continuationModuleBooleanAndXor(left: Boolean, right: Boolean, invert: Boolean,
                                                    hit: Long, miss: Long, block: (Long) -> Long): Long =
    if ((!left and right) xor invert) block(hit) else block(miss)

internal inline fun continuationModuleBooleanOrAnd(left: Boolean, right: Boolean, exclude: Boolean,
                                                   hit: Long, miss: Long, block: (Long) -> Long): Long =
    when {
        (left or right) and !exclude -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueBooleanOps(enabled: Boolean, hit: Long, miss: Long,
                                                       left: () -> Boolean, right: () -> Boolean,
                                                       block: (Long) -> Long): Long =
    if (enabled and (left() xor right())) block(hit) else block(miss)

internal inline fun continuationModuleCharInterval(value: Char, start: Char, end: Char, offset: Int,
                                                   hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (value >= start + offset && value < end - offset) block(hit) else block(miss)

internal inline fun continuationModuleWrappedCharRelation(value: Char, lower: Char, upper: Char, offset: Int,
                                                          hit: Long, miss: Long, block: (Long) -> Long): Long =
    when {
        value <= lower + offset || value > upper - offset -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueCharRelation(enabled: Boolean, end: Char, hit: Long, miss: Long,
                                                         value: () -> Char, block: (Long) -> Long): Long =
    if (enabled && value() < end) block(hit) else block(miss)

internal inline fun continuationModuleCharConversionRange(value: Char, base: Char, ceiling: Int, offset: Int,
                                                          hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (value) {
        in (base.code + offset).toChar()..(ceiling - offset).toChar() -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleCharCodeGuard(value: Char, lower: Int, upper: Int,
                                                   hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (value.code >= lower && value.code < upper) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueCharCodeGuard(enabled: Boolean, end: Int, hit: Long, miss: Long,
                                                         value: () -> Char, block: (Long) -> Long): Long =
    if (enabled && value().code <= end) block(hit) else block(miss)

internal inline fun continuationModuleFloatGuard(value: Float, lower: Float, upper: Float,
                                                 hit: Long, miss: Long, block: (Long) -> Long): Long =
    if ((value >= lower && value < upper) || value == upper) block(hit) else block(miss)

internal inline fun continuationModuleDoubleGuard(value: Double, zero: Double, upper: Double,
                                                  hit: Long, miss: Long, block: (Long) -> Long): Long =
    when {
        value != value || value == -zero || value > upper -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueFloatGuard(enabled: Boolean, end: Float, hit: Long, miss: Long,
                                                       value: () -> Float, block: (Long) -> Long): Long =
    if (enabled && value() <= end) block(hit) else block(miss)

internal inline fun continuationModuleFloatSubject(value: Float, zero: Float, one: Float, nan: Float,
                                                   hit: Long, other: Long, miss: Long, block: (Long) -> Long): Long =
    when (-value) {
        -zero, one -> block(hit)
        -one, nan -> block(other)
        else -> block(miss)
    }

internal inline fun continuationModuleDoubleSubject(value: Double, zero: Double, infinity: Double, nan: Double,
                                                    hit: Long, other: Long, miss: Long, block: (Long) -> Long): Long =
    when (value) {
        -zero, infinity -> block(hit)
        nan -> block(other)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueDoubleLabel(value: Double, zero: Double, hit: Long, miss: Long,
                                                        label: () -> Double, block: (Long) -> Long): Long =
    when (value) {
        zero, label() -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleFloatArithmetic(value: Float, offset: Float, scale: Float, divisor: Float,
                                                      hit: Long, miss: Long, block: (Long) -> Long): Long =
    if ((value + offset) * scale / divisor > 0.0f) block(hit) else block(miss)

internal inline fun continuationModuleDoubleArithmetic(value: Double, offset: Double, divisor: Double, one: Double,
                                                       hit: Long, miss: Long, block: (Long) -> Long): Long =
    when ((value - offset) % divisor) {
        0.0, -one -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueDoubleArithmetic(enabled: Boolean, offset: Double, divisor: Double,
                                                             hit: Long, miss: Long, value: () -> Double,
                                                             block: (Long) -> Long): Long =
    if (enabled && (value() - offset) / divisor <= 0.0) block(hit) else block(miss)

internal inline fun continuationModuleNarrowFloatingSubject(value: Double, zero: Float, one: Float,
                                                            hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (value.toFloat()) {
        zero, one -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleMixedFloatingGuard(value: Double, lower: Float, upper: Float,
                                                         hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (lower <= value && value <= upper) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueFloatingConversion(enabled: Boolean, target: Float,
                                                               hit: Long, miss: Long, value: () -> Double,
                                                               block: (Long) -> Long): Long =
    if (enabled && value().toFloat() == target) block(hit) else block(miss)

internal inline fun continuationModuleFloatingIntSubject(value: Double, low: Double, high: Double,
                                                         hit: Long, zero: Long, miss: Long,
                                                         block: (Long) -> Long): Long =
    when (value.toFloat().toInt()) {
        low.toInt(), high.toInt() -> block(hit)
        0 -> block(zero)
        else -> block(miss)
    }

internal inline fun continuationModuleFloatingLongSubject(value: Double, low: Float, high: Float,
                                                          hit: Long, truncated: Long, miss: Long,
                                                          block: (Long) -> Long): Long =
    when (value.toLong()) {
        low.toLong(), high.toLong() -> block(hit)
        -1L, 1L -> block(truncated)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueFloatingInt(enabled: Boolean, hit: Long, miss: Long,
                                                        value: () -> Double, block: (Long) -> Long): Long =
    if (enabled && value().toInt() == 0) block(hit) else block(miss)

internal inline fun continuationModuleIntegerFloatSubject(value: Int, lower: Long, upper: Long,
                                                          hit: Long, zero: Long, miss: Long,
                                                          block: (Long) -> Long): Long =
    when (value.toFloat()) {
        lower.toFloat(), upper.toFloat() -> block(hit)
        0.0f -> block(zero)
        else -> block(miss)
    }

internal inline fun continuationModuleIntegerDoubleGuard(value: Long, rounded: Double, anchor: Int,
                                                         hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (value.toDouble() == rounded || value.toDouble() == anchor.toDouble()) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueIntegerFloat(enabled: Boolean, hit: Long, miss: Long,
                                                         value: () -> Long, block: (Long) -> Long): Long =
    if (enabled && value().toDouble() == 0.0) block(hit) else block(miss)

internal inline fun continuationModuleNarrowIntSubject(value: Int, lower: Long, upper: Long,
                                                       hit: Long, zero: Long, miss: Long,
                                                       block: (Long) -> Long): Long =
    when (value.toShort().toByte().toInt()) {
        lower.toByte().toShort().toInt(), upper.toByte().toShort().toInt() -> block(hit)
        0 -> block(zero)
        else -> block(miss)
    }

internal inline fun continuationModuleNarrowLongSubject(value: Long, lower: Int, upper: Int,
                                                        hit: Long, limit: Long, miss: Long,
                                                        block: (Long) -> Long): Long =
    when (value.toShort().toLong()) {
        lower.toByte().toLong(), upper.toByte().toLong() -> block(hit)
        -32768L, 32767L -> block(limit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueNarrowInteger(enabled: Boolean, hit: Long, miss: Long,
                                                          value: () -> Long, block: (Long) -> Long): Long =
    if (enabled && value().toShort().toInt() == 0) block(hit) else block(miss)

internal inline fun continuationModuleSmallFloatSubject(value: Long, lower: Int, upper: Int,
                                                        hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (value.toShort().toFloat()) {
        lower.toByte().toFloat(), upper.toByte().toFloat() -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleSmallDoubleGuard(value: Int, lower: Long, upper: Long,
                                                       hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (value.toByte().toDouble() >= lower.toShort().toDouble() &&
        value.toByte().toDouble() <= upper.toShort().toDouble()) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueSmallFloat(enabled: Boolean, hit: Long, miss: Long,
                                                      value: () -> Long, block: (Long) -> Long): Long =
    if (enabled && value().toByte().toFloat() == 0.0f) block(hit) else block(miss)

internal inline fun continuationModuleMaskedIntDivision(value: Int, bits: Int, minimum: Int,
                                                        hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (value / (bits or 1)) {
        minimum, 6, -36 -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleMaskedLongRemainder(value: Long, bits: Int, wideBits: Long,
                                                         hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (value % (1 or bits) == 0L || value % (wideBits or 1L) == 4L) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueMaskedDivisor(enabled: Boolean, value: Long,
                                                          hit: Long, miss: Long, bits: () -> Int,
                                                          block: (Long) -> Long): Long =
    if (enabled && value % (bits() or 1) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleUnprovenMaskedDivisor(enabled: Boolean, value: Long, bits: Int,
                                                            hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (enabled && value % (bits or 0) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleGuardedIntDivision(value: Int, bits: Int, minimum: Int,
                                                         hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (value / (if (0 != bits) bits else 1)) {
        minimum, 24, 12, -12 ->
            if (bits == 0 || (value / bits == minimum || value / bits == 24 ||
                    value / bits == 12 || value / bits == -12)) block(hit) else block(miss)
        else -> block(miss)
    }

internal inline fun continuationModuleGuardedLongRemainder(value: Long, bits: Long, minimum: Long,
                                                          hit: Long, miss: Long, block: (Long) -> Long): Long =
    if ((when {
            bits == 0L -> value % 3L
            bits == minimum -> value % -1L
            else -> value % -bits
        }) == 1L &&
        ((bits == 0L && value % 3L == 1L) || (!(bits == 0L || value % -bits != 1L) && bits != minimum)))
        block(hit)
    else block(miss)

internal inline fun continuationModuleOpaqueGuardedDivisor(enabled: Boolean, value: Long, bits: Int,
                                                           hit: Long, miss: Long, fallback: () -> Int,
                                                           block: (Long) -> Long): Long =
    if (enabled && value % (if (bits == 0) fallback() else bits) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleUnprovenGuardedDivisor(enabled: Boolean, value: Long, bits: Int,
                                                            hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (enabled && (bits != 0).and(value % bits == 0L)) block(hit) else block(miss)

internal inline fun continuationModuleCompoundIntDivision(enabled: Boolean, value: Int, bits: Int,
                                                          hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (value / (if (enabled && bits != 0) bits else 1)) {
        in -30..13 -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleCompoundLongRemainder(value: Long, bits: Int, reserve: Int,
                                                            hit: Long, miss: Long, block: (Long) -> Long): Long =
    if ((if ((bits == 0).or(reserve == 0)) value % 3 else value % -bits) == 1L &&
        (((bits == 0).or(reserve == 0) && value % 3 == 1L) ||
            (bits != 0 && reserve != 0 && value % -bits == 1L))) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueCompoundDivisor(enabled: Boolean, value: Long, bits: Int,
                                                            hit: Long, miss: Long, select: () -> Boolean,
                                                            block: (Long) -> Long): Long =
    if (enabled && value % (if (select() && bits != 0) bits else 1) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleUnprovenCompoundDivisor(evaluate: Boolean, enabled: Boolean, value: Long,
                                                              bits: Int, hit: Long, miss: Long,
                                                              block: (Long) -> Long): Long =
    if (evaluate && value % (if (enabled || bits != 0) bits else 1) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleShiftIntDivision(value: Int, bits: Int, minimum: Int,
                                                       hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (value / ((bits ushr 1) + 1)) {
        minimum, -1, 1 -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleShiftLongRemainder(value: Long, bits: Int, wideBits: Long,
                                                        hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (value % (1 + (bits ushr 33)) == 0L ||
        value % (1L + (wideBits ushr 65)) == 1L) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueShiftDivisor(enabled: Boolean, value: Long,
                                                         hit: Long, miss: Long, bits: () -> Int,
                                                         block: (Long) -> Long): Long =
    if (enabled && value % ((bits() ushr 1) + 1) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleUnprovenShiftDivisor(enabled: Boolean, value: Long, bits: Int,
                                                           hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (enabled && value % ((bits ushr 0) + 1) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleAndIntDivision(value: Int, bits: Int, minimum: Int,
                                                      hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (value / ((bits or -3) * ((bits and Int.MAX_VALUE) + 1))) {
        minimum, -1, 1 -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleAndLongRemainder(value: Long, bits: Int, wideBits: Long,
                                                       hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (value % (1 + (3 and bits)) == 1L ||
        value % ((1L + (wideBits and Long.MAX_VALUE)) * ((wideBits or 1L) and (wideBits or -3L))) == 1L) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueAndDivisor(enabled: Boolean, value: Long,
                                                        hit: Long, miss: Long, bits: () -> Int,
                                                        block: (Long) -> Long): Long =
    if (enabled && value % ((bits() and Int.MAX_VALUE) + 1) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleUnprovenAndDivisor(enabled: Boolean, value: Long, bits: Int,
                                                          hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (enabled && value % (((bits and -1) + 1) * 2) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleConditionalIntRange(value: Int, pick: Boolean, lower: Int, upper: Int,
                                                           offset: Int, hit: Long, miss: Long,
                                                           block: (Long) -> Long): Long =
    when (value) {
        in (if ((offset > 0).and(pick)) lower / offset - offset else lower + offset)..
           (if ((0 >= offset).or(!pick)) upper + offset else upper / offset - offset) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleConditionalCharCase(base: Char, pick: Boolean, label: Char,
                                                           labelPick: Boolean, offset: Int, hit: Long,
                                                           miss: Long, block: (Long) -> Long): Long =
    when (if (pick) base + offset else base - offset) {
        (if (labelPick) label + offset else label + 3) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueConditionalSelector(enabled: Boolean, value: Int, hit: Long, miss: Long,
                                                                choose: () -> Boolean, block: (Long) -> Long): Long =
    if (enabled && (if (choose()) value + 1 else value - 1) == 3) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueConditionalArm(pick: Boolean, value: Int, hit: Long, miss: Long,
                                                           read: () -> Int, block: (Long) -> Long): Long =
    if ((if (pick) read() else value - 1) == 3) block(hit) else block(miss)

internal inline fun continuationModuleShortCircuitIntRange(value: Int, first: Boolean, second: Boolean, third: Boolean,
                                                            lower: Int, upper: Int, offset: Int,
                                                            hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (value) {
        in (if (first && (second || third)) lower - offset else lower + offset)..
           (if (first && (second || third)) upper - offset else upper + offset) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleShortCircuitCharCase(base: Char, first: Boolean, second: Boolean, third: Boolean,
                                                            label: Char, labelFirst: Boolean, labelSecond: Boolean,
                                                            offset: Int, hit: Long, miss: Long,
                                                            block: (Long) -> Long): Long =
    when (if (first || (second && third)) base + offset else base - offset) {
        (if (labelFirst && labelSecond) label + offset else label + 3) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueShortCircuitSelector(pick: Boolean, value: Int, hit: Long, miss: Long,
                                                                 choose: () -> Boolean, block: (Long) -> Long): Long =
    if ((if (pick && choose()) value + 1 else value - 1) == 3) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueShortCircuitArm(pick: Boolean, alternate: Boolean, value: Int,
                                                            hit: Long, miss: Long, read: () -> Int,
                                                            block: (Long) -> Long): Long =
    if ((if (pick || alternate) read() else value - 1) == 3) block(hit) else block(miss)

internal inline fun continuationModuleSubjectlessIntRange(value: Int, first: Boolean, second: Boolean, third: Boolean,
                                                           lower: Int, upper: Int, offset: Int,
                                                           hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (value) {
        in (when {
            first -> lower - offset
            second || third -> lower
            else -> lower + offset
        })..(when {
            first -> upper - offset
            second || third -> upper
            else -> upper + offset
        }) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleSubjectlessCharCase(base: Char, first: Boolean, second: Boolean,
                                                           label: Char, labelFirst: Boolean, labelSecond: Boolean,
                                                           offset: Int, hit: Long, miss: Long,
                                                           block: (Long) -> Long): Long =
    when (when {
        first -> base + offset
        second -> base
        else -> base - offset
    }) {
        (when {
            labelFirst && labelSecond -> label + offset
            labelSecond -> label + 3
            else -> label
        }) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueSubjectlessSelector(first: Boolean, value: Int, hit: Long, miss: Long,
                                                                choose: () -> Boolean, block: (Long) -> Long): Long =
    if ((when {
        first -> value + 1
        choose() -> value - 1
        else -> value
    }) == 3) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueSubjectlessArm(first: Boolean, second: Boolean, value: Int,
                                                           hit: Long, miss: Long, read: () -> Int,
                                                           block: (Long) -> Long): Long =
    if ((when {
        first -> value + 1
        second -> read()
        else -> value - 1
    }) == 3) block(hit) else block(miss)

internal inline fun continuationModuleComparisonIntRange(value: Int, threshold: Long, lower: Int, upper: Int,
                                                           offset: Int, hit: Long, miss: Long,
                                                           block: (Long) -> Long): Long =
    when (value) {
        in (if (value >= threshold) lower - offset else lower + offset)..
           (if (value >= threshold) upper - offset else upper + offset) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleComparisonCharCase(base: Char, threshold: Char, key: Double, expected: Double,
                                                           label: Char, labelKey: Int, labelLimit: Int,
                                                           offset: Int, hit: Long, miss: Long,
                                                           block: (Long) -> Long): Long =
    when (if (base > threshold && key == expected) base + offset else base - offset) {
        (if (labelKey < labelLimit) label + offset else label + 3) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueComparisonSelector(enabled: Boolean, value: Int,
                                                                subject: Any, target: Any, hit: Long, miss: Long,
                                                                block: (Long) -> Long): Long =
    if (enabled && (if (subject == target) value + 1 else value - 1) == 3) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueComparisonArm(threshold: Int, value: Int,
                                                           hit: Long, miss: Long, read: () -> Int,
                                                           block: (Long) -> Long): Long =
    if ((when {
        threshold <= value -> read()
        else -> value - 1
    }) == 3) block(hit) else block(miss)

internal inline fun continuationModuleBooleanValueRange(value: Int, threshold: Int, enabled: Boolean,
                                                        lower: Int, upper: Int, offset: Int, hit: Long, miss: Long,
                                                        block: (Long) -> Long): Long =
    when (value) {
        in (if (!(value < threshold) and enabled) lower - offset else lower + offset)..
           (if (!(value < threshold) and enabled) upper - offset else upper + offset) -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleBooleanValueCase(base: Char, edge: Char, first: Boolean, second: Boolean,
                                                       label: Char, hit: Long, miss: Long,
                                                       block: (Long) -> Long): Long =
    when (when {
        (first xor second) && ((base > edge) or first) -> base + 1
        first or second -> base
        else -> base - 1
    }) {
        label -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOpaqueBooleanValue(value: Int, pick: Boolean, hit: Long, miss: Long,
                                                        left: () -> Boolean, right: () -> Boolean,
                                                        block: (Long) -> Long): Long =
    if ((if ((pick && left()) and right()) value + 1 else value - 1) == 3) block(hit) else block(miss)

internal inline fun continuationModuleOddIntDivision(value: Int, bits: Int, minimum: Int,
                                                     hit: Long, miss: Long, block: (Long) -> Long): Long =
    when (value / ((bits shl 33) xor 1)) {
        minimum, -1, 1 -> block(hit)
        else -> block(miss)
    }

internal inline fun continuationModuleOddLongRemainder(value: Long, bits: Long, hit: Long, miss: Long,
                                                       block: (Long) -> Long): Long =
    if (value % ((bits and -2L).inv() xor 2L) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleOpaqueOddDivisor(enabled: Boolean, value: Long, hit: Long, miss: Long,
                                                        bits: () -> Int, block: (Long) -> Long): Long =
    if (enabled && value % ((bits() shl 33) xor 1) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleUnprovenOddDivisor(enabled: Boolean, value: Long, bits: Int, distance: Int,
                                                          hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (enabled && value % ((bits shl distance) xor 1) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleParityQuotient(value: Long, bits: Long, hit: Long, miss: Long,
                                                      block: (Long) -> Long): Long =
    if (value / ((bits and -2L) + 3L) < 0L) block(hit) else block(miss)

internal inline fun continuationModuleParityNarrowRemainder(value: Long, bits: Long, hit: Long, miss: Long,
                                                             block: (Long) -> Long): Long =
    if (value % ((bits and -2L) - 1L).toInt() == 0L) block(hit) else block(miss)

internal inline fun continuationModuleParityProduct(value: Long, bits: Long, hit: Long, miss: Long,
                                                     block: (Long) -> Long): Long =
    if (value % (bits * 2L + 1L) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleParityOpaque(enabled: Boolean, value: Long, hit: Long, miss: Long,
                                                    bits: () -> Long, block: (Long) -> Long): Long =
    if (enabled && value / ((bits() and -2L) + 3L) == 0L) block(hit) else block(miss)

internal inline fun continuationBoundQuotient(value: Long, divisor: Long, block: (Long) -> Long): Long =
    if ((if (divisor >= 2L) value / divisor else 1L) <= 3L) block(3L) else block(5L)

internal inline fun continuationBoundRemainder(value: Long, divisor: Int, block: (Long) -> Long): Long =
    if ((if (-2 > divisor) value % divisor else 1L) == 0L) block(7L) else block(11L)

internal inline fun continuationBoundExact(value: Long, divisor: Long, block: (Long) -> Long): Long =
    if ((if (-1L == divisor) value / divisor else 1L) < 0L) block(13L) else block(17L)

internal inline fun continuationBoundUnproven(enabled: Boolean, value: Long, divisor: Long, block: (Long) -> Long): Long =
    if (enabled && (if (divisor >= 0L) value / divisor else 1L) <= 3L) block(19L) else block(23L)

internal inline fun continuationModuleEarlierBlock(block: (Long) -> Long, value: Long): Long = block(value)

internal inline fun continuationModuleEarlierDefault(block: (Long) -> Long, value: Long = 13L): Long = block(value)

internal inline fun Long.continuationModuleEarlierReceiver(block: Long.(Long) -> Long, value: Long): Long =
    block(this, value)

internal inline fun continuationModuleEarlierBridge(value: Long, block: (Long) -> Long): Long =
    continuationModuleEarlierBlock(block, value)

internal inline fun continuationModuleEarlierRepeated(block: (Long) -> Long, value: Long): Long =
    block(value) + block(value)

internal inline fun continuationModuleEarlierDuplicate(value: Long, block: (Long) -> Long): Long =
    continuationModuleEarlierTwoParameters(block, block, value)

@Suppress("UNUSED_PARAMETER")
private inline fun continuationModuleEarlierTwoParameters(first: (Long) -> Long, second: (Long) -> Long,
                                                          value: Long): Long = first(value)

internal inline fun continuationModuleWideSafeQuotient(value: Long, divisor: Int, hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (value / (if (divisor != 0) divisor.toLong() else -1L) < 0L) block(hit) else block(miss)

internal inline fun continuationModuleWideSafeRemainder(value: Long, divisor: Int, hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (divisor.toLong() != 0L && value % divisor == 0L) block(hit) else block(miss)

internal inline fun continuationModuleWideNarrowingControl(value: Long, divisor: Long, hit: Long, miss: Long, block: (Long) -> Long): Long =
    if (divisor != 0L && divisor.toInt() != 0 && value % divisor.toInt() == 0L) block(hit) else block(miss)

internal inline fun continuationModuleForcedBitQuotient(value: Int, bits: Int, hit: Long, miss: Long,
                                                        block: (Long) -> Long): Long =
    if (value / ((bits and Int.MAX_VALUE) xor Int.MIN_VALUE) != 0) block(hit) else block(miss)

internal inline fun continuationModuleForcedBitRemainder(value: Long, bits: Long, hit: Long, miss: Long,
                                                         block: (Long) -> Long): Long =
    if (value % ((bits shl 68) xor 8L) == 3L) block(hit) else block(miss)

internal inline fun continuationModuleForcedBitWidened(value: Long, bits: Int, wide: Long, hit: Long, miss: Long,
                                                       block: (Long) -> Long): Long =
    if (value % (((bits and 255) xor 256).toLong()) != 300L ||
        value % ((wide ushr 65) xor Long.MIN_VALUE) == 1L) block(hit) else block(miss)

internal inline fun continuationModuleForcedBitUnproven(enabled: Boolean, value: Long, bits: Int, hit: Long,
                                                         miss: Long, block: (Long) -> Long): Long =
    if (enabled && value % ((bits shl 32) xor Int.MIN_VALUE) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleForcedBitOpaque(enabled: Boolean, value: Long, hit: Long, miss: Long,
                                                       supply: () -> Long, block: (Long) -> Long): Long =
    if (enabled && value % ((supply() and Long.MAX_VALUE) xor Long.MIN_VALUE) == 0L) block(hit) else block(miss)

internal inline fun continuationModuleBoundedSumDivisor(value: Long, bits: Long, block: (Long) -> Long): Long =
    if (value / ((bits and 6L) + 2L) < 3L) block(10L) else block(20L)

internal inline fun continuationModuleBoundedDifferenceDivisor(value: Int, bits: Int, block: (Long) -> Long): Long =
    if (value % (16 - (bits and 7)) == 0) block(30L) else block(40L)

internal inline fun continuationModuleWrappingSumControl(enabled: Boolean, value: Int, bits: Int,
                                                        block: (Long) -> Long): Long =
    if (enabled && value / ((bits or Int.MIN_VALUE) + Int.MIN_VALUE) > 2) block(50L) else block(60L)

internal inline fun continuationModuleRotatedQuotient(value: Long, bits: Long, distance: Int,
                                                      block: (Long) -> Long): Long =
    if (value / (bits or 1L).rotateLeft(distance) < 12L) block(10L) else block(20L)

internal inline fun continuationModuleRotatedRemainder(value: Int, bits: Int, distance: Int,
                                                       block: (Long) -> Long): Long =
    if (value % (bits or 1).rotateRight(distance) == 0) block(30L) else block(40L)

internal inline fun continuationModuleRotatedZeroControl(enabled: Boolean, bits: Int, distance: Int,
                                                         block: (Long) -> Long): Long =
    if (enabled && 48 / bits.rotateLeft(distance) > 2) block(50L) else block(60L)

internal inline fun continuationModuleRotatedOpaqueControl(enabled: Boolean, distance: Int, supply: () -> Long,
                                                           block: (Long) -> Long): Long =
    if (enabled && 96L / (supply() or 1L).rotateRight(distance) > 2L) block(70L) else block(80L)

internal inline fun continuationModuleCertainWrapDivisor(value: Long, bits: Long, block: (Long) -> Long): Long =
    if (value / (((bits ushr 1) xor Long.MIN_VALUE) + (Long.MIN_VALUE or 2L)) <= 4L) block(10L) else block(20L)

internal inline fun continuationModuleBoundedProductDivisor(value: Int, bits: Int, block: (Long) -> Long): Long =
    if (value % (((bits and 3) or 2) * 2) == 0) block(30L) else block(40L)

internal inline fun continuationModuleWrappingProductControl(enabled: Boolean, value: Int, bits: Int,
                                                            block: (Long) -> Long): Long =
    if (enabled && value / ((bits or Int.MIN_VALUE) * 2) < 0) block(50L) else block(60L)

internal inline fun continuationModuleComputedCallback(value: Long, scale: Long, block: (Long) -> Long): Long =
    block(value * scale + 1L)

internal inline fun continuationModuleComputedRelay(value: Long, block: (Long) -> Long): Long =
    continuationModuleComputedCallback(value + 2L, 3L, block)

internal inline fun continuationModuleComputedBinding(value: Long, scale: Long, block: (Long) -> Long): Long {
    val shifted = value - scale
    return block(shifted)
}

internal inline fun continuationModuleComputedChoice(value: Long, scale: Long, block: (Long) -> Long): Long =
    block(if (scale != 0L) value / scale else 7L)

internal inline fun continuationModuleComputedOpaque(supply: () -> Long, block: (Long) -> Long): Long =
    block(supply())

internal inline fun continuationModuleCrossImmediate(value: Long, crossinline block: (Long) -> Long): Long =
    block(value)

internal inline fun continuationModuleCrossRelay(value: Long, crossinline block: (Long) -> Long): Long =
    continuationModuleCrossImmediate(value + 2L, block)

internal inline fun continuationModuleCrossDeferred(value: Long, crossinline block: (Long) -> Long): () -> Long =
    { block(value) }

internal inline fun continuationModuleCrossRepeated(value: Long, crossinline block: (Long) -> Long): Long =
    block(value) + block(value)

internal inline fun continuationModuleDerivedDivisor(value: Long, bits: Long, block: (Long) -> Long): Long {
    val divisor = bits and 3L
    val quotient = if (divisor != 0L) value / divisor else 7L
    return block(quotient + 2L)
}

internal inline fun continuationModuleDerivedBranch(value: Long, bits: Long, block: (Long) -> Long): Long {
    val bounded = bits and 7L
    return if (bounded >= 4L) block(value + bounded) else block(value - bounded)
}

internal inline fun continuationModuleMutableBindingControl(value: Long, bits: Long, block: (Long) -> Long): Long {
    var divisor = bits and 3L
    divisor += 1L
    return block(value / divisor)
}

internal inline fun continuationModuleTryComputed(value: Long, fallback: Long, block: (Long) -> Long): Long =
    try {
        block(value + 2L)
    } catch (_: IllegalStateException) {
        fallback
    } finally {
        Unit
    }

internal inline fun continuationModuleTryForwarded(value: Long, block: (Long) -> Long): Long =
    try {
        continuationModuleTryComputed(value + 1L, 23L, block)
    } catch (_: IllegalArgumentException) {
        29L
    }

internal inline fun continuationModuleTryRetry(value: Long, block: (Long) -> Long): Long =
    try {
        block(value)
    } catch (_: IllegalStateException) {
        block(value + 1L)
    }

internal inline fun continuationModuleElvisCallback(value: Long?, fallback: Long, block: (Long) -> Long): Long =
    block(value ?: fallback)

internal inline fun continuationModuleNullableWidenRelay(value: Int?, fallback: Long, block: (Long) -> Long): Long =
    continuationModuleElvisCallback(value?.toLong(), fallback + 2L, block)

internal inline fun continuationModuleElvisSupplier(value: Long?, fallback: () -> Long, block: (Long) -> Long): Long =
    block(value ?: fallback())

internal inline fun continuationModuleChooseAuthored(chooseLeft: Boolean, value: Long,
                                                    left: (Long) -> Long, right: (Long) -> Long): Long =
    if (chooseLeft) left(value + 2L) else right(value - 2L)

internal inline fun continuationModuleBothAuthored(value: Long, left: (Long) -> Long, right: (Long) -> Long): Long =
    left(value) + right(value + 2L)

internal inline fun continuationModuleRelayAuthored(flag: Long, value: Long,
                                                   left: (Long) -> Long, right: (Long) -> Long): Long =
    if (flag < 0L) continuationModuleComputedCallback(value, 2L, left)
    else if (flag == 0L) continuationModuleComputedRelay(value, right)
    else continuationModuleComputedCallback(value, 3L, left)

internal inline fun continuationModulePartialSelectionControl(flag: Long, value: Long,
                                                              left: (Long) -> Long, right: (Long) -> Long): Long =
    if (flag < 0L) left(value) else left(value) + right(value + 1L)

internal inline fun continuationModuleSubjectSelection(flag: Long, value: Long,
                                                       left: (Long) -> Long, right: (Long) -> Long): Long =
    when (val key = flag + 1L) {
        -1L, 0L -> left(value + key)
        in 1L..3L -> continuationModuleComputedCallback(value + key, 2L, right)
        else -> continuationModuleComputedRelay(value + key, left)
    }

internal fun readContinuationSelectionSubject(flag: Long, reads: LongArray): Long {
    reads[0] += 1L
    return flag
}

internal inline fun continuationModuleImpureSubjectSelection(flag: Long, value: Long, reads: LongArray,
                                                             left: (Long) -> Long, right: (Long) -> Long): Long =
    when (readContinuationSelectionSubject(flag, reads)) {
        1L -> right(value + 1L)
        else -> left(value)
    }

internal inline fun continuationModuleOrderedGuardArgument(value: Long, divisor: Long, alternate: Long,
                                                           block: (Long) -> Long): Long =
    block(if (divisor == 0L) 9L else if (alternate == 0L) value / divisor else value / alternate)

internal inline fun continuationModuleUnprovedOrderedGuardArgument(value: Long, divisor: Long, alternate: Long,
                                                                   block: (Long) -> Long): Long =
    block(if (divisor == 0L) 9L else if (alternate > 0L) value / divisor else value / alternate)

internal inline fun continuationModuleLowestIntBit(value: Int, bits: Int, block: (Long) -> Long): Long =
    block((if (bits == 0) 17 else value / (bits and -bits)).toLong())

internal inline fun continuationModuleLowestLongBit(value: Long, bits: Long, block: (Long) -> Long): Long =
    block(if (bits == 0L) 17L else value / (-bits and bits))

internal inline fun continuationModuleDifferentBitOperands(value: Long, bits: Long, other: Long,
                                                          block: (Long) -> Long): Long =
    block(if (bits == 0L) 17L else value / (bits and -other))

internal inline fun continuationModuleOffsetIntXor(value: Int, bits: Int, block: (Long) -> Long): Long =
    block((value / (bits xor (bits - 1))).toLong())

internal inline fun continuationModuleOffsetLongXor(value: Long, bits: Long, block: (Long) -> Long): Long =
    block(value / ((bits + 1L) xor bits))

internal inline fun continuationModuleDifferentOffsetXor(value: Long, bits: Long, other: Long,
                                                        block: (Long) -> Long): Long =
    block(value / (bits xor (other - 1L)))

internal inline fun continuationModuleBranchDivisor(value: Long, divisor: Long, alternate: Long,
                                                    block: (Long) -> Long): Long =
    if (divisor == 0L) block(9L) else if (alternate == 0L) block(value / divisor) else block(value / alternate)

internal inline fun continuationModuleOrDivisorControl(value: Long, divisor: Long, allow: Boolean,
                                                       block: (Long) -> Long): Long =
    if (divisor != 0L || allow) block(value / divisor) else block(9L)

internal inline fun continuationModuleRelayGuardArgument(value: Long, block: (Long) -> Long): Long = block(value)

internal inline fun continuationModuleRelayBranchDivisor(value: Long, divisor: Long, alternate: Long,
                                                         block: (Long) -> Long): Long =
    if (divisor == 0L) block(9L)
    else if (alternate == 0L) continuationModuleRelayGuardArgument(value / divisor, block)
    else continuationModuleRelayGuardArgument(value / alternate, block)

internal inline fun continuationModuleRelayOrDivisorControl(value: Long, divisor: Long, allow: Boolean,
                                                            block: (Long) -> Long): Long =
    if (divisor != 0L || allow) continuationModuleRelayGuardArgument(value / divisor, block) else block(9L)

internal inline fun continuationModuleNestedGuardAlias(value: Long, divisor: Long, alternate: Long,
                                                       block: (Long) -> Long): Long =
    if (divisor == 0L) block(9L) else {
        val safe = divisor
        if (alternate == 0L) block(value / safe) else continuationModuleRelayGuardArgument(value / alternate, block)
    }

internal inline fun continuationModuleOrGuardAlias(value: Long, divisor: Long, allow: Boolean,
                                                   block: (Long) -> Long): Long =
    if (divisor != 0L || allow) {
        val maybeZero = divisor
        block(value / maybeZero)
    } else block(9L)

internal inline fun continuationModuleSubjectGuardDivisor(value: Long, divisor: Long, alternate: Long,
                                                          block: (Long) -> Long): Long =
    when (val saved = divisor) {
        0L, 1L -> block(9L)
        else -> when (alternate) {
            0L -> block(value / saved)
            else -> continuationModuleRelayGuardArgument(value / alternate, block)
        }
    }

internal inline fun continuationModuleSubjectLabelControl(value: Long, divisor: Long,
                                                          block: (Long) -> Long): Long =
    when (val maybeZero = divisor) {
        1L -> block(9L)
        else -> block(value / maybeZero)
    }

internal inline fun continuationModuleRangeGuardDivisor(value: Long, divisor: Long, alternate: Long,
                                                        block: (Long) -> Long): Long =
    when (val saved = divisor) {
        in -1L..1L -> block(9L)
        else -> if (alternate !in 0L..<2L) continuationModuleRelayGuardArgument(value / alternate, block)
                else block(value / saved)
    }

internal inline fun continuationModuleRangeGuardControl(value: Long, divisor: Long,
                                                        block: (Long) -> Long): Long =
    when (val maybeZero = divisor) {
        in -2L..<0L, in 1L..2L -> block(9L)
        else -> block(value / maybeZero)
    }

// P5-351 (matrix 1.15) — the shaped-text **buffer** family of `TextServerExtension`: the nineteen virtuals that create,
// copy, slice, clear and carry per-buffer attributes, taken from the accessor block at
// `servers/text/text_server_extension.cpp:1211-1329` and `:1425-1437`. Deliberately excludes the run/span/glyph block
// (`:1331` onward) because four of those members hand out or take addresses — see
// `logs/development/text-server-font-state-p5-350.txt` for the split and for why the split is not a single gate.
//
// Every getter here is the same four-line shim the font-metadata family is: open the function, seed the return slot,
// `GDVIRTUAL_CALL`, `return ret;`. What this block adds over that family is that **none of its seeds is non-zero**:
// `RID ret;` (:1426 for `shaped_text_substr`, :1432 for `shaped_text_get_parent`), `bool ret = false;` (:1308
// `shaped_text_add_string`, :1314 `shaped_text_add_object`, :1320 `shaped_text_resize_object`), `String ret;` (:1262),
// `int64_t ret = 0` (:1272 `shaped_text_get_custom_ellipsis`, :1302 `shaped_text_get_spacing`), `bool ret = false`
// (:1282 preserve_invalid, :1292 preserve_control). So the three-outcome separation P5-350 got from seeds
// (`weight` 400 at :567) cannot be got from seeds here: a name left out of the table answers exactly what a name
// present and unanswered does. The evidence this driver relies on is instead
//  * the two **creation arguments** — `_create_shaped_text(direction, orientation)` is the only member of the class
//    whose constructor-shaped call carries arguments at all (`:1213`), so a buffer that reads back RTL/vertical
//    without any setter having run proves two enum arguments crossed a virtual slot;
//  * the three **bool-returning** members, which the fixture answers `true` only for the exact argument list the
//    driver is about to send and `false` for a perturbed one. A dropped or zeroed argument turns the true call false,
//    and a fixture that ignored its arguments would turn the perturbed calls true; both halves are asserted, so neither
//    can pass by accident;
//  * the **ledger and counters**, which are the only witness that a void setter ran at all: seven of the nineteen are
//    `GDVIRTUAL_CALL` with no return slot (`:1218` clear, `:1254` bidi, `:1258` punctuation, `:1268` ellipsis,
//    `:1278` preserve_invalid, `:1288` preserve_control, `:1298` spacing).
//
// The handles are borrowed from the primary interface the way P5-350 borrows fonts: the driver calls
// `primary.create_shaped_text()` and hands the RID to `kotlin_offer_shaped`, so the provider never invents an address
// the engine's `RID_Alloc` did not, and `primary.has(rid)` stays true after `server.free_rid(rid)` — that pair is the
// control on "the script forgot it", as opposed to "the engine did".
//
// The row table is keyed by buffer, not global: `duplicate` is specified to copy the source buffer's content
// (`servers/text/text_server.h` contract, and `TextServerAdvanced::shaped_text_duplicate` at
// `modules/text_server_adv/text_server_adv.cpp` clones the `ShapedTextDataAdvanced`), so the driver asserts the copy
// carries the attributes written to the source and the freshly created buffer does not.
package test.project

import godot.api.InlineAlignment
import godot.api.TextServer
import godot.api.TextServerExtension
import godot.scripting.RID
import godot.scripting.Vector2

class KotlinShapedTextBufferTextServer : TextServerExtension() {
    private val buffers = HashMap<RID, HashMap<String, Any?>>()
    private val order = mutableListOf<RID>()
    private val queue = mutableListOf<RID>()
    private val asked = mutableListOf<String>()
    private var expects: HashMap<String, Any?> = HashMap()
    private var creates = 0L
    private var dupes = 0L
    private var subs = 0L
    private var clears = 0L
    private var strues = 0L
    private var objs = 0L
    private var sets = 0L
    private var gets = 0L
    private var refused = 0L
    private var falses = 0L

    // The argument values `_shaped_text_add_string` and `_shaped_text_add_object` must arrive with for the fixture to
    // answer true. Holding them here (rather than as literals in each virtual) is what lets the driver perturb one
    // argument per call and still expect the unperturbed call to succeed.
    fun kotlin_expect(text: String, fontIds: List<Long>, size: Long, features: Map<String, Long>, language: String,
        meta: Any?, key: Any?, objSize: Vector2, align: Long, length: Long, baseline: Double) {
        expects["text"] = text
        expects["font_ids"] = fontIds
        expects["size"] = size
        expects["features"] = features
        expects["language"] = language
        expects["meta"] = meta
        expects["key"] = key
        expects["objSize"] = objSize
        expects["align"] = align
        expects["length"] = length
        expects["baseline"] = baseline
    }

    fun kotlin_offer_shaped(rid: RID) {
        queue.add(rid)
    }

    fun kotlin_reset_counters() {
        asked.clear()
        creates = 0L
        dupes = 0L
        subs = 0L
        clears = 0L
        strues = 0L
        objs = 0L
        sets = 0L
        gets = 0L
        refused = 0L
        falses = 0L
    }

    fun kotlin_state(): String = "script=KotlinShapedTextBufferTextServer buffers=${buffers.size} " +
        "order=${order.size} pending=${queue.size} creates=$creates dupes=$dupes subs=$subs clears=$clears " +
        "strings=$strues objects=$objs sets=$sets gets=$gets refused=$refused falses=$falses"

    fun kotlin_ledger(): String = "asked=${asked.joinToString(";") { "'$it'" }}"

    private fun row(rid: RID): HashMap<String, Any?>? = buffers[rid]

    private fun longOf(rid: RID, name: String): Long = (row(rid)?.get(name) as? Long) ?: 0L

    private fun boolOf(rid: RID, name: String): Boolean = (row(rid)?.get(name) as? Boolean) ?: false

    private fun stringOf(rid: RID, name: String): String = (row(rid)?.get(name) as? String) ?: ""

    // ---- lifecycle ---------------------------------------------------------------------------------------------
    fun _get_name(): String = "Kotlin shaped text buffer provider probe"

    fun _get_short_name(): String = "kotlin-shaped-buffer-probe"

    fun _has(rid: RID): Boolean = buffers.containsKey(rid)

    fun _free_rid(rid: RID) {
        buffers.remove(rid)
        order.remove(rid)
        for (other in buffers.values) {
            if (other["parent"] == rid) other["parent"] = RID(0L)
        }
    }

    fun _cleanup() {
        buffers.clear()
        order.clear()
        queue.clear()
    }

    // ---- the buffer lifecycle --------------------------------------------------------------------------------
    // The only creation call in the class that carries arguments (`text_server_extension.cpp:1213`), so the pair
    // `buffers` answers for a handle it took is the proof both enums arrived.
    fun _create_shaped_text(direction: TextServer.Direction, orientation: TextServer.Orientation): RID {
        asked.add("create")
        val rid = if (queue.isNotEmpty()) queue.removeAt(0) else RID(0L)
        if (!rid.isValid) {
            refused++
            return RID(0L)
        }
        buffers[rid] = hashMapOf("direction" to direction.value, "orientation" to orientation.value)
        order.add(rid)
        creates++
        return rid
    }

    fun _shaped_text_duplicate(rid: RID): RID {
        asked.add("duplicate")
        val source = row(rid) ?: run { refused++; return RID(0L) }
        val copy = if (queue.isNotEmpty()) queue.removeAt(0) else RID(0L)
        if (!copy.isValid) {
            refused++
            return RID(0L)
        }
        buffers[copy] = HashMap(source)
        order.add(copy)
        dupes++
        return copy
    }

    fun _shaped_text_substr(rid: RID, start: Long, length: Long): RID {
        asked.add("substr")
        val source = row(rid) ?: run { refused++; return RID(0L) }
        val slice = if (queue.isNotEmpty()) queue.removeAt(0) else RID(0L)
        if (!slice.isValid) {
            refused++
            return RID(0L)
        }
        buffers[slice] = HashMap(source).apply {
            put("parent", rid)
            put("start", start)
            put("length", length)
        }
        order.add(slice)
        subs++
        return slice
    }

    // The seed for this one is an invalid handle (:1432), which is also what the fixture answers for a root buffer;
    // the ledger token is what keeps the two apart.
    fun _shaped_text_get_parent(rid: RID): RID {
        asked.add("parent")
        gets++
        return (row(rid)?.get("parent") as? RID) ?: RID(0L)
    }

    fun _shaped_text_clear(rid: RID) {
        asked.add("clear=")
        val keep = row(rid) ?: return
        val direction = keep["direction"]
        val orientation = keep["orientation"]
        keep.clear()
        keep["direction"] = direction
        keep["orientation"] = orientation
        clears++
        sets++
    }

    // ---- the three bool-returning pushes -----------------------------------------------------------------------
    // `text_server_extension.cpp:1309`: seven arguments, of which one is a `typedarray::RID`, one a `Dictionary` and
    // one a bare `Variant`. Answering true only for the exact tuple the driver sends makes every one of those seven
    // an observable.
    fun _shaped_text_add_string(rid: RID, text: String, fonts: Any?, size: Long,
        features: Any?, language: String, meta: Any?): Boolean {
        asked.add("add_string")
        val fontIds = (fonts as? List<*>)?.map { (it as? RID)?.id }
        val ok = row(rid) != null && text == expects["text"] && fontIds == expects["font_ids"] && size == expects["size"] &&
            features == expects["features"] && language == expects["language"] && meta == expects["meta"]
        if (!ok) {
            falses++
            return false
        }
        val table = row(rid) ?: return false
        table["text"] = text
        table["text_len"] = text.length.toLong()
        strues++
        return true
    }

    fun _shaped_text_add_object(rid: RID, key: Any?, size: Vector2, inline_align: InlineAlignment, length: Long,
        baseline: Double): Boolean {
        asked.add("add_object")
        val ok = row(rid) != null && key == expects["key"] && size == expects["objSize"] &&
            inline_align.value == expects["align"] && length == expects["length"] &&
            baseline == expects["baseline"]
        if (!ok) {
            falses++
            return false
        }
        val table = row(rid) ?: return false
        // Components rather than the `Vector2` itself: the witness string then does not depend on the data class's
        // generated `toString`, and the four fields the engine passes are each visible on their own.
        table["obj:$key"] = listOf(size.x, size.y, inline_align.value, length, baseline)
        objs++
        return true
    }

    fun _shaped_text_resize_object(rid: RID, key: Any?, size: Vector2, inline_align: InlineAlignment,
        baseline: Double): Boolean {
        asked.add("resize_object")
        val table = row(rid) ?: run { falses++; return false }
        val stored = table["obj:$key"] as? List<*>
        if (stored == null || key != expects["key"]) {
            falses++
            return false
        }
        // `length` is the field `shaped_text_resize_object` does not take (six parameters at `:1315`, five at `:1321`),
        // so it is copied out of the row the earlier push wrote.
        table["obj:$key"] = listOf(size.x, size.y, inline_align.value, stored[3], baseline)
        objs++
        return true
    }

    // ---- per-buffer attributes ---------------------------------------------------------------------------------
    fun _shaped_text_set_custom_punctuation(rid: RID, punct: String) {
        asked.add("punct=")
        row(rid)?.put("punct", punct)
        sets++
    }

    fun _shaped_text_get_custom_punctuation(rid: RID): String {
        asked.add("punct")
        gets++
        return stringOf(rid, "punct")
    }

    fun _shaped_text_set_custom_ellipsis(rid: RID, char: Long) {
        asked.add("ellipsis=")
        row(rid)?.put("ellipsis", char)
        sets++
    }

    fun _shaped_text_get_custom_ellipsis(rid: RID): Long {
        asked.add("ellipsis")
        gets++
        return longOf(rid, "ellipsis")
    }

    fun _shaped_text_set_preserve_invalid(rid: RID, enabled: Boolean) {
        asked.add("pinvalid=")
        row(rid)?.put("pinvalid", enabled)
        sets++
    }

    fun _shaped_text_get_preserve_invalid(rid: RID): Boolean {
        asked.add("pinvalid")
        gets++
        return boolOf(rid, "pinvalid")
    }

    fun _shaped_text_set_preserve_control(rid: RID, enabled: Boolean) {
        asked.add("pcontrol=")
        row(rid)?.put("pcontrol", enabled)
        sets++
    }

    fun _shaped_text_get_preserve_control(rid: RID): Boolean {
        asked.add("pcontrol")
        gets++
        return boolOf(rid, "pcontrol")
    }

    fun _shaped_text_set_spacing(rid: RID, spacing: TextServer.SpacingType, value: Long) {
        asked.add("spacing${spacing.value}=")
        row(rid)?.put("spacing:${spacing.value}", value)
        sets++
    }

    fun _shaped_text_get_spacing(rid: RID, spacing: TextServer.SpacingType): Long {
        asked.add("spacing${spacing.value}")
        gets++
        return longOf(rid, "spacing:${spacing.value}")
    }

    // The one `Array` in the block (`:1254`): a `GDVIRTUAL_CALL` with no return slot, so the only witness is the
    // element list the script saw.
    fun _shaped_text_set_bidi_override(rid: RID, override: Any?) {
        asked.add("bidi=")
        val entries = override as? List<*> ?: run { falses++; return }
        row(rid)?.put("bidi", entries)
        sets++
    }

    fun kotlin_bidi(rid: RID): String {
        val list = row(rid)?.get("bidi") as? List<*> ?: return emptyList<Any?>().joinToString(",")
        return list.joinToString(",") { it?.toString() ?: "_" }
    }

    // The creation arguments as the script actually received them. `shaped_text_get_direction`/`get_orientation` are
    // left undeclared on purpose: they belong to `kotlin_text_layout_policy.kt`, and a provider that stores the pair
    // without answering the getters is also the case where the driver reads the engine's seed (`:1232` AUTO,
    // `:1248` HORIZONTAL) instead of the stored value.
    fun kotlin_created(rid: RID): String =
        "dir=${longOf(rid, "direction")} ori=${longOf(rid, "orientation")}"

    fun kotlin_text(rid: RID): String = stringOf(rid, "text")

    fun kotlin_object(rid: RID, key: Any?): String {
        val stored = row(rid)?.get("obj:$key") as? List<*> ?: return emptyList<Any?>().joinToString(",")
        return stored.joinToString(",") { it?.toString() ?: "_" }
    }

    fun kotlin_order(): String = order.joinToString(",") { if (it.isValid) "b" else "x" }
}

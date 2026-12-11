// P5-352 (matrix 1.15) — the run/span half of `TextServerExtension`: the thirteen virtuals of
// `servers/text/text_server_extension.cpp:1337-1423` that no other fixture answers, driven through
// `KotlinShapedRunSpanTextServer`. Two of that block's fifteen names are left out on purpose:
// `_shaped_get_run_font_size` (`:1401`) and `_shaped_get_run_direction` (`:1413`) belong to
// `kotlin_text_run_width.kt`, and leaving them undeclared *here* is what puts their seeds in front of the driver —
// `int ret = 0` (`:1402`) and `TextServer::Direction ret = TextServer::DIRECTION_LTR` (`:1414`) on a buffer whose
// armed row says size 42 and RTL. Two fixtures claiming one virtual would be a coverage lie; this one claims thirteen
// and reads the seeds of the other two.
//
// Unlike the buffer block of P5-351, this block's seeds carry evidence, because four of its members return a bare
// `Variant` and they are not seeded alike: `Variant ret = false;` at `:1362` (`_shaped_get_span_object`) against
// `Variant ret;` at `:1344` (`_shaped_get_span_meta`), `:1350` (`_shaped_get_span_embedded_object`) and `:1420`
// (`_shaped_get_run_object`). Same declared return type, two different seeds, and the pair is only visible when
// nothing is declared — which is the quiet twin's job (`kotlin_shaped_run_span_quiet_text_server.kt`), mounted
// alongside this one by the same driver so all four reads happen in one run.
//
// What this fixture is **not** is a shaper. It holds a per-handle table of spans and runs that the driver arms
// through `kotlin_expect_span` / `kotlin_expect_run`, and the virtuals read that table. The claim is about
// marshalling and ownership, not about text layout: that an `int64_t p_index` arrives as the index that was sent
// (every row answers differently, so a dropped or zeroed index shows up as the wrong row rather than as an empty
// answer), that a `Vector2i` return slot carries both components (`:1383`, `:1389`, marshalled through
// `godot/binding/MathMarshalling.kt:100`), that a `typedarray::RID` and a `Dictionary` cross into a *void* virtual
// (`:1367`, whose ClassDB default `DEFVAL(Dictionary())` at `servers/text/text_server.cpp:461` is the only reason a
// four-argument call differs from a five-argument one), and that a borrowed font RID comes back as the handle it was,
// not as a fresh one.
//
// Counters and the expected ledger are the driver's own (`kotlin_state` / `kotlin_ledger`), built here as the calls
// happen so the record cannot drift from the order it describes. Not attempted, with the reason: the glyph arrays
// (`:1474`, `:1480`, `:1534`), the `&CaretInfo` out-argument (`:1619`), the layout passes (`:1439`-`:1463`) and the
// draw pair (`:1650`, `:1662`) need respectively the pointer decision, a laid-out buffer and an `RD` texture;
// `run_object` is armed with an integer key only, because a real embedded object is a `Ref` no script needs to hold.
package test.project

import godot.api.TextServerExtension
import godot.scripting.RID
import godot.scripting.Vector2i

class KotlinShapedRunSpanTextServer : TextServerExtension() {
    private val buffers = HashMap<RID, HashMap<String, Any?>>()
    private val order = mutableListOf<RID>()
    private val asked = mutableListOf<String>()
    private var expects: HashMap<String, Any?> = HashMap()
    private var updates = 0L
    private var sets = 0L
    private var gets = 0L
    private var falses = 0L
    private var refused = 0L

    // Arms one handle: how many spans it reports, and the row each index answers with. The driver writes the
    // expectation and reads the same numbers back through the engine's own public methods.
    fun kotlin_expect_span(rid: RID, count: Long, index: Long, text: String, meta: Any?, embedded: Any?,
        obj: Any?) {
        val table = row(rid) ?: return
        table["span_count"] = count
        table["span:$index"] = listOf(text, meta, embedded, obj)
        sets++
    }

    fun kotlin_expect_run(rid: RID, count: Long, index: Long, text: String, start: Long, finish: Long,
        glyphStart: Long, glyphFinish: Long, font: RID, size: Long, language: String, obj: Any?) {
        val table = row(rid) ?: return
        table["run_count"] = count
        table["run:$index"] = listOf(text, start, finish, glyphStart, glyphFinish, font, size, language, obj)
        sets++
    }

    // The tuple `_shaped_set_span_update_font` must arrive with for this fixture to record a row. Armed separately
    // from the run rows because the write takes its own font list: the driver sends a two-element list here, which no
    // single run row ever holds.
    fun kotlin_expect_update(fontIds: List<Long>, size: Long, features: Map<String, Long>) {
        expects["font_ids"] = fontIds
        expects["size"] = size
        expects["features"] = features
        sets++
    }

    fun kotlin_offer_shaped(rid: RID) {
        if (buffers.containsKey(rid)) {
            refused++
            return
        }
        buffers[rid] = HashMap<String, Any?>()
        order.add(rid)
    }

    fun kotlin_reset_counters() {
        asked.clear()
        updates = 0L
        sets = 0L
        gets = 0L
        falses = 0L
        refused = 0L
    }

    fun kotlin_state(): String = "script=KotlinShapedRunSpanTextServer buffers=${buffers.size} " +
        "order=${order.size} updates=$updates sets=$sets gets=$gets falses=$falses refused=$refused"

    fun kotlin_ledger(): String = "asked=${asked.joinToString(";") { "'$it'" }}"

    // Stored rows, flattened by hand so the assertion does not depend on a generated `toString`.
    fun kotlin_span(rid: RID, index: Long): String {
        val stored = stored(rid, "span:$index") ?: return ""
        return "${stored[0]}|${stored[1]}|${stored[2]}|${stored[3]}"
    }

    // The font handle is printed as its id, not as the `RID` data class: the witness string then does not depend on
    // a generated `toString`, and the driver can compare it against the integer it got from the RID it allocated.
    fun kotlin_run(rid: RID, index: Long): String {
        val stored = stored(rid, "run:$index") ?: return ""
        return "${stored[0]}|${stored[1]},${stored[2]}|${stored[3]},${stored[4]}|${(stored[5] as RID).id}|" +
            "${stored[6]}|${stored[7]}|${stored[8]}"
    }

    fun kotlin_updated(rid: RID, index: Long): String {
        val stored = stored(rid, "update:$index") ?: return ""
        return "${stored[0]}|${stored[1]}|${stored[2]}"
    }

    fun kotlin_order(): String = order.joinToString(",") { it.id.toString() }

    private fun row(rid: RID): HashMap<String, Any?>? = buffers[rid]

    private fun stored(rid: RID, key: String): List<*>? = row(rid)?.get(key) as? List<*>

    private fun pair(rid: RID, key: String, first: Int, second: Int): Vector2i {
        val stored = stored(rid, key) ?: return Vector2i(0, 0)
        return Vector2i((stored[first] as Long).toInt(), (stored[second] as Long).toInt())
    }

    // ---- lifecycle ---------------------------------------------------------------------------------------------
    fun _get_name(): String = "Kotlin shaped run span provider probe"

    fun _get_short_name(): String = "kotlin-shaped-run-span-probe"

    fun _has(rid: RID): Boolean = buffers.containsKey(rid)

    fun _free_rid(rid: RID) {
        buffers.remove(rid)
        order.remove(rid)
    }

    fun _cleanup() {
        buffers.clear()
        order.clear()
        asked.clear()
    }

    // ---- the span block ----------------------------------------------------------------------------------------
    // `:1337` seeds `int64_t ret = 0` and `:1355` seeds an empty `String`. Both are armed here, so the answer is the
    // fixture's; the zero-count case is kept for the *unarmed* handle, where the fixture's blank coincides with the
    // seed and only the ledger token separates the two.
    fun _shaped_get_span_count(rid: RID): Long {
        asked.add("span_count")
        gets++
        return (row(rid)?.get("span_count") as? Long) ?: 0L
    }

    fun _shaped_get_span_text(rid: RID, index: Long): String {
        asked.add("span_text")
        gets++
        return stored(rid, "span:$index")?.get(0) as? String ?: ""
    }

    // Three `Variant` readers armed with three different underlying types — an integer meta, a string embedded
    // object, a boolean span object — so a marshalling that flattens them is visible.
    fun _shaped_get_span_meta(rid: RID, index: Long): Any? {
        asked.add("span_meta")
        gets++
        return stored(rid, "span:$index")?.get(1)
    }

    fun _shaped_get_span_embedded_object(rid: RID, index: Long): Any? {
        asked.add("span_embedded")
        gets++
        return stored(rid, "span:$index")?.get(2)
    }

    fun _shaped_get_span_object(rid: RID, index: Long): Any? {
        asked.add("span_object")
        gets++
        return stored(rid, "span:$index")?.get(3)
    }

    // `:1367` — the block's only write, and the only virtual in this family with `typedarray::RID` plus `Dictionary`
    // arguments on a `void` return, so nothing but the ledger and the recorded row proves it ran. The row is written
    // only when the tuple matches what the driver armed, which makes each of the four arguments an observable.
    fun _shaped_set_span_update_font(rid: RID, index: Long, fonts: Any?, size: Long,
        features: Any?) {
        asked.add("update_font")
        val table = row(rid) ?: run { refused++; return }
        val fontRows = fonts as? List<*>
        val fontIds = fontRows?.map { (it as? RID)?.id }
        val featureRows = features as? Map<*, *>
        if (fontRows == null || fontIds != expects["font_ids"] || size != expects["size"] ||
            featureRows == null || featureRows != expects["features"]) {
            falses++
            return
        }
        table["update:$index"] = listOf(fontRows.size.toLong(), size, featureRows.keys.filterIsInstance<String>().sorted().joinToString("+"))
        updates++
        sets++
    }

    // ---- the run block -------------------------------------------------------------------------------------------
    fun _shaped_get_run_count(rid: RID): Long {
        asked.add("run_count")
        gets++
        return (row(rid)?.get("run_count") as? Long) ?: 0L
    }

    fun _shaped_get_run_text(rid: RID, index: Long): String {
        asked.add("run_text")
        gets++
        return stored(rid, "run:$index")?.get(0) as? String ?: ""
    }

    // The class's only two `Vector2i` returns (`:1383`, `:1389`) and the only place a `Vector2i` crosses a
    // TextServerExtension slot in this repo's fixtures. The strict `as Long` is deliberate: the driver armed these
    // components as GDScript integers, and if they ever arrive as something else this fixture should fail loudly
    // rather than answer `(0, 0)`, which is also what the engine seeds.
    fun _shaped_get_run_range(rid: RID, index: Long): Vector2i {
        asked.add("run_range")
        gets++
        return pair(rid, "run:$index", 1, 2)
    }

    fun _shaped_get_run_glyph_range(rid: RID, index: Long): Vector2i {
        asked.add("run_glyph_range")
        gets++
        return pair(rid, "run:$index", 3, 4)
    }

    // The borrowed-handle column: the driver gives the fixture a font RID *it* allocated through `primary`, and this
    // must return that exact handle. An invalid RID is also what the engine seeds (`:1396`), so only an armed row
    // tells the two apart; the ledger token covers the unarmed case.
    fun _shaped_get_run_font_rid(rid: RID, index: Long): RID {
        asked.add("run_font")
        gets++
        return (stored(rid, "run:$index")?.get(5) as? RID) ?: RID(0L)
    }

    fun _shaped_get_run_language(rid: RID, index: Long): String {
        asked.add("run_language")
        gets++
        return stored(rid, "run:$index")?.get(7) as? String ?: ""
    }

    fun _shaped_get_run_object(rid: RID, index: Long): Any? {
        asked.add("run_object")
        gets++
        return stored(rid, "run:$index")?.get(8)
    }
}

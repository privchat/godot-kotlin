extends SceneTree

# P5-352 (matrix 1.15) — the run/span half of `TextServerExtension`: the fifteen `(RID, int64 index)` readers and the
# one writer of `servers/text/text_server_extension.cpp:1337-1423`, driven through `KotlinShapedRunSpanTextServer`
# (thirteen of the fifteen) and `KotlinShapedRunSpanQuietTextServer` (none of them), both mounted in one run.
#
# This block is where the seeds are evidence, which is the opposite of P5-351's buffer block. Four members return a
# bare `Variant` and are not seeded alike: `Variant ret = false;` (`:1362`) against `Variant ret;` (`:1344`, `:1350`,
# `:1420`). Only a provider that declares *nothing* can show that, because an answering fixture replaces the seed; the
# quiet twin exists for that column, and the driver reads the names on both providers so the same call produces the
# script's value on one and `false`-against-`null` on the other. Two of the four empty-seed names
# (`_shaped_get_span_meta` `:1344`, `_shaped_get_span_embedded_object` `:1350`) are not read quietly, because they
# would duplicate `_shaped_get_run_object` `:1420` and cost a diagnostic each — see the next paragraph.
#
# `is_required` is not a mount rule but it is a call rule. `servers/text/text_server_extension.h:496-500` and `:501`
# declare the five `_shaped_get_span_*` readers and `_shaped_set_span_update_font` with the `_REQUIRED` suffix, and the
# generator emits a `$REQCHECK` after both the script-instance lookup and the extension lookup miss
# (`core/object/make_virtuals.py:101-104`), which calls `_gdvirtual_print_required_error` → one `ERR_PRINT`, once per
# virtual per process (`core/object/make_virtuals.py:214-220`). P5-350's quiet-twin note said no engine path consults
# the flag; that is right about the *decision to call* (the shim still returns its seed, which is what this probe
# asserts) and incomplete about the *side effect*. So the quiet rows are the nine `_shaped_get_run_*` names — none of
# which carries the suffix (`:512-520`) — plus exactly one required name, `_shaped_get_span_object`, kept because its
# `false` is the only seed in the block that differs from the fixture's own blank. The gate
# (`dev.py verify_shaped_run_span_text_server`) requires that one line and rejects any other diagnostic.
#
# Two more seeds appear on the *answering* fixture, because it deliberately does not declare them:
# `_shaped_get_run_font_size` (`:1401`, `int ret = 0` at `:1402`) and `_shaped_get_run_direction` (`:1413`,
# `TextServer::Direction ret = TextServer::DIRECTION_LTR` at `:1414`). They belong to `kotlin_text_run_width.kt`, and
# on this handle the armed row says size 42, so a `0` and a `1` can only be the engine's own slots. That the
# fixture records no ledger token for either is what separates "the script answered zero" from "the script was never
# asked" — the ledger is the script's record, so an absent token is a call that never reached it.
#
# Four claims carry the rest:
#  * the per-index tables. Six index-taking readers are armed with three rows that all answer differently, so a
#    dropped or zeroed `int64_t p_index` shows up as the wrong row rather than as an empty answer. The `Vector2i`
#    pair (`:1383`, `:1389`) is armed with distinct components because a return slot that lost one of them would
#    otherwise look like a zeroed row; `_shaped_get_run_font_rid` must give back the borrowed handle it was armed
#    with, per index, not a fresh one.
#  * the names, not only the indices. The fifteen members carry eight distinct signature hashes in the pinned dump:
#    `_shaped_get_span_meta`, `_shaped_get_span_embedded_object`, `_shaped_get_span_object` and
#    `_shaped_get_run_object` share `4069510997`, the `Vector2i` pair shares `4069534484`, the two counts share
#    `2198884583` and the three `String` readers share `1464764419`. Dispatch is by `StringName`
#    (`core/object/make_virtuals.py:20` builds it, `:5` calls through it), so every group above is armed with values
#    that differ *across names* as well as across indices — `span_text` and `run_text` never answer the same string —
#    which is what a hash-keyed table would get wrong and the ledger would not notice.
#  * the write. `_shaped_set_span_update_font` (`:1367`) is `void`, takes a `typedarray::RID` and a `Dictionary`, and
#    records a row only when the tuple matches the armed expectation. Every argument is perturbed once: the row the
#    accepted call wrote must survive the three rejections (`kotlin_updated` reads the same key), and the rejected
#    index-0 call must leave *its* row absent, which is the same claim made about the index from the other side. The
#    defaults round re-arms and then calls with four arguments, so the ClassDB `DEFVAL(Dictionary())` of
#    `servers/text/text_server.cpp:461` has to arrive as an empty dictionary for it to be accepted at all.
#  * the ledger and counters. The expected ledger is built by the helpers as they call, and `tallies` compares the
#    fixture's own `sets`/`gets`/`updates`/`falses`/`refused` against counts derived the same way, so neither side can
#    drift from the call order it describes.
#
# Not attempted, with the reason: `_shaped_text_get_glyphs` (`:1474`), `_shaped_text_sort_logical` (`:1480`) and
# `_shaped_text_get_ellipsis_glyphs` (`:1534`) return `GDExtensionPtr<const Glyph>`, `_shaped_text_get_carets` hands
# the script `&ret` of a `CaretInfo` (`:1618-1619`) — all four wait on the pointer decision; `fit_to_width` (`:1439`),
# `_tab_align` (`:1445`), `_shape` (`:1451`), `_update_breaks` (`:1457`) and `_update_justification_ops` (`:1463`)
# need a laid-out buffer, which this fixture does not build; the draw pair (`:1650`, `:1662`) needs an `RD` texture.
# No read is taken from `primary` with an index argument: `modules/text_server_adv/text_server_adv.cpp:5183` guards
# with `ERR_FAIL_INDEX_V`, so asking the native server for run 0 of an unshaped buffer would print an engine error
# line and the gate treats any diagnostic as a failure. Counts are read from `primary` instead, which answers 0 for a
# buffer nothing has shaped.

const PROVIDER := "Kotlin shaped run span provider probe"
const QUIET_PROVIDER := "Kotlin shaped run span quiet provider probe"

var failures := 0
var ledger: Array[String] = []
var sets_exp := 0
var gets_exp := 0
var updates_exp := 0
var falses_exp := 0
var refused_exp := 0


func _initialize() -> void:
	_run.call_deferred()


# Reads that the answering fixture declares: the token is what the script will record, and the count is the driver's
# own tally of the same calls.
func _read(server: TextServer, rid: RID, method: String, token: String, args: Array) -> Variant:
	ledger.append(token)
	gets_exp += 1
	return server.callv(method, [rid] + args)


# The one write of the block. The driver predicts whether the fixture will accept the tuple, and the fixture's own
# counters are compared against that prediction later, so a silent no-call and a refusal are different outcomes.
func _update(server: TextServer, rid: RID, index: int, fonts: Array, size: int, features: Dictionary,
		accepted: bool, owned: bool) -> void:
	ledger.append("update_font")
	if accepted and owned:
		updates_exp += 1
		sets_exp += 1
	elif owned:
		falses_exp += 1
	else:
		refused_exp += 1
	server.shaped_set_span_update_font(rid, index, fonts, size, features)


func _update_defaults(server: TextServer, rid: RID, index: int, fonts: Array, size: int) -> void:
	ledger.append("update_font")
	updates_exp += 1
	sets_exp += 1
	server.shaped_set_span_update_font(rid, index, fonts, size)


# Calls the fixture does not declare: the engine's seed comes back and the script records nothing.
func _seed(server: TextServer, rid: RID, method: String, args: Array) -> Variant:
	return server.callv(method, [rid] + args)


func _arm_span(server: TextServerExtension, rid: RID, count: int, index: int, text: String, meta: Variant,
		embedded: Variant, object: Variant) -> void:
	sets_exp += 1
	server.call("kotlin_expect_span", rid, count, index, text, meta, embedded, object)


func _arm_run(server: TextServerExtension, rid: RID, count: int, index: int, text: String, start: int,
		finish: int, glyph_start: int, glyph_finish: int, font: RID, size: int, language: String,
		object: Variant) -> void:
	sets_exp += 1
	server.call("kotlin_expect_run", rid, count, index, text, start, finish, glyph_start, glyph_finish, font,
		size, language, object)


func _arm_update(server: TextServerExtension, fonts: Array, size: int, features: Dictionary) -> void:
	sets_exp += 1
	var font_ids: Array[int] = []
	for font: RID in fonts:
		font_ids.append(font.get_id())
	server.call("kotlin_expect_update", font_ids, size, features)


func _ledger_of(server: TextServerExtension) -> String:
	return str(server.call("kotlin_ledger")).substr("asked=".length()).replace("'", "")


func _state_of(server: TextServerExtension) -> String:
	return str(server.call("kotlin_state"))


func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("SHAPED_RUN_SPAN_FAIL ", detail)


func _run() -> void:
	var primary := TextServerManager.get_primary_interface()
	var server := load("res://scripts/kotlin_shaped_run_span_text_server.kt").new() as TextServerExtension
	var quiet := load("res://scripts/kotlin_shaped_run_span_quiet_text_server.kt").new() as TextServerExtension
	if primary == null or server == null or quiet == null:
		print("SHAPED_RUN_SPAN_RESULT failures=1")
		quit(1)
		return
	var mounted := str(_state_of(server)).begins_with("script=KotlinShapedRunSpanTextServer") \
		and str(_state_of(quiet)).begins_with("script=KotlinShapedRunSpanQuietTextServer")
	var before := TextServerManager.get_interface_count()
	TextServerManager.add_interface(server)
	TextServerManager.add_interface(quiet)
	var registered := TextServerManager.get_interface_count() == before + 2 \
		and TextServerManager.find_interface(PROVIDER) == server \
		and TextServerManager.find_interface(QUIET_PROVIDER) == quiet \
		and server.get_name() == PROVIDER and server.get_short_name() == "kotlin-shaped-run-span-probe" \
		and quiet.get_short_name() == "kotlin-shaped-run-span-quiet-probe" \
		and TextServerManager.get_primary_interface() == primary

	# Four handles from the native server: three offered to the answering fixture, one to the quiet twin, and a fifth
	# that is never offered to anyone. The fixture allocates nothing; every RID in this run is borrowed.
	var a := primary.create_shaped_text()
	var b := primary.create_shaped_text()
	var c := primary.create_shaped_text()
	var q := primary.create_shaped_text()
	var unowned := primary.create_shaped_text()
	var fa := primary.create_font()
	var fb := primary.create_font()
	for h in [a, b, c]:
		server.call("kotlin_offer_shaped", h)
	# The duplicate offer is the fixture's own refusal column, separate from an unowned handle reaching a virtual.
	server.call("kotlin_offer_shaped", a)
	quiet.call("kotlin_offer_shaped", q)
	refused_exp += 1

	# ---- the span rows --------------------------------------------------------------------------------------------
	# Three different underlying `Variant` types across the three bare-Variant readers, and none of them `false`, so
	# no armed value can be mistaken for the seed of `:1362`.
	_arm_span(server, a, 2, 0, "span-一 Kotlin 形状", 11, "embedded-a", true)
	_arm_span(server, a, 2, 1, "span-二 abc", 22, "embedded-b", "flagged")
	var spans: bool = _read(server, a, "shaped_get_span_count", "span_count", []) == 2 \
		and _read(server, a, "shaped_get_span_text", "span_text", [0]) == "span-一 Kotlin 形状" \
		and _read(server, a, "shaped_get_span_text", "span_text", [1]) == "span-二 abc" \
		and _read(server, a, "shaped_get_span_meta", "span_meta", [0]) == 11 \
		and _read(server, a, "shaped_get_span_meta", "span_meta", [1]) == 22 \
		and _read(server, a, "shaped_get_span_embedded_object", "span_embedded", [0]) == "embedded-a" \
		and _read(server, a, "shaped_get_span_embedded_object", "span_embedded", [1]) == "embedded-b" \
		and _read(server, a, "shaped_get_span_object", "span_object", [0]) == true \
		and _read(server, a, "shaped_get_span_object", "span_object", [1]) == "flagged" \
		and str(server.call("kotlin_span", a, 0)) == "span-一 Kotlin 形状|11|embedded-a|true" \
		and str(server.call("kotlin_span", a, 1)) == "span-二 abc|22|embedded-b|flagged"

	# ---- the run rows ---------------------------------------------------------------------------------------------
	# Every row differs in all nine fields, so an index that arrived as zero would answer row 0 three times over, and
	# a `Vector2i` that lost a component would answer (0, 0) — the seed — rather than the armed pair.
	_arm_run(server, a, 3, 0, "Kotlin 形状", 3, 7, 1, 4, fa, 42, "zh_CN", 100)
	_arm_run(server, a, 3, 1, "abc", 8, 5, 5, 6, fb, 43, "en", 200)
	_arm_run(server, a, 3, 2, "last", 12, 1, 7, 9, fb, 44, "fr", 300)
	var runs: bool = _read(server, a, "shaped_get_run_count", "run_count", []) == 3 \
		and _read(server, a, "shaped_get_run_text", "run_text", [0]) == "Kotlin 形状" \
		and _read(server, a, "shaped_get_run_text", "run_text", [1]) == "abc" \
		and _read(server, a, "shaped_get_run_text", "run_text", [2]) == "last" \
		and _read(server, a, "shaped_get_run_range", "run_range", [0]) == Vector2i(3, 7) \
		and _read(server, a, "shaped_get_run_range", "run_range", [1]) == Vector2i(8, 5) \
		and _read(server, a, "shaped_get_run_range", "run_range", [2]) == Vector2i(12, 1) \
		and _read(server, a, "shaped_get_run_glyph_range", "run_glyph_range", [0]) == Vector2i(1, 4) \
		and _read(server, a, "shaped_get_run_glyph_range", "run_glyph_range", [1]) == Vector2i(5, 6) \
		and _read(server, a, "shaped_get_run_glyph_range", "run_glyph_range", [2]) == Vector2i(7, 9) \
		and _read(server, a, "shaped_get_run_font_rid", "run_font", [0]) == fa \
		and _read(server, a, "shaped_get_run_font_rid", "run_font", [1]) == fb \
		and _read(server, a, "shaped_get_run_font_rid", "run_font", [2]) == fb \
		and _read(server, a, "shaped_get_run_language", "run_language", [0]) == "zh_CN" \
		and _read(server, a, "shaped_get_run_language", "run_language", [1]) == "en" \
		and _read(server, a, "shaped_get_run_language", "run_language", [2]) == "fr" \
		and _read(server, a, "shaped_get_run_object", "run_object", [0]) == 100 \
		and _read(server, a, "shaped_get_run_object", "run_object", [2]) == 300 \
		and str(server.call("kotlin_run", a, 1)) == "abc|8,5|5,6|%d|43|en|200" % fb.get_id() \
		and str(server.call("kotlin_order")) == "%d,%d,%d" % [a.get_id(), b.get_id(), c.get_id()]

	# ---- the two blank columns --------------------------------------------------------------------------------
	# `b` is offered but never armed, so the fixture answers its own blanks and the ledger still records the call;
	# `unowned` is a handle the fixture was never told about, and gets its own refusal count.
	var blanks: bool = _read(server, b, "shaped_get_span_count", "span_count", []) == 0 \
		and _read(server, b, "shaped_get_run_count", "run_count", []) == 0 \
		and _read(server, b, "shaped_get_span_text", "span_text", [0]) == "" \
		and _read(server, b, "shaped_get_run_object", "run_object", [0]) == null \
		and _read(server, unowned, "shaped_get_run_count", "run_count", []) == 0 \
		and _read(server, unowned, "shaped_get_run_text", "run_text", [1]) == "" \
		and not server.has(unowned) and server.has(a) and quiet.has(q)

	# ---- the write: accepted, three perturbations, an absent row, the default dictionary -----------------------
	var fonts := [fa, fb]
	var features := { "liga": 0, "dlig": 1 }
	_arm_update(server, fonts, 43, features)
	_update(server, a, 1, fonts, 43, features, true, true)
	var wrote := str(server.call("kotlin_updated", a, 1)) == "2|43|dlig+liga"
	_update(server, a, 0, [fa], 43, features, false, true)
	_update(server, a, 1, fonts, 42, features, false, true)
	_update(server, a, 1, fonts, 43, { "liga": 1, "dlig": 1 }, false, true)
	_update(server, unowned, 1, fonts, 43, features, false, false)
	# The re-armed defaults round is the only way the ClassDB default is observable: four arguments must arrive as
	# `fonts=[fa]`, `size=44` and an *empty* feature dictionary, not as three arguments and a null.
	_arm_update(server, [fa], 44, {})
	_update_defaults(server, c, 2, [fa], 44)
	var updates: bool = wrote and str(server.call("kotlin_updated", a, 0)) == "" \
		and str(server.call("kotlin_updated", a, 1)) == "2|43|dlig+liga" \
		and str(server.call("kotlin_updated", c, 2)) == "1|44|" \
		and str(server.call("kotlin_updated", unowned, 1)) == ""

	# ---- the seeds of the two names this provider does not declare ---------------------------------------------
	var ledger_before := _ledger_of(server)
	var sized: bool = _seed(server, a, "shaped_get_run_font_size", [0]) == 0 \
		and _seed(server, a, "shaped_get_run_direction", [0]) == TextServer.DIRECTION_LTR \
		and _ledger_of(server) == ledger_before \
		and str(server.call("kotlin_run", a, 0)) == "Kotlin 形状|3,7|1,4|%d|42|zh_CN|100" % fa.get_id()

	# ---- the quiet twin: no script behind these names, so every answer is the engine's seed -----------------------
	# The six non-required run readers come first (`text_server_extension.h:512-520`), then the one required name this
	# probe accepts a diagnostic for: `false` from `:1362` against `null` from `:1420`, both declared `Variant`. The
	# `Vector2i` pair is here because its seed is an empty vector — indistinguishable from an answered zero, which is
	# exactly why the answering fixture is armed with non-zero components and this twin is not.
	var quiet_seeds: bool = _seed(quiet, q, "shaped_get_run_object", [0]) == null \
		and _seed(quiet, q, "shaped_get_run_count", []) == 0 \
		and _seed(quiet, q, "shaped_get_run_range", [0]) == Vector2i(0, 0) \
		and _seed(quiet, q, "shaped_get_run_glyph_range", [0]) == Vector2i(0, 0) \
		and _seed(quiet, q, "shaped_get_run_font_size", [0]) == 0 \
		and _seed(quiet, q, "shaped_get_run_direction", [0]) == TextServer.DIRECTION_LTR \
		and _seed(quiet, q, "shaped_get_span_object", [0]) == false

	# The same handles read through the native server: nothing was ever shaped there, so the counts say zero while
	# the scripted provider says two and three for the very same RID.
	var native: bool = primary.shaped_get_span_count(a) == 0 and primary.shaped_get_run_count(a) == 0 \
		and primary.shaped_get_run_count(b) == 0

	# ---- the two checkpoints the fixture answers for itself -------------------------------------------------------
	var ledger_ok: bool = _ledger_of(server) == ";".join(ledger)
	var state_mid := _state_of(server)
	var tallies: bool = state_mid.contains("updates=%d" % updates_exp) \
		and state_mid.contains("sets=%d" % sets_exp) and state_mid.contains("gets=%d" % gets_exp) \
		and state_mid.contains("falses=%d" % falses_exp) and state_mid.contains("refused=%d" % refused_exp) \
		and state_mid.contains("buffers=3") and state_mid.contains("order=3")

	# ---- release -------------------------------------------------------------------------------------------------
	server.free_rid(a)
	var dropped: bool = not server.has(a) and primary.has(a) and _read(server, a, "shaped_get_run_count",
		"run_count", []) == 0
	server.call("kotlin_reset_counters")
	for h in [a, b, c, unowned]:
		server.free_rid(h)
		primary.free_rid(h)
	quiet.free_rid(q)
	primary.free_rid(q)
	primary.free_rid(fa)
	primary.free_rid(fb)
	TextServerManager.remove_interface(server)
	TextServerManager.remove_interface(quiet)
	var unregistered := TextServerManager.get_interface_count() == before
	var state_after := _state_of(server)
	var restored := state_after.contains("buffers=0") and state_after.contains("order=0") \
		and state_after.contains("updates=0") and state_after.contains("sets=0") \
		and state_after.contains("gets=0") and state_after.contains("falses=0") \
		and state_after.contains("refused=0") and str(server.call("kotlin_ledger")) == "asked=" \
		and str(quiet.call("kotlin_state")).contains("buffers=0")

	var reference: WeakRef = weakref(server)
	var quiet_reference: WeakRef = weakref(quiet)
	server = null
	quiet = null
	await process_frame
	var released := reference.get_ref() == null and quiet_reference.get_ref() == null

	_check(mounted, "both fixtures instantiated and identified themselves")
	_check(registered, "two providers registered as interfaces, primary untouched")
	_check(spans, "the four span readers answered three Variant types per index")
	_check(runs, "the seven run readers answered per index, with both Vector2i and the borrowed font RID")
	_check(blanks, "an armed-but-unwritten handle answers blanks and an unowned one is refused")
	_check(updates, "the update truth table wrote one row and kept it through three rejections")
	_check(sized, "run_font_size 0 and run_direction LTR arrive from the engine with no ledger token")
	_check(quiet_seeds, "the quiet twin shows :1362 false against :1420 null, plus the empty Vector2i pair")
	_check(native, "the same RIDs read through the native server still answer zero runs and spans")
	_check(ledger_ok, "the fixture ledger is the driver's call order")
	_check(tallies, "the fixture counters are the driver's own tally")
	_check(dropped, "freeing a borrowed handle leaves the native buffer alone and forgets the rows")
	_check(unregistered, "interface count restored after both providers detach")
	_check(restored, "cleanup emptied every row and counter on both fixtures")
	_check(released, "both scripted providers were released")
	print("SHAPED_RUN_SPAN spans=%d runs=%d updates=%d falses=%d refused=%d ledger=%s tallies=%s" % [
		2, 3, updates_exp, falses_exp, refused_exp, ledger_ok, tallies])
	print("SHAPED_RUN_SPAN state=", state_after)
	print("SHAPED_RUN_SPAN_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

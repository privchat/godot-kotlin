extends SceneTree

# P5-351 (matrix 1.15) — the shaped-text **buffer** half of `TextServerExtension`: the nineteen virtuals between
# `servers/text/text_server_extension.cpp:1211` and `:1329` plus the two RID-returning readers at `:1425-1437`, driven
# through `KotlinShapedTextBufferTextServer`. The run/span/glyph block below `:1331` is not here because four of its
# members cross an address in one direction or the other: `_shaped_text_get_glyphs` returns a
# `GDExtensionPtr<const Glyph>` (`:1474`), `_shaped_text_sort_logical` (`:1480`) and `_shaped_text_get_ellipsis_glyphs`
# (`:1534`) likewise, and `_shaped_text_get_carets` hands the script `&ret`, the address of a `CaretInfo` (`:1619`).
# That is a binding decision, not a probe. The six direction/orientation virtuals of the same block are left to
# `kotlin_text_layout_policy.kt`, which owns them already.
#
# Three things carry the claims, because **none of this block's own seeds is non-zero**: `RID ret;` (`:1426`, `:1432`),
# `bool ret = false;` (`:1308`, `:1314`, `:1320`), `String ret;` (`:1262`), `int64_t ret = 0` (`:1272`, `:1302`),
# `bool ret = false` (`:1282`, `:1292`). A name left out of the script's table therefore answers what a name present and
# unanswered does, so an empty answer is not evidence of anything on its own. What is evidence:
#  * the creation pair. `GDVIRTUAL_CALL(_create_shaped_text, p_direction, p_orientation, ret)` (`:1213`) is the only
#    constructor-shaped call in the class that takes arguments, so a buffer whose stored pair reads back RTL/vertical
#    with no setter having run proves two enum arguments crossed the slot. Two of the three buffers are made with the
#    ClassDB defaults from `servers/text/text_server.cpp:421` in play (one argument, then zero) so a default that
#    arrives as *its* DEFVAL rather than as zero is part of the claim.
#  * the three bool-returning pushes. The fixture answers `true` only for the exact tuple the driver is about to send
#    and `false` otherwise, and every argument is perturbed once: a dropped or zeroed argument turns the true call
#    false, and a fixture that ignored its arguments turns the perturbed calls true. Asserting both halves means neither
#    can pass by accident. `_shaped_text_add_string` (`:1309`) is also the first slot this repo asks a script to
#    receive a `typedarray::RID`, a `Dictionary` and a bare `Variant` in one call, and an unowned handle pushed with a
#    correct tuple is the third column: it must come back false because the row, not the argument, is missing.
#  * the ledger and counters. Seven of the nineteen are `void` (`:1218`, `:1254`, `:1258`, `:1268`, `:1278`,
#    `:1288`, `:1298`), so nothing but the script can prove a write ran. The expected ledger is *built by the helpers as
#    they call*, not written out, so it cannot drift from the call order it claims to describe; the same helpers count
#    the calls, and `tallies` compares those counts against the fixture's own.
#
# `shaped_text_get_direction`/`_get_inferred_direction` are read here **without** being declared, which is how the
# block's two non-zero seeds appear in a driver assertion: `:1232` leaves `DIRECTION_AUTO` and `:1238` leaves
# `DIRECTION_LTR` in the slot for the same buffer — the pair being different is the point, since both are the same
# enum type.
#
# Not attempted, with the reason: the run/span enumeration (`:1331` onward) needs shaped content the provider would
# have to synthesise; the three `GDExtensionPtr<const Glyph>` returns (`:1474`, `:1480`, `:1534`) and the `&CaretInfo`
# out-argument (`:1619`) need the pointer decision; `shaped_text_fit_to_width` `:1439`, `_tab_align` `:1445`,
# `_shape` `:1451`, `_update_breaks` `:1457` and `_update_justification_ops` `:1463` need a laid-out buffer and
# justification flags; `shaped_text_draw` `:1650` and `_draw_outline` `:1662` need an `RD` texture and a canvas item;
# `_shaped_text_has_object` (`:1327`) is already answered by `kotlin_locale_text_server.kt:40`.

const PROVIDER := "Kotlin shaped text buffer provider probe"

var failures := 0
var ledger: Array[String] = []
var creates_exp := 0
var dupes_exp := 0
var subs_exp := 0
var clears_exp := 0
var strings_exp := 0
var objects_exp := 0
var falses_exp := 0
var sets_exp := 0
var gets_exp := 0


func _initialize() -> void:
	_run.call_deferred()


# The three ledger shapes, each appending what it expects the fixture to record.
func _ask(server: TextServer, rid: RID, method: String, args: Array, token: String) -> Variant:
	ledger.append(token)
	gets_exp += 1
	return server.callv(method, [rid] + args)


func _tell(server: TextServer, rid: RID, method: String, args: Array, token: String) -> void:
	ledger.append(token + "=")
	sets_exp += 1
	server.callv(method, [rid] + args)


# Reads of virtuals this provider does not declare: the engine's seed comes back, and the fixture records nothing.
func _seed(server: TextServer, rid: RID, method: String, args: Array) -> Variant:
	return server.callv(method, [rid] + args)


func _ledger_of(server: TextServerExtension) -> String:
	return str(server.call("kotlin_ledger")).substr("asked=".length()).replace("'", "")


func _state_of(server: TextServerExtension) -> String:
	return str(server.call("kotlin_state"))


func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("SHAPED_TEXT_BUFFER_FAIL ", detail)


func _run() -> void:
	var primary := TextServerManager.get_primary_interface()
	var server := load("res://scripts/kotlin_shaped_text_buffer_text_server.kt").new() as TextServerExtension
	if primary == null or server == null:
		print("SHAPED_TEXT_BUFFER_RESULT failures=1")
		quit(1)
		return
	var mounted := str(_state_of(server)).begins_with("script=KotlinShapedTextBufferTextServer")
	var before := TextServerManager.get_interface_count()
	TextServerManager.add_interface(server)
	var registered := TextServerManager.get_interface_count() == before + 1 \
		and TextServerManager.find_interface(PROVIDER) == server \
		and server.get_name() == PROVIDER and server.get_short_name() == "kotlin-shaped-buffer-probe" \
		and TextServerManager.get_primary_interface() == primary

	# Six handles from the native interface: five are offered to the script (three creations, one duplicate, one
	# substring) and the sixth is never given to it, which is the unowned column.
	var handles: Array[RID] = []
	for i in 5:
		handles.append(primary.create_shaped_text())
	var unowned := primary.create_shaped_text()
	var fa := primary.create_font()
	var fb := primary.create_font()
	for h in handles.slice(0, 3):
		server.call("kotlin_offer_shaped", h)

	# ---- creation arguments, and the fourth request -------------------------------------------------------------------------
	ledger.append("create")
	creates_exp += 1
	var a := server.create_shaped_text(TextServer.DIRECTION_RTL, TextServer.ORIENTATION_VERTICAL)
	ledger.append("create")
	creates_exp += 1
	var b := server.create_shaped_text(TextServer.DIRECTION_INHERITED)
	ledger.append("create")
	creates_exp += 1
	var c := server.create_shaped_text(TextServer.DIRECTION_RTL)
	var made: bool = a == handles[0] and b == handles[1] and c == handles[2] \
		and str(server.call("kotlin_created", a)) == "dir=2 ori=1" \
		and str(server.call("kotlin_created", b)) == "dir=3 ori=0" \
		and str(server.call("kotlin_created", c)) == "dir=2 ori=0" \
		and str(server.call("kotlin_state")).contains("pending=0")
	ledger.append("create")
	var refused: bool = not server.create_shaped_text().is_valid() \
		and str(server.call("kotlin_state")).contains("refused=1") and str(server.call("kotlin_state")).contains("pending=0")
	for h in handles.slice(3):
		server.call("kotlin_offer_shaped", h)
	# The two non-zero seeds of the block, read on the same buffer for the same enum type: `:1232` leaves AUTO and
	# `:1238` leaves LTR. That `b` was created INHERITED while these answer 0 and 1 is the point — the provider stores
	# the creation arguments but declares no getter, so what the caller sees is the engine's seed, twice over.
	# `shaped_text_substr` is deliberately *not* sampled here as a seed: this provider declares it (`:1427`), so calling
	# it would consume an offered handle and be counted as a slice.
	var seeds: bool = _seed(server, b, "shaped_text_get_direction", []) == TextServer.DIRECTION_AUTO \
		and _seed(server, b, "shaped_text_get_inferred_direction", []) == TextServer.DIRECTION_LTR \
		and _seed(server, b, "shaped_text_get_orientation", []) == TextServer.ORIENTATION_HORIZONTAL

	# ---- the argument truth table -------------------------------------------------------------------------------------------
	server.call("kotlin_expect", "Kotlin 形状", [fa.get_id(), fb.get_id()], 42, { "liga": 0, "dlig": 1 }, "zh_CN", 7,
		11, Vector2(16, 9), INLINE_ALIGNMENT_CENTER_TO, 2, -1.5)
	ledger.append("add_string")
	strings_exp += 1
	var accepted: bool = server.shaped_text_add_string(a, "Kotlin 形状", [fa, fb], 42,
		{ "liga": 0, "dlig": 1 }, "zh_CN", 7)
	var perturbed := true
	for row in [
		["Kotlin 形", [fa, fb], 42, { "liga": 0, "dlig": 1 }, "zh_CN", 7],
		["Kotlin 形状", [fa], 42, { "liga": 0, "dlig": 1 }, "zh_CN", 7],
		["Kotlin 形状", [fa, fb], 43, { "liga": 0, "dlig": 1 }, "zh_CN", 7],
		["Kotlin 形状", [fa, fb], 42, { "liga": 1, "dlig": 1 }, "zh_CN", 7],
		["Kotlin 形状", [fa, fb], 42, { "liga": 0, "dlig": 1 }, "en", 7],
		["Kotlin 形状", [fa, fb], 42, { "liga": 0, "dlig": 1 }, "zh_CN", 8],
	]:
		ledger.append("add_string")
		falses_exp += 1
		perturbed = perturbed and not bool(server.shaped_text_add_string(a, row[0], row[1], row[2], row[3],
			row[4], row[5]))
	# An unowned handle pushed with the *correct* tuple: the row is missing, so the answer must still be false. This is
	# the block's third column, and it is the only one, because the seeds above coincide with the empty answers.
	ledger.append("add_string")
	falses_exp += 1
	var foreign := not bool(server.shaped_text_add_string(unowned, "Kotlin 形状", [fa, fb], 42,
		{ "liga": 0, "dlig": 1 }, "zh_CN", 7))

	ledger.append("add_object")
	objects_exp += 1
	var obj_ok: bool = server.shaped_text_add_object(a, 11, Vector2(16, 9), INLINE_ALIGNMENT_CENTER_TO, 2, -1.5)
	var obj_perturbed := true
	for row in [
		[11, Vector2(16, 8), INLINE_ALIGNMENT_CENTER_TO, 2, -1.5],
		[11, Vector2(16, 9), INLINE_ALIGNMENT_TOP_TO, 2, -1.5],
		[11, Vector2(16, 9), INLINE_ALIGNMENT_CENTER_TO, 3, -1.5],
		[11, Vector2(16, 9), INLINE_ALIGNMENT_CENTER_TO, 2, 1.5],
		[12, Vector2(16, 9), INLINE_ALIGNMENT_CENTER_TO, 2, -1.5],
	]:
		ledger.append("add_object")
		falses_exp += 1
		obj_perturbed = obj_perturbed and not bool(server.shaped_text_add_object(a, row[0], row[1], row[2], row[3],
			row[4]))
	# The ClassDB defaults from `text_server.cpp:450-452` must arrive as *those* values, not as zeroes: the object
	# defaults are `INLINE_ALIGNMENT_CENTER` (5), length 1 and baseline 0.0, and the string defaults are an empty
	# feature Dictionary, an empty language and a nil meta. Expectations are re-armed to that spelling and both
	# short-form calls must then be accepted.
	server.call("kotlin_expect", "Kotlin 形状", [fa.get_id(), fb.get_id()], 42, {}, "", null,
		11, Vector2(16, 9), INLINE_ALIGNMENT_CENTER, 1, 0.0)
	ledger.append("add_object")
	objects_exp += 1
	var obj_defaults: bool = server.shaped_text_add_object(a, 11, Vector2(16, 9))
	ledger.append("add_string")
	strings_exp += 1
	var str_defaults: bool = server.shaped_text_add_string(a, "Kotlin 形状", [fa, fb], 42)
	ledger.append("resize_object")
	objects_exp += 1
	var resize_ok: bool = server.shaped_text_resize_object(a, 11, Vector2(24, 12), INLINE_ALIGNMENT_BOTTOM_TO, 2.5)
	ledger.append("resize_object")
	falses_exp += 1
	var resize_missing := not bool(server.shaped_text_resize_object(a, 99, Vector2(24, 12),
		INLINE_ALIGNMENT_BOTTOM_TO, 2.5))
	var objects: bool = obj_ok and obj_perturbed and obj_defaults and str_defaults and accepted and perturbed \
		and foreign and resize_ok and resize_missing \
		and str(server.call("kotlin_object", a, 11)) == "24.0,12.0,2,1,2.5" \
		and str(server.call("kotlin_text", a)) == "Kotlin 形状" \
		and primary.shaped_get_text(a) == ""
	# `length` is the one field `shaped_text_resize_object` does not take (`:1321` has five parameters, `:1315` six), so
	# the `1` in that row is the length the *defaults* push wrote, surviving a resize that rewrote the other three. The
	# last clause is the borrowed-handle half of the claim: the native server still reads its empty buffer for the handle the script believes holds text.

	# ---- per-buffer attributes ----------------------------------------------------------------------------------------------
	var cells := [
		["punct", "shaped_text_set_custom_punctuation", "shaped_text_get_custom_punctuation", ".,;:", ""],
		["ellipsis", "shaped_text_set_custom_ellipsis", "shaped_text_get_custom_ellipsis", 8230, 0],
		["pinvalid", "shaped_text_set_preserve_invalid", "shaped_text_get_preserve_invalid", true, false],
		["pcontrol", "shaped_text_set_preserve_control", "shaped_text_get_preserve_control", true, false],
		["spacing0", "shaped_text_set_spacing", "shaped_text_get_spacing", [0, -3], 0],
		["spacing1", "shaped_text_set_spacing", "shaped_text_get_spacing", [1, 4], 0],
		["spacing2", "shaped_text_set_spacing", "shaped_text_get_spacing", [2, 7], 0],
		["spacing3", "shaped_text_set_spacing", "shaped_text_get_spacing", [3, -1], 0],
	]
	for cell in cells:
		var args: Array = cell[3] if cell[3] is Array else [cell[3]]
		_tell(server, a, cell[1], args, cell[0])
	_tell(server, a, "shaped_text_set_bidi_override", [[2, 2, 0, 3]], "bidi")
	var written := true
	var untouched := true
	var blanks := true
	for cell in cells:
		var gargs: Array = (cell[3] as Array).slice(0, 1) if cell[3] is Array else []
		var want: Variant = (cell[3] as Array)[1] if cell[3] is Array else cell[3]
		written = written and _ask(server, a, cell[2], gargs, cell[0]) == want
		# `b` and `c` never had a write: two tables, not one global.
		untouched = untouched and _ask(server, b, cell[2], gargs, cell[0]) == cell[4] \
			and _ask(server, c, cell[2], gargs, cell[0]) == cell[4]
		blanks = blanks and _ask(server, unowned, cell[2], gargs, cell[0]) == cell[4]
	var bidi: bool = str(server.call("kotlin_bidi", a)) == "2,2,0,3" and str(server.call("kotlin_bidi", b)) == ""

	# ---- duplicate, substring, clear ---------------------------------------------------------------------------------------
	ledger.append("duplicate")
	dupes_exp += 1
	var dup := server.shaped_text_duplicate(a)
	var copied: bool = dup == handles[3] and str(server.call("kotlin_created", dup)) == "dir=2 ori=1" \
		and _ask(server, dup, "shaped_text_get_spacing", [0], "spacing0") == -3 \
		and _ask(server, dup, "shaped_text_get_custom_punctuation", [], "punct") == ".,;:" \
		and server.has(dup) and not server.has(handles[4])
	ledger.append("substr")
	subs_exp += 1
	var sub := server.shaped_text_substr(a, 3, 5)
	var sliced: bool = sub == handles[4] and _ask(server, sub, "shaped_text_get_parent", [], "parent") == a \
		and _ask(server, a, "shaped_text_get_parent", [], "parent") == RID() \
		and str(server.call("kotlin_created", sub)) == "dir=2 ori=1"
	# `clear` empties the buffer it is given and nothing else, and the buffer stays known afterwards.
	ledger.append("clear=")
	clears_exp += 1
	sets_exp += 1
	server.shaped_text_clear(a)
	var cleared: bool = server.has(a) and _ask(server, a, "shaped_text_get_custom_punctuation", [], "punct") == "" \
		and _ask(server, a, "shaped_text_get_spacing", [0], "spacing0") == 0 \
		and _ask(server, a, "shaped_text_get_preserve_invalid", [], "pinvalid") == false \
		and _ask(server, a, "shaped_text_get_custom_ellipsis", [], "ellipsis") == 0 \
		and str(server.call("kotlin_created", a)) == "dir=2 ori=1" \
		and _ask(server, dup, "shaped_text_get_custom_punctuation", [], "punct") == ".,;:" \
		and _ask(server, dup, "shaped_text_get_spacing", [0], "spacing0") == -3

	# ---- the two checkpoints the fixture answers for itself ---------------------------------------------------------------
	var ledger_ok: bool = _ledger_of(server) == ";".join(ledger)
	var state_mid := _state_of(server)
	var tallies: bool = state_mid.contains("creates=%d" % creates_exp) \
		and state_mid.contains("dupes=%d" % dupes_exp) and state_mid.contains("subs=%d" % subs_exp) \
		and state_mid.contains("clears=%d" % clears_exp) \
		and state_mid.contains("strings=%d" % strings_exp) and state_mid.contains("objects=%d" % objects_exp) \
		and state_mid.contains("falses=%d" % falses_exp) and state_mid.contains("sets=%d" % sets_exp) \
		and state_mid.contains("gets=%d" % gets_exp) \
		and state_mid.contains("buffers=%d" % (creates_exp + dupes_exp + subs_exp))
	# Every row the script made is still tracked at this point: three creations (the fourth was refused and added
	# none), the duplicate and the slice, and nothing has been freed yet.

	# ---- release ----------------------------------------------------------------------------------------------------------
	server.free_rid(a)
	var parent_dropped: bool = _ask(server, sub, "shaped_text_get_parent", [], "parent") == RID() \
		and not server.has(a) and primary.has(a)
	server.call("kotlin_reset_counters")
	for h in handles:
		server.free_rid(h)
		primary.free_rid(h)
	primary.free_rid(unowned)
	primary.free_rid(fa)
	primary.free_rid(fb)
	TextServerManager.remove_interface(server)
	var unregistered := TextServerManager.get_interface_count() == before
	var state_after := _state_of(server)
	var restored := state_after.contains("buffers=0") and state_after.contains("order=0") \
		and state_after.contains("pending=0") and state_after.contains("creates=0") \
		and state_after.contains("dupes=0") and state_after.contains("subs=0") \
		and state_after.contains("clears=0") and state_after.contains("strings=0") \
		and state_after.contains("objects=0") and state_after.contains("sets=0") \
		and state_after.contains("gets=0") and state_after.contains("refused=0") \
		and state_after.contains("falses=0") and str(server.call("kotlin_ledger")) == "asked="

	var reference: WeakRef = weakref(server)
	server = null
	await process_frame
	var released := reference.get_ref() == null

	_check(mounted, "the fixture instantiated and identified itself")
	_check(registered, "provider registered as an interface")
	_check(made, "creation arguments arrived: a=%s b=%s c=%s" % [a, b, c])
	_check(refused, "the fourth creation was refused because no handle was offered")
	_check(seeds, "undeclared getters answer :1232 AUTO and :1238 LTR on the same buffer")
	_check(objects, "the add/resize truth table and the stored object row")
	_check(written, "every written attribute reads back on its own buffer")
	_check(untouched, "the two buffers that were never written kept their answers")
	_check(blanks, "an unowned handle answers the same blanks")
	_check(bidi, "the override list arrived for `a` only")
	_check(copied, "duplicate carried the source row into a new buffer")
	_check(sliced, "substr linked to its parent and the root has none")
	_check(cleared, "clear emptied one buffer and left the copy intact")
	_check(ledger_ok, "the fixture ledger is the driver's call order")
	_check(tallies, "the fixture counters are the driver's own tally")
	_check(parent_dropped, "freeing a parent unlinks its slice and leaves the native handle alone")
	_check(unregistered, "interface count restored after the provider detaches")
	_check(restored, "cleanup emptied every row and counter")
	_check(released, "the scripted provider was released")
	print("SHAPED_TEXT_BUFFER creates=%d dupes=%d subs=%d clears=%d strings=%d objects=%d falses=%d ledger=%s tallies=%s" % [
		creates_exp, dupes_exp, subs_exp, clears_exp, strings_exp, objects_exp, falses_exp, ledger_ok, tallies])
	print("SHAPED_TEXT_BUFFER state=", state_after)
	print("SHAPED_TEXT_BUFFER_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

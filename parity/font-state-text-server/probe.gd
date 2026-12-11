extends SceneTree

# P5-350 (matrix 1.15) — the font-state accessors of `TextServerExtension`, driven through the same
# mount-an-interface route the locale and font-metrics providers use (`TextServerManager.add_interface`). What this
# probe separates is the three answers one call can have:
#  * the script's own value, after `font_set_*` went through the same table;
#  * the script's *answered-empty* value for a font it owns but was never given (`weight` 0, `stretch` 0,
#    `face_count` 3, `palette_count` 2, `keep_rounding_remainders` false, `oversampling` 0.0, the zero transform) —
#    meaningful only because the engine's seed for those same names differs: 400 at
#    servers/text/text_server_extension.cpp:567, 100 at :577, 1 at :537, 0 at :713, true at :774, -1.0 at :834,
#    identity at :814;
#  * the engine's seed itself, which is what a provider that never declares the name yields.
#    `KotlinFontStateQuietTextServer` is mounted for that third case: identical lifecycle, none of the 47 names, so
#    every `seed` in `_cells()` becomes an observed value instead of a reading of the source — 27 of the 29 rows. The
#    two `fixed_size` rows are left out of the quiet pass because their virtuals are `_REQUIRED` and asking for a
#    missing required virtual prints an engine error (`core/object/make_virtuals.py:101-104`, `:214-220`); see the
#    quiet-twin block below, and note that neither row was a seed-vs-answer contrast anyway (`seed` 0, `empty` 0).
#
# Every expected number is derived from `text_server_extension.cpp`, whose shims all take the form
# `T ret = <seed>; GDVIRTUAL_CALL(_name, p_font_rid, ret); return ret;`, together with this driver's own call order,
# which is what the fixture's ledger string is compared against.
#
# `primary` owns the font handles: they come from `primary.create_font()` and are only *offered* to the scripted
# provider, which is why the same RID read through `primary` is the control that shows a scripted write stayed in the
# script. The native answers are citable too: `TextServerAdvanced::_font_get_weight` returns `fd->weight`
# (modules/text_server_adv/text_server_adv.cpp:2454-2462, seeded 400 on both early-return paths) and
# `FontAdvanced::weight`/`stretch` default to 400/100 (text_server_adv.h:314-315), so a scripted 700/125 can only have
# come from the provider.
#
# Not attempted here, with the reason: `_font_set_data_ptr` (a raw address in an `INT` Variant,
# core/variant/native_ptr.h:68-74 carries it as `operator Variant() { return uint64_t(data); }` with
# `GetTypeInfo<GDExtensionPtr<T>>::VARIANT_TYPE = Variant::INT` at :78-82), at text_server_extension.cpp:522) nor the
# global-oversampling pair (its shims never
# call a virtual at all — `return 1.0;` at :1176-1178 and `// NOP` at :1180-1182, inside `#ifndef
# DISABLE_DEPRECATED` at :1175, with the virtuals bound only at :253-254),
# `_font_set_data` (a write with no getter to read it back), and the glyph/texture halves of the family, which key on
# `Vector2i` sizes and return `Image`s.

const PROVIDER := "Kotlin font state provider probe"
const QUIET_PROVIDER := "Kotlin font state quiet provider probe"

var failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var primary := TextServerManager.get_primary_interface()
	var server := load("res://scripts/kotlin_font_state_text_server.kt").new() as TextServerExtension
	var quiet := load("res://scripts/kotlin_font_state_quiet_text_server.kt").new() as TextServerExtension
	if primary == null or server == null or quiet == null:
		print("FONT_STATE_TEXT_SERVER_RESULT failures=1")
		quit(1)
		return
	var cells := _cells()
	var mounted: bool = str(server.call("kotlin_state")).begins_with("script=KotlinFontStateTextServer") \
		and str(quiet.call("kotlin_state")).begins_with("script=KotlinFontStateQuietTextServer")

	var before := TextServerManager.get_interface_count()
	var events: Array[String] = []
	var added := func(name: StringName): events.append("add:" + str(name))
	var removed := func(name: StringName): events.append("remove:" + str(name))
	TextServerManager.interface_added.connect(added)
	TextServerManager.interface_removed.connect(removed)
	TextServerManager.add_interface(server)
	var registered := TextServerManager.get_interface_count() == before + 1 \
		and TextServerManager.find_interface(PROVIDER) == server \
		and server.get_name() == PROVIDER and server.get_short_name() == "kotlin-font-state-probe" \
		and TextServerManager.get_primary_interface() == primary

	# Three native handles for two scripted slots: the third request must be refused, and `spare` must stay a handle
	# the provider has never seen.
	var issued := primary.create_font()
	var other := primary.create_font()
	var spare := primary.create_font()
	for handle in [issued, other, spare]:
		server.call("kotlin_offer_font", handle)
	var a := server.create_font()
	var b := server.create_font()
	var c := server.create_font()
	var state := str(server.call("kotlin_state"))
	var handles := issued.is_valid() and other.is_valid() and spare.is_valid() and issued != other \
		and a == issued and b == other and not c.is_valid() and server.has(issued) and server.has(other) \
		and not server.has(spare) and state.contains("refused=1") and state.contains("pending=0")

	var native_weight := primary.font_get_weight(issued)
	var native_stretch := primary.font_get_stretch(issued)
	var native_keep_rounding := primary.font_get_keep_rounding_remainders(issued)
	for cell in cells:
		if cell["key"] == "keep_rounding":
			cell["value"] = not native_keep_rounding

	# ---- phase 1: the answered-empty state, in table order ------------------------------------------------------
	# Each answer is kept rather than discarded: the seven discriminating rows are read out of this same pass, because a
	# second call would add to the fixture's ledger and break the sequence this driver promises to match at :124.
	server.call("kotlin_clear_ledger")
	var answers := {}
	var empties := true
	for cell in cells:
		answers[cell["key"]] = _read(server, a, cell)
		empties = empties and answers[cell["key"]] == cell["empty"]
	var ledger_empty := _ledger(server) == _tokens(cells, "get")
	# The seven rows whose engine seed differs from the provider's answered-empty value carry the claim that an empty
	# answer is an answer; the rest are only separable after a write, where every value is non-trivial.
	var discriminating: bool = answers["weight"] == 0 and native_weight == 400 \
		and answers["stretch"] == 0 and native_stretch == 100 \
		and answers["face_count"] == 3 and answers["keep_rounding"] == false \
		and answers["oversampling"] == 0.0 and answers["palette_count"] == 2 \
		and answers["transform"] == Transform2D(Vector2.ZERO, Vector2.ZERO, Vector2.ZERO)

	# ---- phase 2: write `a`, read `a`, `b` and the unowned `spare` ---------------------------------------------
	for cell in cells:
		if cell.get("host_set", false):
			server.call("kotlin_name_palette", a, cell["gpre"][0], cell["value"])
		elif cell.get("set", "") != "":
			_write(server, a, cell)
	var values := true
	for cell in cells:
		values = values and _read(server, a, cell) == cell["value"]
	# The second font was never written: isolation is what separates two per-font tables from one global variable.
	var isolation := true
	for cell in cells:
		isolation = isolation and _read(server, b, cell) == cell["empty"]
	var foreign := true
	for cell in cells:
		foreign = foreign and _read(server, spare, cell) == cell["unowned"]
	# The fixture's own tally is compared against this driver's call order, which is the point of the two counters: a
	# setter returns nothing, so nothing but the script can prove a write landed at all. `_writable` is 25 of the 29
	# rows and `cells.size() * 4` is the four full read passes (phase 1, then `a`, `b` and the unowned handle).
	var ledger_set := _ledger(server) == _tokens(cells, "get") + ";" + _tokens(cells, "set") \
		+ ";" + _tokens(cells, "get") + ";" + _tokens(cells, "get") + ";" + _tokens(cells, "get")
	var counts := _state(server).contains("sets=%d" % _writable(cells)) \
		and _state(server).contains("gets=%d" % (cells.size() * 4))
	# Deliberately after both tally assertions: these three provider reads would otherwise enter the ledger being
	# compared above. The native side of the same RID is what makes the row pair a control, not a duplicate.
	var native_untouched := primary.font_get_weight(issued) == native_weight \
		and primary.font_get_stretch(issued) == native_stretch \
		and native_weight == 400 and native_stretch == 100 \
		and primary.font_get_keep_rounding_remainders(issued) == native_keep_rounding \
		and server.font_get_weight(issued) == 700 and server.font_get_stretch(issued) == 125 \
		and server.font_get_keep_rounding_remainders(issued) != native_keep_rounding

	# ---- a freed row, and a handle that takes its slot ---------------------------------------------------------
	server.font_set_weight(b, 333)
	var moved := server.font_get_weight(b) == 333
	server.free_rid(b)
	var dropped: bool = not server.has(other) and primary.has(other) \
		and server.font_get_weight(other) == 0 and server.font_get_face_count(other) == 0 \
		and server.font_get_weight(a) == cells[0]["value"]
	server.call("kotlin_offer_font", spare)
	var refilled := server.create_font() == spare and server.font_get_weight(spare) == 0
	server.call("kotlin_clear_ledger")

	for handle in [issued, other, spare]:
		server.free_rid(handle)
		primary.free_rid(handle)
	TextServerManager.remove_interface(server)
	var unregistered := TextServerManager.get_interface_count() == before
	var state_after := _state(server)
	var restored := state_after.contains("first=false") and state_after.contains("second=false") \
		and state_after.contains("pending=0") and state_after.contains("sets=0") \
		and state_after.contains("gets=0") and state_after.contains("refused=0") \
		and str(server.call("kotlin_ledger")) == "asked="

	# ---- the quiet twin: the same calls, no virtuals, so every answer is the engine's seed ----------------------
	# Two rows are held back. `font_set_fixed_size`/`font_get_fixed_size` and the `fixed_size_scale_mode` pair are
	# declared with the `_REQUIRED` suffix (`servers/text/text_server_extension.h:163-164` and `:168-169`), and the
	# generated call prints once through `_gdvirtual_print_required_error` whenever neither a script method nor an
	# extension supplies a required virtual (`core/object/make_virtuals.py:101-104`, `:214-220`) — the seed still comes
	# back, but the line is an engine error and this gate takes any unexpected one as a failure. Neither row loses
	# evidence by being skipped: their `seed` is 0 and the answering fixture's own blank is 0 too, so the row was never
	# a seed-vs-answer contrast to begin with.
	TextServerManager.add_interface(quiet)
	var quiet_mounted := TextServerManager.find_interface(QUIET_PROVIDER) == quiet \
		and quiet.get_short_name() == "kotlin-font-state-quiet-probe"
	var qissued := primary.create_font()
	quiet.call("kotlin_offer_font", qissued)
	var qa := quiet.create_font()
	for cell in cells:
		if cell.get("set", "") != "" and not cell.get("required", false):
			_write(quiet, qa, cell)
	var seeds := qa == qissued and quiet.has(qissued)
	for cell in cells:
		if not cell.get("required", false):
			seeds = seeds and _read(quiet, qa, cell) == cell["seed"]
	TextServerManager.remove_interface(quiet)
	primary.free_rid(qissued)
	var quiet_clean := TextServerManager.get_interface_count() == before

	TextServerManager.interface_added.disconnect(added)
	TextServerManager.interface_removed.disconnect(removed)
	var signals := events == ["add:" + PROVIDER, "remove:" + PROVIDER, "add:" + QUIET_PROVIDER,
		"remove:" + QUIET_PROVIDER]
	var reference: WeakRef = weakref(server)
	server = null
	quiet = null
	await process_frame
	var released := reference.get_ref() == null

	_check(mounted, "both fixtures mounted")
	_check(registered, "provider registered as an interface")
	_check(handles, "handle dance: a=%s b=%s c=%s" % [a, b, c])
	_check(empties, "answered-empty reads")
	_check(ledger_empty, "phase-1 ledger is the read list")
	_check(discriminating, "seven seeds differ from the provider's empty answers")
	_check(values, "set-then-read round trip on every row")
	_check(isolation, "the second font kept its own answers")
	_check(foreign, "an unowned handle answers the unowned row")
	_check(native_untouched, "the native font behind the same RID is untouched")
	_check(ledger_set, "phase-2 ledger is read, write, read, read, read")
	_check(counts, "ledger counters match the driver's own call tally")
	_check(moved, "a second font's row is writable")
	_check(dropped, "freeing a handle drops its row and leaves the other")
	_check(refilled, "a freed slot takes the next offered handle")
	_check(unregistered, "interface count restored after the provider detaches")
	_check(restored, "cleanup emptied both rows")
	_check(quiet_mounted, "quiet provider registered")
	_check(seeds, "every seed appears where the name is not in the table")
	_check(quiet_clean, "quiet provider detached")
	_check(signals, "added and removed fired in order for both providers")
	_check(released, "the scripted provider was released")
	print("FONT_STATE_TEXT_SERVER cells=", cells.size(), " native_weight=", native_weight,
		" native_stretch=", native_stretch, " state=", state_after)
	print("FONT_STATE_TEXT_SERVER_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)


# One row per font-state name. `empty` is what the provider answers for a font it owns but was never given,
# `unowned` what it answers for a handle it has never seen, `seed` what `text_server_extension.cpp` leaves in place
# when the name is not in the table at all (line numbers in the fixture header). Every `value` differs from both its
# row's `empty` and its `unowned`, so a round trip cannot be satisfied by a stale answer.
func _cells() -> Array:
	return [
		{"key": "weight", "set": "font_set_weight", "get": "font_get_weight", "value": 700, "empty": 0,
			"unowned": 0, "seed": 400},
		{"key": "stretch", "set": "font_set_stretch", "get": "font_get_stretch", "value": 125, "empty": 0,
			"unowned": 0, "seed": 100},
		{"key": "style", "set": "font_set_style", "get": "font_get_style", "value": 5, "empty": 0,
			"unowned": 0, "seed": 0},
		{"key": "style_name", "set": "font_set_style_name", "get": "font_get_style_name", "value": "Kotlin Condensed",
			"empty": "", "unowned": "", "seed": ""},
		{"key": "antialiasing", "set": "font_set_antialiasing", "get": "font_get_antialiasing", "value": 1,
			"empty": 0, "unowned": 0, "seed": 0},
		{"key": "hinting", "set": "font_set_hinting", "get": "font_get_hinting", "value": 2, "empty": 0,
			"unowned": 0, "seed": 0},
		{"key": "subpixel", "set": "font_set_subpixel_positioning", "get": "font_get_subpixel_positioning",
			"value": 3, "empty": 0, "unowned": 0, "seed": 0},
		{"key": "fss_mode", "set": "font_set_fixed_size_scale_mode", "get": "font_get_fixed_size_scale_mode",
			"value": 1, "empty": 0, "unowned": 0, "seed": 0, "required": true},
		{"key": "keep_rounding", "set": "font_set_keep_rounding_remainders", "get": "font_get_keep_rounding_remainders",
			"value": true, "empty": false, "unowned": false, "seed": true},
		{"key": "mipmaps", "set": "font_set_generate_mipmaps", "get": "font_get_generate_mipmaps", "value": true,
			"empty": false, "unowned": false, "seed": false},
		{"key": "msdf", "set": "font_set_multichannel_signed_distance_field",
			"get": "font_is_multichannel_signed_distance_field", "value": true, "empty": false, "unowned": false,
			"seed": false},
		{"key": "msdf_range", "set": "font_set_msdf_pixel_range", "get": "font_get_msdf_pixel_range", "value": 48,
			"empty": 0, "unowned": 0, "seed": 0},
		{"key": "msdf_size", "set": "font_set_msdf_size", "get": "font_get_msdf_size", "value": 96, "empty": 0,
			"unowned": 0, "seed": 0},
		{"key": "fixed_size", "set": "font_set_fixed_size", "get": "font_get_fixed_size", "value": 24, "empty": 0,
			"unowned": 0, "seed": 0, "required": true},
		{"key": "face_index", "set": "font_set_face_index", "get": "font_get_face_index", "value": 2, "empty": 0,
			"unowned": 0, "seed": 0},
		# No engine setter exists for these two, so the provider answers them from owning the handle at all.
		{"key": "face_count", "set": "", "get": "font_get_face_count", "value": 3, "empty": 3, "unowned": 0,
			"seed": 1},
		{"key": "palette_count", "set": "", "get": "font_get_palette_count", "value": 2, "empty": 2, "unowned": 0,
			"seed": 0},
		{"key": "used_palette", "set": "font_set_used_palette", "get": "font_get_used_palette", "value": 1,
			"empty": 0, "unowned": 0, "seed": 0},
		# `font_get_palette_name` takes an index its setter half does not, so the row is seeded through the fixture's
		# own host-side call: the only way a scripted provider can be asked a name it was never given through the API.
		{"key": "palette_name0", "set": "", "get": "font_get_palette_name", "gpre": [0], "host_set": true,
			"value": "base", "empty": "", "unowned": "", "seed": ""},
		{"key": "palette_name1", "set": "", "get": "font_get_palette_name", "gpre": [1], "host_set": true,
			"value": "accent", "empty": "", "unowned": "", "seed": ""},
		# The four spacing rows share a setter and a getter and differ only in the enum argument, which is what makes
		# the keyed table observable: an answer that ignored the argument would fail on three of the four.
		{"key": "spacing0", "set": "font_set_spacing", "get": "font_get_spacing", "gpre": [0], "spre": [0],
			"value": -3, "empty": 0, "unowned": 0, "seed": 0},
		{"key": "spacing1", "set": "font_set_spacing", "get": "font_get_spacing", "gpre": [1], "spre": [1],
			"value": 1, "empty": 0, "unowned": 0, "seed": 0},
		{"key": "spacing2", "set": "font_set_spacing", "get": "font_get_spacing", "gpre": [2], "spre": [2],
			"value": 6, "empty": 0, "unowned": 0, "seed": 0},
		{"key": "spacing3", "set": "font_set_spacing", "get": "font_get_spacing", "gpre": [3], "spre": [3],
			"value": -1, "empty": 0, "unowned": 0, "seed": 0},
		{"key": "embolden", "set": "font_set_embolden", "get": "font_get_embolden", "value": 0.25, "empty": 0.0,
			"unowned": 0.0, "seed": 0.0},
		{"key": "baseline", "set": "font_set_baseline_offset", "get": "font_get_baseline_offset", "value": -1.5,
			"empty": 0.0, "unowned": 0.0, "seed": 0.0},
		{"key": "oversampling", "set": "font_set_oversampling", "get": "font_get_oversampling", "value": 2.0,
			"empty": 0.0, "unowned": 0.0, "seed": -1.0},
		# Two shapes no covered virtual carries: a `Transform2D` return, and a `PackedColorArray`.
		{"key": "transform", "set": "font_set_transform", "get": "font_get_transform",
			"value": Transform2D(Vector2(1.5, -0.25), Vector2(0.75, 2.0), Vector2(-3.5, 4.25)),
			"empty": Transform2D(Vector2.ZERO, Vector2.ZERO, Vector2.ZERO),
			"unowned": Transform2D(Vector2.ZERO, Vector2.ZERO, Vector2.ZERO),
			"seed": Transform2D(Vector2(1, 0), Vector2(0, 1), Vector2.ZERO)},
		{"key": "palette_colors", "set": "font_set_palette_custom_colors", "get": "font_get_palette_custom_colors",
			"value": PackedColorArray([Color(0.25, 0.5, 0.75, 1.0), Color(1.0, 0.0, 0.5, 0.25)]),
			"empty": PackedColorArray(), "unowned": PackedColorArray(), "seed": PackedColorArray()},
	]


func _read(server: TextServer, font: RID, cell: Dictionary) -> Variant:
	return server.callv(cell["get"], [font] + cell.get("gpre", []))


# The provider's own tally: the only evidence that an argument-taking setter landed at all.
func _state(server: TextServerExtension) -> String:
	return str(server.call("kotlin_state"))


# Rows the driver can push a value through: the four without a `set` name (two read-only counts, two palette rows
# seeded host-side) are excluded, which is also why `sets` is not simply `cells.size()`.
func _writable(cells: Array) -> int:
	var total := 0
	for cell in cells:
		if cell.get("set", "") != "":
			total += 1
	return total


func _write(server: TextServer, font: RID, cell: Dictionary) -> void:
	server.callv(cell["set"], [font] + cell.get("spre", []) + [cell["value"]])


# The provider's ledger, unquoted the way the fixture prints it: one token per touched name, `=` suffix for a setter.
func _ledger(server: TextServerExtension) -> String:
	return str(server.call("kotlin_ledger")).substr("asked=".length()).replace("'", "")


func _tokens(cells: Array, kind: String) -> String:
	var parts: Array[String] = []
	for cell in cells:
		if kind == "set" and (cell.get("set", "") == "" or cell.get("host_set", false)):
			continue
		parts.append(cell["key"] + ("=" if kind == "set" else ""))
	return ";".join(parts)


func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("FONT_STATE_TEXT_SERVER_FAIL ", detail)

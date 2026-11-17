extends Node

# P5-345 (matrix 1.15) — the nine GUI callback virtuals the pinned dump lists on TextEdit and SyntaxHighlighter that
# no earlier probe answered. Both classes put every virtual behind a virtual-first public entry
# (scene/gui/text_edit.cpp:5194-5234, scene/resources/syntax_highlighter.cpp:37-87), so each cell is driven the way a
# game drives it and read on two channels: GDScript calling the public wrapper, and the Kotlin store calling the
# generated wrapper for the same class on an identically seeded twin.
#  * TextEdit: `backspace`/`cut`/`copy`/`paste`/`paste_primary_clipboard` (:5201-5234, bound at :7948-7953 with
#    `caret_index` defaulting to -1) each run `GDVIRTUAL_CALL(_x, caret)` and only fall through to `_x_internal`
#    (:8538-8741) when nothing answers. `handle_unicode_input` (:5194) binds no script spelling at all — the bind
#    block above covers the other five — so `_handle_unicode_input` is reachable through two key routes, and both of
#    them pass the C++ default caret -1 (scene/gui/text_edit.h:971):
#      - route A: `TextEdit::gui_input` (:2471) at :3322-3327, taken when no ctrl/alt/meta is down —
#        `allow_unicode_handling` is the local of :3063, not a property. The viewport only hands a key to
#        `_call_gui_input` while the control holds focus (scene/main/viewport.cpp:2338-2345), so focus is a
#        precondition and is asserted, not assumed.
#      - route B: `TextEdit::unhandled_key_input` (:2277) at :2286-2288, which needs `has_focus()` and is reached
#        only after the GUI stage left the event unhandled — Viewport::_push_unhandled_input_internal (:3651, the key
#        branch at :3655-3659, whose own comment says it exists "to handle Unicode input with Alt / Ctrl modifiers
#        after handling shortcuts") calls CALL_INPUT_TYPE_UNHANDLED_KEY_INPUT for an unhandled key only, and
#        Node::_call_unhandled_key_input (scene/main/node.cpp:3636-3644) then runs the C++ virtual at :3643. The
#        TextEdit constructor turns that processing on itself (:10115) and NOTIFICATION_ENTER_TREE joins
#        `_vp_unhandled_key_input<viewport id>` (scene/main/node.cpp:180-182); a second
#        `set_process_unhandled_key_input(true)` returns early (:1321), so the group membership is asserted instead.
#    With ctrl held, route A's modifier guard (:3063) skips the event and no action can match it either: every stored
#    action event is compared by `InputEventKey::action_match` (core/input/input_event.cpp:569-588), whose branches all
#    need a keycode, a physical keycode or a key label, and the driven event has none of the three, so it falls to
#    `match = false` at :587. That holds whatever the project's input map contains, so the same key reaches route B. Both routes start from focus, which TextEdit can take
#    because its constructor asks for `FOCUS_ALL` (:10113, one line before :10115); `Control::grab_focus` refuses
#    `FOCUS_NONE` with a warning (scene/gui/control.cpp:3110-3111), so the focus cell asserts rather than assumes it.
#  * SyntaxHighlighter: `_get_line_syntax_highlighting` is asked by `get_line_syntax_highlighting` (:37-53) only after
#    two C++ guards — a hit in `highlighting_cache` (:38) and `text_edit == nullptr` (:43-45, an empty Dictionary that
#    is not even cached) — and `_clear_highlighting_cache`/`_update_cache` by `clear_highlighting_cache` (:68-75),
#    which clears the engine cache *before* asking, and `update_cache` (:77-87), which clears first and returns before
#    the update virtual while detached. Attaching through the bound `TextEdit.set_syntax_highlighter` (:7716-7731)
#    runs the unbound `set_text_edit` (:89-101), which connects `lines_edited_from` and ends with `update_cache()`;
#    the `_syntax_highlighter_changed()` (:9874-9877) that follows only clears TextEdit's own per-line render cache
#    and queues a redraw, so one attach is exactly one script clear plus one script update. `_lines_edited_from`
#    (:55-66) erases every cached row from the edited line minus one up to the highest cached key, and `set_line`
#    (:4678) reaches it twice over — `_remove_text` emits `lines_edited_from` at :10085 and `_insert_text` →
#    `_base_insert_text` at :10044. `set_syntax_highlighter(null)` is not used as a negative because that entry leaves the previous highlighter's `text_edit` pointer alone (:7722-7727), so the
#    detached negative comes from a never-attached highlighter instead.
# No frame is awaited between attaching a highlighter and reading its counters: a draw would run TextEdit's own
# `_update_line_syntax_highlighting` (:9843, called from the line-rendering path at :1431) and re-ask lines the driver
# did not ask for.
# The renamed twins answer none of it — TextEdit then edits the text through its own internals and SyntaxHighlighter
# falls back to `_get_line_syntax_highlighting_impl` (scene/resources/syntax_highlighter.h:57, an empty Dictionary),
# which is the other half of every cell. What the headless display server does to the clipboard fallbacks, and why
# three of them are refused rather than driven, is in _clipboard_refusals(). Nothing here prints an engine ERROR line.

var failures := 0
var store = null

const SEED := "ab#cd\nefg\n1234"
const UNI := 97

func _ready() -> void:
	var store_script := load("res://scripts/gui_callback_store.kt")
	_check(store_script != null, "setup", "gui_callback_store.kt did not load")
	if store_script == null:
		print("GUI_CALLBACK_VIRTUALS_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "gui_callback_virtuals_probe", failures)
		return
	store = Node2D.new()
	store.set_script(store_script)
	add_child(store)
	await _text_edit_family()
	await _highlighter_family()
	_clipboard_refusals()
	_named_refusals()
	print("GUI_CALLBACK_VIRTUALS_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "gui_callback_virtuals_probe", failures)

func _check(condition: bool, cell: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("GUI_CALLBACK_VIRTUALS_FAIL ", cell, " ", detail)

func _value(text: String, key: String) -> int:
	# Whole-token match, key including the '=': "paste_carets=" must not answer a query for "paste=".
	for token in text.split(" "):
		if token.begins_with(key):
			return int(token.substr(key.length()))
	return -999

func _token(text: String, key: String) -> String:
	for token in text.split(" "):
		if token.begins_with(key):
			return token.substr(key.length())
	return ""

func _flat(text: String) -> String:
	return text.replace("\n", "/")

func _make_text_edit(script_path: String):
	var te = TextEdit.new() if script_path == "" else load(script_path).new()
	te.set_text(SEED)
	te.set_editable(true)
	te.size = Vector2(220, 90)
	add_child(te)
	return te

func _push_key(with_ctrl: bool) -> void:
	var key := InputEventKey.new()
	key.unicode = UNI
	key.keycode = KEY_NONE
	key.pressed = true
	key.ctrl_pressed = with_ctrl
	get_viewport().push_input(key, true)

func _text_edit_family() -> void:
	var te = _make_text_edit("res://scripts/kotlin_custom_text_edit.kt")
	await get_tree().process_frame
	await get_tree().process_frame
	te.grab_focus()
	var focusable: bool = te.has_focus() and te.is_visible_in_tree() and te.is_editable()
	_check(focusable, "focus",
		"the Kotlin TextEdit is not focusable and editable, so neither key route can reach it: %s" % str(focusable))
	# The constructor's own `FOCUS_ALL` (scene/gui/text_edit.cpp:10113) is what lets `grab_focus` land at all.
	var focus_mode: bool = te.focus_mode == Control.FOCUS_ALL
	_check(focus_mode, "focus",
		"TextEdit no longer ships as FOCUS_ALL (scene/gui/text_edit.cpp:10113), so focus is not grabbable: %s"
			% str(te.focus_mode))
	var processing: bool = te.is_processing_unhandled_key_input()
	_check(processing, "group",
		"TextEdit no longer enables unhandled key processing in its own constructor (scene/gui/text_edit.cpp:10115): %s"
			% str(processing))
	var vp = te.get_viewport()
	var group = "" if vp == null else "_vp_unhandled_key_input%d" % vp.get_instance_id()
	var grouped: bool = vp != null and te.is_inside_group(group)
	_check(grouped, "group",
		"the node is not in the viewport's key group %s, so route B has no listener: %s" % [group, str(grouped)])

	# set_text ends by parking caret 0 at (0,0) (scene/gui/text_edit.cpp:4634-4635) after _clear(), and
	# empty_selection_clipboard_enabled is true as shipped (scene/gui/text_edit.h:365).
	var seeded := _render_text_edit(te)
	var seed_want := "text=%s lines=%d sel=none caret=0_0 editable=1 empty_clip=1" % [
		_flat(SEED), SEED.count("\n") + 1]
	_check(seeded == seed_want, "seed",
		"the widget did not start from the seeded text and caret: got=%s want=%s" % [seeded, seed_want])

	# The two routes, both of which the engine calls with its own default caret.
	_push_key(false)
	_push_key(true)
	var state := str(te.call("kotlin_text_edit_state"))
	print("GUI_CALLBACK_VIRTUALS answered_unicode=", state)
	var unicode_count := _value(state, "unicode=")
	_check(unicode_count == 2, "unicode_count",
		"_handle_unicode_input answered %s times for the two routes: %s" % [unicode_count, state])
	var unicode_char := _token(state, "uni_chars=")
	_check(unicode_char == "%d;%d" % [UNI, UNI], "unicode_char",
		"the marshalled unicode_char is %s, not the one driven: %s" % [unicode_char, state])
	var unicode_carets := _token(state, "uni_carets=")
	_check(unicode_carets == "-1;-1", "unicode_caret",
		"both engine call sites pass the C++ default caret -1 (scene/gui/text_edit.h:971), got %s: %s"
			% [unicode_carets, state])
	var after_unicode := _render_text_edit(te)
	_check(after_unicode == seeded, "unicode_refusal",
		"answering _handle_unicode_input still let the engine insert the character: was=%s now=%s"
			% [seeded, after_unicode])

	# The five actions, each at the default caret and at an explicit one, over a live multi-line selection.
	te.select(0, 1, 2, 2, 0)
	var armed := _render_text_edit(te)
	_check(_token(armed, "sel=") == "0_1_2_2" and _token(armed, "caret=") == "2_2", "arm",
		"TextEdit.select does not leave the origin and the caret where its own arguments say: %s" % armed)
	for caret in [-1, 0]:
		te.backspace(caret)
		te.cut(caret)
		te.copy(caret)
		te.paste(caret)
		te.paste_primary_clipboard(caret)
	state = str(te.call("kotlin_text_edit_state"))
	print("GUI_CALLBACK_VIRTUALS answered_actions=", state)
	for pair in [["backspace=", "bs_carets="], ["cut=", "cut_carets="], ["copy=", "copy_carets="],
			["paste=", "paste_carets="], ["primary=", "primary_carets="]]:
		var count := _value(state, pair[0])
		_check(count == 2, "action_count", "%s answered %s times for the two carets: %s" % [pair[0], count, state])
		var carets := _token(state, pair[1])
		_check(carets == "-1;0", "action_caret",
			"%s recorded %s, not the carets the driver passed: %s" % [pair[1], carets, state])
	var after_actions := _render_text_edit(te)
	_check(after_actions == armed, "action_refusal",
		"answering the five actions still let the engine edit: armed=%s now=%s" % [armed, after_actions])

	# Both channels drive the same fallback sequence over plain engine TextEdits, so the comparison is about the
	# binding rather than about the script virtuals.
	var plain_gd = _make_text_edit("")
	var plain_kt = _make_text_edit("")
	await get_tree().process_frame
	var gd := _text_sequence(plain_gd)
	var kt := str(store.call("text_edit_channel", plain_kt.get_instance_id()))
	var expected := _sequence_expected(SEED)
	print("GUI_CALLBACK_VIRTUALS channel_gd=", gd)
	print("GUI_CALLBACK_VIRTUALS channel_kotlin=", kt)
	print("GUI_CALLBACK_VIRTUALS channel_expected=", expected)
	_check(gd == kt, "channel", "the two channels disagreed: gd=%s kotlin=%s" % [gd, kt])
	_check(gd == expected, "sequence",
		"the engine's own backspace/cut/copy fallbacks did not match the derivation: got=%s expected=%s"
			% [gd, expected])
	var runs := str(store.call("kotlin_state"))
	_check(runs == "text_runs=1 highlight_runs=0", "store_runs",
		"the store ran the wrong number of sequences: %s" % runs)

	# The renamed twin: the same driving now edits the text through the engine internals while every counter stays 0.
	var un = _make_text_edit("res://scripts/kotlin_custom_text_edit_unbound.kt")
	await get_tree().process_frame
	un.grab_focus()
	var un_focused: bool = un.has_focus()
	_check(un_focused, "unbound_focus",
		"the renamed twin never took focus (%s), so the key routes drive nothing" % str(un_focused))
	var start_line: int = un.get_caret_line(0)
	var start_column: int = un.get_caret_column(0)
	var glyph := char(UNI)
	var line_before: String = un.get_line(start_line)
	_push_key(false)
	_push_key(true)
	# Each fallback inserts at the caret and leaves it one column further, so the two glyphs land side by side.
	var want_inserted: String = line_before.substr(0, start_column) + glyph + glyph + line_before.substr(start_column)
	var after_insert: String = un.get_line(start_line)
	_check(after_insert == want_inserted, "unicode_fallback",
		"_handle_unicode_input_internal (:8505-8536) did not insert the two route's characters at the caret: "
			+ "got=%s want=%s from=%s" % [after_insert, want_inserted, line_before])
	un.set_caret_line(start_line, false)
	un.set_caret_column(start_column + 2)
	var before_backspace: String = un.get_line(start_line)
	un.backspace(-1)
	var after_backspace: String = un.get_line(start_line)
	var want_backspace: String = before_backspace.substr(0, start_column + 1) + before_backspace.substr(start_column + 2)
	_check(after_backspace == want_backspace, "backspace_fallback",
		"the engine did not delete the character before the caret: got=%s want=%s" % [after_backspace, want_backspace])
	var cut_line := 1
	var cut_text: String = un.get_line(cut_line)
	un.select(cut_line, 0, cut_line, 3, 0)
	un.cut(-1)
	var after_cut: String = un.get_line(cut_line)
	_check(after_cut == cut_text.substr(3), "cut_fallback",
		"the engine did not delete the selection it was handed: got=%s want=%s" % [after_cut, cut_text.substr(3)])
	# The two headless-silent actions, driven so their counters are refusals rather than omissions. `paste` is not
	# driven here: with no clipboard to read, `_paste_internal` would reach `DisplayServer::clipboard_get` and print one
	# engine ERROR line for a fallback the answered `paste` counter already proves is not taken. See _clipboard_refusals().
	un.copy(-1)
	un.paste_primary_clipboard(-1)
	var un_state := str(un.call("kotlin_text_edit_state"))
	print("GUI_CALLBACK_VIRTUALS unbound_state=", un_state, " text=", _render_text_edit(un))
	for untouched in ["unicode=", "backspace=", "cut=", "copy=", "paste=", "primary="]:
		var moved := _value(un_state, untouched)
		_check(moved == 0, "unbound", "%s moved %s times on the renamed fixture: %s" % [untouched, moved, un_state])
	for list in ["uni_chars=", "uni_carets=", "bs_carets=", "cut_carets=", "copy_carets=", "paste_carets=",
			"primary_carets="]:
		var recorded := _token(un_state, list)
		_check(recorded == "", "unbound", "%s recorded %s on the renamed fixture: %s" % [list, recorded, un_state])

	te.free()
	un.free()
	plain_gd.free()
	plain_kt.free()

# The GDScript mirror of gui_callback_store.kt's textEditChannel: the same calls, in the same order, with the same
# arguments, rendered with the same tokens. `paste` is the one action left out of the sequence — see
# _clipboard_refusals() for what reading the clipboard does under the headless display server.
func _text_sequence(te) -> String:
	te.set_caret_line(0, false)
	te.set_caret_column(0)
	te.backspace(-1)
	te.set_caret_column(2)
	te.backspace(0)
	te.select(1, 0, 1, 3, 0)
	te.cut(-1)
	te.set_caret_line(0, false)
	te.set_caret_column(0)
	te.copy(0)
	te.paste_primary_clipboard(-1)
	return _render_text_edit(te)

func _render_text_edit(te) -> String:
	var selection = "none"
	if te.has_selection(0):
		selection = "%d_%d_%d_%d" % [te.get_selection_from_line(), te.get_selection_from_column(),
			te.get_selection_to_line(), te.get_selection_to_column()]
	return "text=%s lines=%d sel=%s caret=%d_%d editable=%s empty_clip=%s" % [
		_flat(te.get_text()), te.get_line_count(), selection, te.get_caret_line(0), te.get_caret_column(0),
		_on(te.is_editable()), _on(te.is_empty_selection_clipboard_enabled())]

func _on(value: bool) -> String:
	return "1" if value else "0"

# Every step of _text_sequence derived from the seed with plain string surgery rather than restated: the caret starts
# at (0,0), so backspace(-1) hits the `to_column == 0 && to_line == 0` guard (scene/gui/text_edit.cpp:8562-8564) and
# deletes nothing; the second backspace drops the character before column 2, and the seed line is plain ASCII so both
# of `_backspace_internal`'s column branches agree; cut(-1) drops the [0,3) selection of line 1; copy(0) only writes
# the clipboard (:8630-8668, whose clipboard_set at :8661 is an empty override in headless) and paste_primary_clipboard(-1)
# returns at its feature gate (:8721-8723), so neither moves the text.
func _sequence_expected(seed: String) -> String:
	var lines = seed.split("\n")
	lines[0] = lines[0].substr(0, 1) + lines[0].substr(2)
	lines[1] = lines[1].substr(3)
	return "text=%s lines=%d sel=none caret=0_0 editable=1 empty_clip=1" % [_flat("\n".join(lines)), lines.size()]

func _highlighter_family() -> void:
	var te = _make_text_edit("")
	var sh = load("res://scripts/kotlin_custom_highlighter.kt").new()
	var sh_unbound = load("res://scripts/kotlin_custom_highlighter_unbound.kt").new()

	# Never attached: both guards in get_line_syntax_highlighting answer before the virtual is asked.
	var st := str(sh.call("kotlin_highlighter_state"))
	_check(st == "script=KotlinCustomHighlighter clear=0 update=0 lines=0 asked= attached=unset", "hl_init",
		"a fresh highlighter was already asked something: %s" % st)
	var detached: Dictionary = sh.get_line_syntax_highlighting(0)
	_check(detached.is_empty(), "hl_detached",
		"the detached entry did not answer the engine's empty Dictionary: %s" % str(detached))
	st = str(sh.call("kotlin_highlighter_state"))
	var detached_lines := _value(st, "lines=")
	var detached_attach := _token(st, "attached=")
	_check(detached_lines == 0 and detached_attach == "detached", "hl_detached",
		"get_line_syntax_highlighting asked the virtual while detached (%s asks, attached=%s): %s"
			% [detached_lines, detached_attach, st])
	# update_cache() clears first and only then returns early, so a detached update is one clear and no update.
	sh.update_cache()
	st = str(sh.call("kotlin_highlighter_state"))
	_check(_value(st, "clear=") == 1 and _value(st, "update=") == 0, "hl_detached_update",
		"update_cache while detached should clear without updating: %s" % st)

	te.set_syntax_highlighter(sh)
	st = str(sh.call("kotlin_highlighter_state"))
	_check(_value(st, "clear=") == 2 and _value(st, "update=") == 1
			and _token(st, "attached=") == str(te.get_instance_id()), "hl_attach",
		"attaching should be one clear plus one update against this TextEdit: %s" % st)
	var editor = sh.get_text_edit()
	var editor_id: int = -1 if editor == null else editor.get_instance_id()
	_check(editor_id == te.get_instance_id(), "hl_attach_entry",
		"the bound get_text_edit answers %s for the highlighter attached to %s"
			% [editor_id, te.get_instance_id()])

	var line := 0
	var text: String = te.get_line(line)
	var answer: Dictionary = sh.get_line_syntax_highlighting(line)
	var asked := str(sh.call("kotlin_highlighter_state"))
	_check(_value(asked, "lines=") == 1 and _token(asked, "asked=") == str(line), "hl_ask",
		"the virtual did not see the ask: %s" % asked)
	# The columns come out of the fixture's own rule (the '#' column, then the end of the line), so nothing here
	# restates a number the script invented.
	var hash_at: int = text.find("#")
	var end_column: int = text.length()
	_check(hash_at >= 0 and answer.size() == 2 and answer.has(hash_at) and answer.has(end_column), "hl_answer",
		"line %s should highlight %d and %d: %s" % [text, hash_at, end_column, str(answer)])
	var again: Dictionary = sh.get_line_syntax_highlighting(line)
	asked = str(sh.call("kotlin_highlighter_state"))
	_check(_value(asked, "lines=") == 1 and again == answer, "hl_cache",
		"a second ask for the same line ran the virtual again: %s" % asked)

	# The Kotlin channel over the same public entry, on a twin pair whose virtual really did run.
	var te_kt = _make_text_edit("")
	var sh_kt = load("res://scripts/kotlin_custom_highlighter.kt").new()
	te_kt.set_syntax_highlighter(sh_kt)
	var gd := _hl_tokens(sh, line)
	var kt := str(store.call("highlighter_channel", sh_kt.get_instance_id(), line))
	print("GUI_CALLBACK_VIRTUALS highlighter_gd=", gd)
	print("GUI_CALLBACK_VIRTUALS highlighter_kotlin=", kt)
	_check(gd == kt, "hl_channel", "the two channels disagreed on the answered dictionary: gd=%s kotlin=%s"
			% [gd, kt])
	var kt_state := str(sh_kt.call("kotlin_highlighter_state"))
	_check(_value(kt_state, "lines=") == 1
			and _token(kt_state, "attached=") == str(te_kt.get_instance_id()), "hl_channel_ask",
		"the Kotlin call did not reach the virtual against its own TextEdit: %s" % kt_state)

	# Editing a line erases every cached row from that line minus one upward, so the same line is asked again and
	# the answer follows the new text.
	var replacement: String = text + "#tail"
	te.set_line(line, replacement)
	var invalidated: Dictionary = sh.get_line_syntax_highlighting(line)
	asked = str(sh.call("kotlin_highlighter_state"))
	_check(_value(asked, "lines=") == 2 and _token(asked, "asked=") == "0;0", "hl_invalidate",
		"set_line did not invalidate the highlighter cache: %s" % asked)
	_check(invalidated.size() == 2 and invalidated.has(replacement.find("#"))
			and invalidated.has(replacement.length()), "hl_invalidate_answer",
		"the re-asked answer did not follow %s: %s" % [replacement, str(invalidated)])
	sh.clear_highlighting_cache()
	asked = str(sh.call("kotlin_highlighter_state"))
	var clears := _value(asked, "clear=")
	_check(clears == 3, "hl_clear", "clear_highlighting_cache asked the virtual %s times, expected 3: %s"
			% [clears, asked])
	sh.get_line_syntax_highlighting(line)
	asked = str(sh.call("kotlin_highlighter_state"))
	_check(_value(asked, "lines=") == 3, "hl_clear_ask",
		"the explicit clear left the engine cache warm: %s" % asked)

	# The renamed twin: every entry falls back to the C++ base virtuals (syntax_highlighter.h:57, :60, :63), so
	# nothing is asked and nothing colours.
	te_kt.set_syntax_highlighter(sh_unbound)
	var un_state := str(sh_unbound.call("kotlin_highlighter_state"))
	_check(_value(un_state, "clear=") == 0 and _value(un_state, "update=") == 0, "hl_unbound_attach",
		"attaching asked the renamed highlighter even though only the *_unused spellings exist: %s" % un_state)
	var un_answer: Dictionary = sh_unbound.get_line_syntax_highlighting(line)
	_check(un_answer.is_empty(), "hl_unbound_answer",
		"the base _get_line_syntax_highlighting_impl should answer an empty Dictionary: %s" % str(un_answer))
	un_answer = sh_unbound.get_line_syntax_highlighting(line)
	sh_unbound.update_cache()
	sh_unbound.clear_highlighting_cache()
	un_state = str(sh_unbound.call("kotlin_highlighter_state"))
	print("GUI_CALLBACK_VIRTUALS highlighter_unbound=", un_state)
	for untouched in ["clear=", "update=", "lines="]:
		var moved := _value(un_state, untouched)
		_check(moved == 0, "hl_unbound", "%s moved %s times on the renamed highlighter: %s"
				% [untouched, moved, un_state])
	var un_asked := _token(un_state, "asked=")
	_check(un_asked == "" and un_answer.is_empty(), "hl_unbound",
		"the renamed highlighter recorded asks (%s) or colours (%s): %s" % [un_asked, str(un_answer), un_state])

	te.free()
	te_kt.free()
	sh.unref()
	sh_kt.unref()
	sh_unbound.unref()

# Answer-only tokens, so the two channels compare the marshalled Dictionary itself: `attached=` names a different
# object per pair and is asserted from each highlighter's own state instead.
func _hl_tokens(sh, line: int) -> String:
	var first: Dictionary = sh.get_line_syntax_highlighting(line)
	var second: Dictionary = sh.get_line_syntax_highlighting(line)
	return "line=%d size=%d cols=%s again=%d" % [line, first.size(), _columns(first), second.size()]

# Sorted numerically on both channels: the columns are integers, and a lexicographic sort would put "10" before "2".
func _columns(answer: Dictionary) -> String:
	var keys = []
	for key in answer.keys():
		keys.append(int(key))
	keys.sort()
	var parts = []
	for column in keys:
		parts.append(str(column))
	return ";".join(parts)

# Three of the five action fallbacks have no observation channel under the headless display server, and one of them
# would print an engine ERROR line if driven. They are refused by name, with the reason asserted from the server
# rather than from a guess:
#  * `has_feature` is overridden to answer false unconditionally (servers/display/display_server_headless.h:59), so
#    `_paste_primary_clipboard_internal` returns at its gate (scene/gui/text_edit.cpp:8721-8723) and the answered and
#    the renamed widget would look identical.
#  * `clipboard_set`/`clipboard_set_primary` are overridden to empty bodies (:168-169), so `_copy_internal`
#    (scene/gui/text_edit.cpp:8630-8668, `clipboard_set` at :8633 for a selection and :8661 for the full-line branch)
#    writes where nothing can read it. It is driven on the renamed twin anyway: the counter is what is asserted, and
#    the write is silent.
#  * `clipboard_get` is *not* overridden, so the base's ERR_FAIL_V_MSG(String(), ...)
#    (servers/display/display_server.cpp:547-549) prints one ERROR line and yields an empty string, which
#    `_paste_internal` (:8676-8681) returns on. Driving it on the renamed twin would put a self-inflicted engine error
#    into a scene gated on zero and prove nothing the answered `paste` counter does not already prove.
func _clipboard_refusals() -> void:
	var clipboard := DisplayServer.has_feature(DisplayServer.FEATURE_CLIPBOARD)
	var primary := DisplayServer.has_feature(DisplayServer.FEATURE_CLIPBOARD_PRIMARY)
	print("GUI_CALLBACK_VIRTUALS clipboard refusals server=", DisplayServer.get_name(),
		" feature_clipboard=", clipboard, " feature_primary=", primary)
	_check(not clipboard and not primary, "refusal_clipboard",
		"the display server now claims clipboard features, so the copy/paste fallbacks are observable and this "
			+ "scene should drive them instead of refusing them: %s/%s" % [str(clipboard), str(primary)])

# Reachability facts the batch was scoped by, each answered by the engine itself.
func _named_refusals() -> void:
	var unicode_bound := ClassDB.class_has_method("TextEdit", "handle_unicode_input", false)
	var setter_bound := ClassDB.class_has_method("SyntaxHighlighter", "set_text_edit", false)
	var flags_getter_bound := ClassDB.class_has_method("Container", "get_allowed_size_flags_horizontal", false)
	var completion_bound := ClassDB.class_has_method("CodeEdit", "request_code_completion", false)
	print("GUI_CALLBACK_VIRTUALS refusals unicode=", unicode_bound, " set_text_edit=", setter_bound,
		" flags_getter=", flags_getter_bound, " completion=", completion_bound)
	# `handle_unicode_input` binds no script spelling, which is exactly why _handle_unicode_input is only reachable
	# through the two key routes above.
	_check(not unicode_bound, "refusal_unicode_entry",
		"TextEdit.handle_unicode_input is script-bound now, so the direct route should be driven too")
	# `set_text_edit` is called by TextEdit.set_syntax_highlighter but is not itself callable from a script.
	_check(not setter_bound, "refusal_set_text_edit",
		"SyntaxHighlighter.set_text_edit is script-bound now, so detaching can be driven directly")
	# Container's two flag virtuals have exactly one engine caller each: the child Control's property validation asks its
	# parent container which size flags it may offer, inside the `Engine::get_singleton()->is_editor_hint()` branch of
	# `Control::_validate_property` (scene/gui/control.cpp:642-643, the calls at :647/:649) — which itself only runs when
	# the parent is a Container (:631). `Container::get_allowed_size_flags_horizontal`/`_vertical`
	# (scene/gui/container.cpp:208-221/:223-236) register no public `bind_method`, so a game cannot reach them either
	# way. The census records them as `engine-calls-it` with no caller guard: that mis-bucketing is what the next batch
	# fixes in parity/api_virtual_census.py before those two are attempted.
	_check(not flags_getter_bound and not Engine.is_editor_hint(), "refusal_container",
		"Container.get_allowed_size_flags_horizontal is reachable in game mode after all: bound=%s editor=%s"
			% [str(flags_getter_bound), str(Engine.is_editor_hint())])
	# The CodeEdit completion trio is named here but driven by its own probe (P5-346b,
	# scene/code_completion_virtuals_probe.gd): unlike the pair above it has a public entry, and that entry is the only
	# route into the three virtuals, so this file keeps the observation and the other file owns the cells.
	_check(completion_bound, "codeedit_entry",
		"CodeEdit.request_code_completion lost its binding, so code_completion_virtuals_probe has no route left")

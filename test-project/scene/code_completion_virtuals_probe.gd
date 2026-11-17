extends Node

# P5-346b (matrix 1.15) — the three CodeEdit completion virtuals that P5-345 named and deferred, now driven.
# Each one sits in front of engine code that only runs when nothing answers, so the driver asserts both halves: what
# the script saw, and what the engine therefore did *not* do.
#  * `_request_code_completion(force)` — `CodeEdit::request_code_completion` returns on the first answer
#    (scene/gui/code_edit.cpp:2481-2484), before the same-kind ignore heuristic and before `code_completion_requested`
#    is emitted (:2510), so on the answered twin the signal stays silent and on the renamed twin it fires. The answer
#    then promotes the rows the driver submitted through `update_code_completion_options` (:2537-2542), which is what
#    puts a candidate list in front of the filter virtual.
#  * `_filter_code_completion_candidates(candidates)` — asked at :3897, and only inside
#    `if (GDVIRTUAL_IS_OVERRIDDEN(...))` (:3874). The overridden branch takes the script's order verbatim (the engine's
#    own `sort_custom` at :4151 lives in the internal branch this replaces), reads the answer back key by key
#    (:3909-3915) and cancels the popup when the answer is empty (:3900-3902) — which is why an empty Kotlin answer is
#    a cell of its own rather than a no-op. The internal branch, which the fallback twins take instead, computes
#    `code_completion_base` from the text before the caret (:3988-3993) and keeps the rows whose display carries that
#    base as a **subsequence** (:4062-4112); `_survivors()` re-implements exactly that rule to derive the expected size.
#  * `_confirm_code_completion(replace)` — asked at :2604, *after* the `!is_editable() || !code_completion_active`
#    guard at :2600-2602, so the counter can only move with a live popup, and the answered twin's text therefore stays
#    where it was while the internal insertion (:2621-2648, which for a caret at the end of the line removes the base
#    and writes the selected `insert_text`) moves the fallback twins'.
# The candidates are seeded from ROWS below, in GDScript, into every twin — so no expectation in this file restates a
# number the script or the engine owns: `recv=` is checked against ROWS, the engine's list against the script's `sent=`,
# and the fallback sizes against `_survivors(ROWS, BASE)`.
# The two channels (`code_completion_store.kt` and `_completion_tail()` here) drive the same tail over twins that
# answer nothing, because a cross-language string may only carry what both languages print identically: sizes, display
# text, indices and the widget. An engine value printed through a language formatter is not that
# (`str(Color(0.5, 0.25, 1.0, 1.0))` is "(0.5, 0.25, 1, 1)"), so the seven-key round trip is asserted on the answered
# twin alone, in GDScript, against the values the driver seeded.
# One cell is a refusal rather than an answer: a `default_value` carrying a RefCounted cannot cross this boundary at
# all (a borrowed reference inside a Variant has no owner — `borrowedObject` in godot/binding/PackedMarshalling.kt), so
# the whole argument is refused, the user's filter never runs, and the engine — which reads a failed call as "nothing
# to complete" — cancels. That is asserted from the ledger, not from a printed line.
# Nothing here prints an engine ERROR line: `set_code_completion_selected_index`'s ERR_FAIL_INDEX (:2591) is kept out
# of reach by only asking for an index that exists, and the refusal cell goes through the argument path, which answers
# a call error rather than printing.

var failures := 0
var store = null
var emitted := {}

# The base the engine's internal branch walks back to (:3989-3994) has to be something the seeded rows disagree on:
# 'c','o','t' is a subsequence of "compute" and "compact" (:4067-4112) and of neither of the other two, which is what
# makes `size=` on the fallback twins a derived number rather than the count of rows submitted.
const BASE := "cot"
const DROP := "-"
const SYNTH_LEAD := 1

const ROWS := [
	{"kind": CodeEdit.KIND_FUNCTION, "display": "compute", "insert": "compute()",
		"color": Color(0.5, 0.25, 1.0, 1.0), "icon": "theme", "default": 7,
		"location": CodeEdit.LOCATION_LOCAL},
	{"kind": CodeEdit.KIND_VARIABLE, "display": "comp" + DROP + "over", "insert": "dropped",
		"color": Color(0.25, 0.25, 0.25, 1.0), "icon": null, "default": "txt",
		"location": CodeEdit.LOCATION_OTHER_USER_CODE},
	{"kind": CodeEdit.KIND_CONSTANT, "display": "compile", "insert": "compile!",
		"color": Color(1.0, 0.0, 0.5, 0.75), "icon": null, "default": Color(0.75, 0.5, 0.25, 1.0),
		"location": CodeEdit.LOCATION_PARENT_MASK},
	{"kind": CodeEdit.KIND_KEYWORD, "display": "compact", "insert": "compact",
		"color": Color(1.0, 1.0, 1.0, 1.0), "icon": null, "default": null,
		"location": CodeEdit.LOCATION_OTHER},
]
# The cancel round: every row carries the drop marker, so the fixture's rule answers nothing.
const ROWS_ALL_DROP := [
	{"kind": CodeEdit.KIND_CLASS, "display": "comp" + DROP + "only", "insert": "gone",
		"color": Color(0.5, 0.5, 0.5, 0.75), "icon": null, "default": 3,
		"location": CodeEdit.LOCATION_OTHER},
]

func _ready() -> void:
	var store_script := load("res://scripts/code_completion_store.kt")
	_check(store_script != null, "setup", "code_completion_store.kt did not load")
	if store_script == null:
		print("CODE_COMPLETION_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "code_completion_virtuals_probe", failures)
		return
	store = Node2D.new()
	store.set_script(store_script)
	add_child(store)
	_answered_family()
	_refused_default()
	_fallback_family()
	store.free()
	print("CODE_COMPLETION_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "code_completion_virtuals_probe", failures)

func _check(condition: bool, cell: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("CODE_COMPLETION_FAIL ", cell, " ", detail)

func _value(text: String, key: String) -> int:
	# Whole-token match, key including the '=': "req_force=" must not answer a query for "request=".
	for token in text.split(" "):
		if token.begins_with(key):
			return int(token.substr(key.length()))
	return -999

func _token(text: String, key: String) -> String:
	for token in text.split(" "):
		if token.begins_with(key):
			return token.substr(key.length())
	return ""

# The fixture joins rounds with '/' and candidates with '+': take one round out before splitting the other way.
func _round(text: String, index: int) -> String:
	var rounds := text.split("/")
	return rounds[index] if index < rounds.size() else ""

func _candidates(round: String) -> Array:
	return round.split("+") if round != "" else []

func _probe() -> String:
	var probe = KotlinScript.new()
	return probe.probe_state()

func _delta(before: String, after: String, key: String) -> float:
	return _value(after, key) - _value(before, key)

func _make_code_edit(script_path: String):
	var ce = CodeEdit.new() if script_path == "" else load(script_path).new()
	ce.set_text(BASE)
	ce.set_editable(true)
	ce.size = Vector2(240, 90)
	add_child(ce)
	return ce

func _seed(ce, rows: Array, theme) -> void:
	for row in rows:
		ce.add_code_completion_option(row["kind"], row["display"], row["insert"], row["color"],
			theme if row["icon"] == "theme" else null, row["default"], row["location"])

func _watch(ce, label: String) -> void:
	emitted[label] = 0
	ce.code_completion_requested.connect(func() -> void: emitted[label] += 1)

func _kept(rows: Array) -> Array:
	var out: Array = []
	for row in rows:
		if row["display"].find(DROP) < 0:
			out.push_back(row)
	return out

# The candidate token kotlin_custom_code_edit.kt renders, rebuilt here from the same row the driver seeded. '~'
# between fields and '+' between candidates are the fixture's separators; a value never carries one. Field order is
# the engine's own Dictionary order (:3884-3890).
func _describe(row, theme) -> String:
	var icon := "-" if row["icon"] == null else "o" + str(theme.get_instance_id())
	return "%s~%s~%s~%s~%s~%s~%s" % [row["kind"], row["display"], row["insert"], _color(row["color"]),
		icon, _default(row["default"]), row["location"]]

func _color(color: Color) -> String:
	return "c" + str(color.r) + "," + str(color.g) + "," + str(color.b) + "," + str(color.a)

func _default(value) -> String:
	match typeof(value):
		TYPE_NIL:
			return "-"
		TYPE_INT:
			return "n" + str(value)
		TYPE_FLOAT:
			return "f" + str(value)
		TYPE_BOOL:
			return "b" + ("1" if value else "0")
		TYPE_STRING:
			return "s" + str(value)
		TYPE_COLOR:
			return _color(value)
		_:
			return "?" + str(value)

func _joined(parts: Array) -> String:
	var text := ""
	for i in range(parts.size()):
		text += parts[i] if i == 0 else "+" + parts[i]
	return text

# The fixture's documented rule, minus the candidate it contributes itself: the marked rows drop out and what is left
# comes back reversed. The script's own row is the leading entry of `sent=`, and its values can only be checked
# against the engine's list — the driver never sees them, which is the point of that half of the cell.
func _answer_tail(rows: Array, theme) -> String:
	var survivors := _kept(rows)
	var parts: Array = []
	for i in range(survivors.size() - 1, -1, -1):
		parts.push_back(_describe(survivors[i], theme))
	return _joined(parts)

func _survivors(rows: Array, base: String) -> Array:
	var out: Array = []
	for row in rows:
		if _is_subsequence(base.to_lower(), row["display"].to_lower()):
			out.push_back(row)
	return out

func _is_subsequence(needle: String, haystack: String) -> bool:
	var at := 0
	for i in range(haystack.length()):
		if at < needle.length() and haystack[i] == needle[at]:
			at += 1
	return at == needle.length()

func _state(ce) -> String:
	return str(ce.call("kotlin_code_edit_state"))

func _answered_family() -> void:
	var theme := Theme.new()
	var ce = _make_code_edit("res://scripts/kotlin_custom_code_edit.kt")
	_watch(ce, "answered")
	# Inactive: the two getters answer the engine's own empty shapes (:2545-2548, :2583-2585).
	_check(ce.get_code_completion_options().is_empty(), "init",
		"a fresh CodeEdit already had a completion list: %s" % str(ce.get_code_completion_options()))
	_check(ce.get_code_completion_selected_index() == -1, "init",
		"a fresh CodeEdit is not showing a completion, so its selected index is -1: %s"
			% str(ce.get_code_completion_selected_index()))
	_check(_state(ce) == _untouched_state("KotlinCustomCodeEdit"), "init_state",
		"a fresh fixture had already been asked something: %s" % _state(ce))

	_seed(ce, ROWS, theme)
	ce.request_code_completion(true)
	var state := _state(ce)
	print("CODE_COMPLETION answered_state=", state)
	var kept := _kept(ROWS)
	var want_recv := _joined(ROWS.map(func(row): return _describe(row, theme)))
	var want_tail := _answer_tail(ROWS, theme)
	_check(_value(state, "request=") == 1, "request_count",
		"_request_code_completion answered %s times for one request: %s" % [_value(state, "request="), state])
	_check(_token(state, "req_force=") == "1", "request_arg",
		"the marshalled force is %s, not the true the driver passed: %s" % [_token(state, "req_force="), state])
	_check(emitted["answered"] == 0, "request_suppression",
		"request_code_completion emitted code_completion_requested (:2510) although the virtual answered: %s"
			% str(emitted["answered"]))
	_check(_value(state, "filter=") == 1, "filter_count",
		"update_code_completion_options asked the filter %s times: %s" % [_value(state, "filter="), state])
	_check(_token(state, "filt_sizes=") == str(ROWS.size()), "filter_size",
		"the script saw %s candidates, not the %d the driver submitted: %s"
			% [_token(state, "filt_sizes="), ROWS.size(), state])
	_check(_round(_token(state, "recv="), 0) == want_recv, "filter_arg",
		"the marshalled Array[Dictionary] is not what was seeded:\n got=%s\nwant=%s"
			% [_round(_token(state, "recv="), 0), want_recv])
	# The engine installed the answer — in the script's order, with the script's values. `sent=` is the script's memory
	# of what it handed back, so the comparison pins the writer: the row this file never seeded can only be checked
	# against the engine's list, and the rows it did seed are first tied back to the seeded table, right below.
	var options: Array = ce.get_code_completion_options()
	var fields := _candidates(_round(_token(state, "sent="), 0))
	_check(_joined(fields.slice(SYNTH_LEAD)) == want_tail, "filter_answer",
		"the script's own survivors are not the table's kept rows, reversed:\n got=%s\nwant=%s"
			% [_joined(fields.slice(SYNTH_LEAD)), want_tail])
	_check(fields.size() == kept.size() + SYNTH_LEAD, "answer_size",
		"the script answered %s candidates, not the %d survivors plus its own: %s"
			% [fields.size(), kept.size(), state])
	_check(options.size() == fields.size(), "installed_size",
		"the engine lists %s options for an answer of %s: %s" % [options.size(), fields.size(), state])
	# Bounded by both lists: a size mismatch is counted by `installed_size` above, and indexing past the shorter one
	# would abort the function before the remaining cells ran.
	for i in range(mini(options.size(), fields.size())):
		var option: Dictionary = options[i]
		var parts := str(fields[i]).split("~")
		var engine_icon = option["icon"]
		var icon_tag := "-" if engine_icon == null else "o" + str(engine_icon.get_instance_id())
		var detail := "row %d: engine=%s %s %s %s %s %s %s script=%s" % [i, option["kind"], option["display_text"],
			option["insert_text"], option["font_color"], engine_icon, option["default_value"], option["location"],
			fields[i]]
		_check(str(option["kind"]) == parts[0] and str(option["display_text"]) == parts[1]
			and str(option["insert_text"]) == parts[2] and _color(option["font_color"]) == parts[3]
			and icon_tag == parts[4] and _default(option["default_value"]) == parts[5]
			and str(option["location"]) == parts[6], "installed_values", detail)
	# Indexing the installed list is only safe once the size cells above agree; a mismatch there is already counted.
	if not options.is_empty():
		_check(str(options[0]["display_text"]) != str(ROWS[0]["display"]), "order_authoritative",
			"the engine listed the answer in submission order, so its own sort ran: %s" % str(options))
		_check(str(options[options.size() - 1]["display_text"]) == str(kept[0]["display"]), "order_reversed",
			"the script's last survivor is not the engine's last row: %s vs %s"
				% [str(options[options.size() - 1]["display_text"]), str(kept[0]["display"])])
	# A first install cannot move the selection: `code_completion_current_selected` is 0 on a fresh CodeEdit
	# (scene/gui/code_edit.h:247) and `_should_reset_selected_option_for_new_options` (:3928, body at :4175-4190)
	# compares row by row against the previous list, which is empty here.
	_check(ce.get_code_completion_selected_index() == 0, "selected",
		"a freshly installed list selects index %s, not 0: %s"
			% [str(ce.get_code_completion_selected_index()), state])

	# Confirm while the popup is live, then while the guard says it is not: the guard at :2600-2602 runs first.
	var selected_insert := "-" if options.is_empty() else str(options[0]["insert_text"])
	var text_before: String = ce.get_text()
	ce.confirm_code_completion(true)
	state = _state(ce)
	_check(_value(state, "confirm=") == 1, "confirm_count",
		"_confirm_code_completion answered %s times for one confirm: %s" % [_value(state, "confirm="), state])
	_check(_token(state, "conf_replace=") == "1", "confirm_arg",
		"the marshalled replace is %s, not the true the driver passed: %s"
			% [_token(state, "conf_replace="), state])
	_check(ce.get_text() == text_before, "confirm_suppression",
		"answering _confirm_code_completion still let the engine insert (%s over %s): %s"
			% [selected_insert, text_before, ce.get_text()])
	ce.set_editable(false)
	ce.confirm_code_completion(true)
	ce.set_editable(true)
	state = _state(ce)
	_check(_value(state, "confirm=") == 1, "confirm_guard",
		"the virtual ran while is_editable() was false, although the guard at :2600 answers first: %s" % state)

	# The cancel round: nothing survives the script's rule, so the answer is empty and the popup goes away.
	_seed(ce, ROWS_ALL_DROP, theme)
	ce.request_code_completion(true)
	state = _state(ce)
	print("CODE_COMPLETION cancel_state=", state)
	_check(_value(state, "request=") == 2, "cancel_request",
		"the second request answered %s times: %s" % [_value(state, "request="), state])
	_check(_token(state, "filt_sizes=") == "%d;%d" % [ROWS.size(), ROWS_ALL_DROP.size()], "cancel_size",
		"the filter saw %s, not one round of %d and one of %d: %s"
			% [_token(state, "filt_sizes="), ROWS.size(), ROWS_ALL_DROP.size(), state])
	_check(_round(_token(state, "recv="), 1)
		== _joined(ROWS_ALL_DROP.map(func(row): return _describe(row, theme))), "cancel_arg",
		"the second argument is %s: %s" % [_round(_token(state, "recv="), 1), state])
	_check(_round(_token(state, "sent="), 1) == "", "cancel_answer",
		"the script answered something for a round with no survivor: %s" % state)
	_check(ce.get_code_completion_options().is_empty(), "cancel_options",
		"an empty answer left a popup up: %s" % str(ce.get_code_completion_options()))
	_check(ce.get_code_completion_selected_index() == -1, "cancel_selected",
		"a cancelled completion still reports a selection: %s" % str(ce.get_code_completion_selected_index()))
	_check(ce.get_text() == text_before, "cancel_text",
		"cancelling the completion edited the text: %s" % ce.get_text())
	ce.free()

# A `default_value` that carries an object cannot cross: the record is refused as a whole, the user's filter never
# runs, and the engine — which reads a failed call as "nothing to complete" — cancels. Counted once, in one place.
func _refused_default() -> void:
	var theme := Theme.new()
	var ce = _make_code_edit("res://scripts/kotlin_custom_code_edit.kt")
	_watch(ce, "refused")
	var before := _probe()
	ce.add_code_completion_option(CodeEdit.KIND_PLAIN_TEXT, "ref" + DROP + "used", "used",
		Color(0.5, 0.5, 0.5, 1.0), theme, theme, CodeEdit.LOCATION_OTHER)
	ce.request_code_completion(true)
	var after := _probe()
	var state := _state(ce)
	print("CODE_COMPLETION refused_state=", state, " container_fail_delta=",
		_delta(before, after, "container_fail="))
	_check(_delta(before, after, "container_fail=") == 1.0, "refused_count",
		"the object-valued default_value refused %s containers, not one: %s"
			% [_delta(before, after, "container_fail="), after])
	_check(_delta(before, after, "err_invalid_argument=") == 1.0, "refused_arg",
		"the refusal did not answer the engine's call as an invalid argument: %s" % after)
	_check(_value(state, "request=") == 1, "refused_request",
		"_request_code_completion should still have run: %s" % state)
	_check(_value(state, "filter=") == 0, "refused_filter",
		"the filter ran on an argument it was never given: %s" % state)
	_check(ce.get_code_completion_options().is_empty(), "refused_options",
		"a refused argument still left a popup up: %s" % str(ce.get_code_completion_options()))
	_check(ce.get_code_completion_selected_index() == -1, "refused_selected",
		"a refused argument left a selection behind: %s" % str(ce.get_code_completion_selected_index()))
	_check(ce.get_text() == BASE, "refused_text", "a refused argument edited the widget: %s" % ce.get_text())
	_check(emitted["refused"] == 0, "refused_signal",
		"the request fell through to the engine's own emission: %s" % str(emitted["refused"]))
	ce.free()

# The fallback twins: two with no script at all (one driven from GDScript, one through the store) and one whose three
# virtuals are renamed away. All three answer nothing, so the engine filters, sorts and inserts — and all three have to
# agree, which is what says the renamed script is invisible to the engine and the Kotlin channel marshals the same.
func _fallback_family() -> void:
	var theme := Theme.new()
	var plain_gd = _make_code_edit("")
	var plain_kt = _make_code_edit("")
	var un = _make_code_edit("res://scripts/kotlin_custom_code_edit_unbound.kt")
	_watch(plain_gd, "plain_gd")
	_watch(plain_kt, "plain_kt")
	_watch(un, "unbound")
	for twin in [plain_gd, plain_kt, un]:
		_seed(twin, ROWS, theme)
	var gd := _completion_tail(plain_gd)
	var kt := str(store.call("codeEditChannel", plain_kt.get_instance_id()))
	var fallback := _completion_tail(un)
	print("CODE_COMPLETION channel_gd=", gd)
	print("CODE_COMPLETION channel_kotlin=", kt)
	print("CODE_COMPLETION channel_unbound=", fallback)
	_check(gd == kt, "channel", "the two channels disagreed: gd=%s kotlin=%s" % [gd, kt])
	_check(gd == fallback, "channel_unbound",
		"a Kotlin script that answers nothing is not the same engine as no script at all: gd=%s unbound=%s"
			% [gd, fallback])
	# The internal branch's own work, derived from the seed: the base is the text before the caret, the survivors are
	# the rows whose display carries that base as a subsequence (:4062-4112), and the engine sorted the list it kept
	# (:4151) — which is why the row order is only compared as a set here.
	var want_size: int = _survivors(ROWS, BASE).size()
	_check(_value(gd, "size=") == want_size, "internal_size",
		"the engine kept %s rows for a base of '%s', not the %d that contain it as a subsequence: %s"
			% [_value(gd, "size="), BASE, want_size, gd])
	var order := _token(gd, "order=").split(",")
	var matched := 0
	for row in ROWS:
		if row["display"] in order:
			matched += 1
	_check(matched == want_size, "internal_rows",
		"the engine's list (%s) is not made of the %d seeded rows that match the base: %s"
			% [str(order), want_size, gd])
	# The engine's own confirm (:2621-2648, replace=true with the caret at the end of the line) removes
	# `code_completion_base` and writes the *selected* row's insert_text — the row read out of the same channel string,
	# so this pins :2618 rather than only "some text appeared".
	var inserts := {}
	for row in ROWS:
		inserts[row["display"]] = row["insert"]
	var sel := _value(gd, "sel=")
	var want_insert := "" if sel < 0 or sel >= order.size() else str(inserts.get(order[sel], ""))
	_check(_token(gd, "text=") == want_insert, "internal_confirm",
		"the engine's confirm left %s, not the insert_text %s of the row at the selected index: %s"
			% [_token(gd, "text="), want_insert, gd])
	var un_state := _state(un)
	print("CODE_COMPLETION unbound_state=", un_state)
	for untouched in ["request=", "filter=", "confirm="]:
		var moved := _value(un_state, untouched)
		_check(moved == 0, "unbound", "%s moved %s times on the renamed fixture: %s" % [untouched, moved, un_state])
	for empty in ["req_force=", "filt_sizes=", "recv=", "sent=", "conf_replace="]:
		var recorded := _token(un_state, empty)
		_check(recorded == "", "unbound", "%s recorded %s on the renamed fixture: %s" % [empty, recorded, un_state])
	_check(emitted["unbound"] == 1, "unbound_signal",
		"the renamed fixture's request did not fall through to the engine's emission: %s"
			% str(emitted["unbound"]))
	_check(emitted["plain_gd"] == 1 and emitted["plain_kt"] == 1, "control_signal",
		"the signal did not fire on the twins with no script (%s / %s), so the suppression cell proves nothing"
			% [str(emitted["plain_gd"]), str(emitted["plain_kt"])])
	var runs := str(store.call("kotlin_state"))
	_check(runs == "script=CodeCompletionStore runs=1", "store_runs", "the store ran the wrong number of sequences: %s" % runs)
	plain_gd.free()
	plain_kt.free()
	un.free()

# The GDScript mirror of code_completion_store.kt's codeEditChannel: the same calls, in the same order, rendered with
# the same tokens.
func _completion_tail(ce) -> String:
	ce.request_code_completion(true)
	ce.set_caret_line(0, false)
	ce.set_caret_column(ce.get_line(0).length())
	ce.update_code_completion_options(true)
	var options: Array = ce.get_code_completion_options()
	var parts: Array = []
	for option in options:
		parts.push_back(str(option["display_text"]))
	var wanted: int = 1 if options.size() > 1 else 0
	ce.set_code_completion_selected_index(wanted)
	var selected: int = ce.get_code_completion_selected_index()
	ce.confirm_code_completion(true)
	return "size=%d order=%s sel=%d text=%s lines=%d caret=%d_%d editable=%s" % [
		options.size(), ",".join(parts), selected, _flat(ce.get_text()), ce.get_line_count(),
		ce.get_caret_line(0), ce.get_caret_column(0), _on(ce.is_editable())]

func _flat(text: String) -> String:
	return text.replace("\n", "/")

func _on(value: bool) -> String:
	return "1" if value else "0"

func _untouched_state(script_name: String) -> String:
	return "script=%s request=0 req_force= filter=0 filt_sizes= recv= sent= confirm=0 conf_replace=" % script_name

@tool
extends EditorPlugin

const STORE := "res://scripts/break_store.kt"
const SCENE := "res://scene/headless_breakpoint_probe.tscn"
var failures := 0

class Observer extends EditorDebuggerPlugin:
	var session: EditorDebuggerSession
	var breaks := 0
	var continues := 0
	var owners := []
	var tables := []
	var completed := []
	func _has_capture(prefix: String) -> bool:
		return prefix == "hbprobe"
	func _capture(message: String, data: Array, _id: int) -> bool:
		if message == "hbprobe:owners":
			owners = data.duplicate()
		if message == "hbprobe:tables":
			tables.append(data.duplicate(true))
		if message == "hbprobe:done":
			completed.append(data.duplicate(true))
		return true
	func _setup_session(id: int) -> void:
		session = get_session(id)
		session.breaked.connect(func(_can_debug): breaks += 1)
		session.continued.connect(func(): continues += 1)

func _enter_tree() -> void:
	if OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "headless-native-breakpoints":
		call_deferred("_run")

func _check(answer: bool, detail: String) -> void:
	if not answer:
		failures += 1
		print("HEADLESS_BREAKPOINT_FAIL ", detail)

func _until(ready: Callable, timeout_ms := 15000) -> bool:
	var end := Time.get_ticks_msec() + timeout_ms
	while Time.get_ticks_msec() < end:
		if ready.call():
			return true
		await get_tree().process_frame
	return ready.call()

func _items(root: TreeItem) -> Array:
	if root == null:
		return []
	var result := [root]
	var child := root.get_first_child()
	while child != null:
		result.append_array(_items(child))
		child = child.get_next()
	return result

func _debugger() -> Node:
	var all := get_editor_interface().get_base_control().find_children("*", "ScriptEditorDebugger", true, false)
	return all[0] if not all.is_empty() else null

func _panel_lines(debugger: Node) -> Array:
	for tree in debugger.find_children("*", "Tree", true, false):
		for item in _items(tree.get_root()):
			if item.get_text(0) != STORE:
				continue
			var lines := []
			var child: TreeItem = item.get_first_child()
			while child != null:
				lines.append(int(child.get_text(0).get_slice(" ", 1)))
				child = child.get_next()
			lines.sort()
			return lines
	return []

func _frames(debugger: Node) -> Array:
	for tree in debugger.find_children("*", "Tree", true, false):
		if tree.get_column_title(0) == "Stack Frames":
			var rows := []
			for item in _items(tree.get_root()):
				if item != tree.get_root():
					rows.append(item.get_text(0))
			return rows
	return []

func _marks(code: CodeEdit) -> Array:
	var result := []
	for row in code.get_breakpointed_lines():
		result.append(row)
	result.sort()
	return result

func _results(inspector: EditorInspector) -> Array:
	var model := inspector.get_edited_object()
	var rows := []
	if model:
		for prop in model.get_property_list():
			var key := str(prop.name)
			if key.begins_with("Evaluated/"):
				rows.append([key.trim_prefix("Evaluated/").uri_decode(), model.get(key)])
	return rows

func _members(debugger: Node) -> Dictionary:
	for inspector in debugger.find_children("*", "EditorInspector", true, false):
		var model: Object = inspector.get_edited_object()
		if not model:
			continue
		var rows := {}
		for prop in model.get_property_list():
			var key := str(prop.name)
			if key in ["Members/transferAccessorTrace", "Members/transferAccessor", "Members/hits", "Members/self"]:
				rows[key.trim_prefix("Members/")] = model.get(key)
		if not rows.is_empty():
			return rows
	return {}

func _evaluate(debugger: Node, index: int, outer: bool, owners: Array, caller := false) -> void:
	var panel := debugger.find_child("Evaluator", true, false)
	if panel == null:
		_check(false, "Evaluator unavailable")
		return
	var input := panel.get_child(0).get_child(0) as LineEdit
	var inspector := panel.find_children("*", "EditorInspector", true, false).front() as EditorInspector
	var evaluate := panel.get_child(0).get_child(2) as Button
	var clear := panel.get_child(0).get_child(3) as Button
	if not input or not inspector or not evaluate or not clear or not input.editable:
		_check(false, "Evaluator unavailable at stop")
		return
	if outer and not caller:
		_check(_results(inspector).is_empty(), "stale results on new run")
	var queries := [["note.substr(0, times - 1)", "hea"], ["times * 2", 8]] if outer else [["value + 1", 5]]
	var hits := 4 if caller else (0 if outer else 12)
	_check(await _until(func(): return _members(debugger).get("hits") == hits and _members(debugger).has("transferAccessor"), 3000), "member rows unavailable")
	var members := _members(debugger)
	print("HEADLESS_MEMBERS play=", index, " outer=", outer, " rows=", JSON.stringify(members))
	_check(members.get("transferAccessorTrace") == "" and members.get("transferAccessor") == "<computed property>", "implicit getter ran")
	_check(owners.size() == 2 and owners[0] != owners[1] and members.get("self") == owners[0 if outer else 1], "wrong instance ID")
	queries.append(["hits", hits])
	queries.append(["self.hits + 1", hits + 1])
	queries.append(["self.label", "breakstore" if outer else "nested"])
	if index == 2:
		# The inner breakpoint is disabled here. Explicit method calls may mutate
		# the selected receiver, but refreshing the inspector must not replay them.
		queries.append_array([["self.kotlin_inner(3)", "inner:3"], ["self.hits", 3],
			["self.kotlin_state()", "script=BreakStore label=breakstore hits=3"],
			["self.kotlin_inner(-3)", "inner:-3"], ["self.hits", 0]])
	for pair in queries:
		var n := _results(inspector).size()
		input.text = pair[0]
		input.text_changed.emit(input.text)
		_check(not evaluate.disabled, "evaluate disabled")
		if n % 2 == 0:
			input.text_submitted.emit(input.text)
		else:
			evaluate.pressed.emit()
		if not await _until(func(): return _results(inspector).size() > n, 3000):
			_check(false, "missing %s rows=%s" % [pair[0], _results(inspector)])
			return
		var actual: Array = _results(inspector)[0]
		print("HEADLESS_EVALUATOR play=", index, " outer=", outer, " result=", JSON.stringify(actual))
		_check(actual == pair and typeof(actual[1]) == typeof(pair[1]), "wrong evaluator result")
		_check(input.text.is_empty(), "submitted expression not cleared")
	if not outer:
		clear.pressed.emit()
		_check(_results(inspector).is_empty(), "clear failed")

func _play(observer: Observer, debugger: Node, index: int, expected: Array, flags: Array) -> void:
	var base := observer.breaks
	var done_base := observer.completed.size()
	var table_base := observer.tables.size()
	observer.owners.clear()
	get_editor_interface().play_custom_scene(SCENE)
	if not await _until(func(): return observer.session != null and observer.session.is_active()):
		_check(false, "play %d did not connect" % index)
		return
	for wanted in expected:
		if not await _until(func(): return observer.breaks > base):
			_check(false, "play %d missed stop %s" % [index, wanted])
			return
		base += 1
		var top := "0 - %s:%d - at function: %s" % [STORE, wanted[0], wanted[1]]
		_check(await _until(func(): return not _frames(debugger).is_empty() and _frames(debugger)[0] == top),
			"play %d wrong remote frame %s" % [index, _frames(debugger)])
		print("HEADLESS_BREAKPOINT_STOP play=", index, " frames=", _frames(debugger))
		await _evaluate(debugger, index, wanted[1] == "kotlin_outer", observer.owners)
		if wanted[1] == "kotlin_inner":
			var switched := false
			for tree in debugger.find_children("*", "Tree", true, false):
				if tree.get_column_title(0) == "Stack Frames" and tree.get_root().get_child_count() == 2:
					tree.get_root().get_child(1).select(0)
					switched = true
					break
			_check(switched, "missing caller frame")
			if switched:
				await _evaluate(debugger, index, true, observer.owners, true)
		var before := observer.continues
		observer.session.send_message("continue", [])
		_check(await _until(func(): return observer.continues > before), "resume did not leave the break")
	_check(await _until(func(): return observer.completed.size() > done_base and not observer.session.is_active()),
		"play %d did not finish" % index)
	_check(observer.breaks == base, "play %d had an extra stop" % index)
	var tables := observer.tables.slice(table_base)
	_check(tables == [["before", flags], ["after", flags]], "play %d remote tables %s" % [index, tables])
	var result: Array = observer.completed[-1] if observer.completed.size() > done_base else []
	_check(result.size() == 5 and result[3] == OS.get_environment("GODOT_KOTLIN_PROBE_OWNER") and result[4] == true
		and result[0] == "outer:headless:4:true" and result[1] == "headless" and result[2] == 0,
		"play %d answer/display/instance residue %s" % [index, result])
	_check(_frames(debugger).is_empty(), "play %d left stale stack frames" % index)
	print("HEADLESS_BREAKPOINT_PLAY index=", index, " stops=", expected.size(), " tables=", tables,
		" result=", result, " active=", observer.session.is_active(), " frames_after=", _frames(debugger))

func _run() -> void:
	_check(DisplayServer.get_name() == "headless", "editor is not headless")
	await get_tree().create_timer(0.5).timeout
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	ProjectSettings.set_setting("godot_kotlin/build/source_dir", "res://scripts")
	var observer := Observer.new()
	add_debugger_plugin(observer)
	var script := load(STORE)
	get_editor_interface().edit_script(script, 1, 1, false)
	await get_tree().create_timer(0.5).timeout
	var tab := get_editor_interface().get_script_editor().get_current_editor()
	var code := tab.get_base_editor() as CodeEdit if tab != null else null
	var debugger := _debugger()
	if code == null or debugger == null:
		_check(false, "native CodeEdit or debugger unavailable")
	else:
		code.indent_use_spaces = true
		code.indent_size = 4
		var outer := -1
		var inner := -1
		for row in code.get_line_count():
			if code.get_line(row).contains("fun kotlin_outer("):
				outer = row + 1
			if code.get_line(row).contains("fun kotlin_inner("):
				inner = row + 1
		_check(outer > 0 and inner > outer, "actual Kotlin tab did not contain target methods")
		code.clear_breakpointed_lines()
		for row in [0, outer - 1, inner - 1]:
			code.set_line_as_breakpoint(row, true)
		_check(_marks(code) == [0, outer - 1, inner - 1] and _panel_lines(debugger) == [1, outer, inner],
			"CodeEdit marks and editor breakpoint table did not agree")
		print("HEADLESS_BREAKPOINT_SET marks=", _marks(code), " panel=", _panel_lines(debugger))
		await _play(observer, debugger, 1, [[outer, "kotlin_outer"], [inner, "kotlin_inner"]], [true, true, true])
		code.set_line_as_breakpoint(0, false)
		code.set_line_as_breakpoint(inner - 1, false)
		_check(_marks(code) == [outer - 1] and _panel_lines(debugger) == [outer], "partial removal did not propagate")
		print("HEADLESS_BREAKPOINT_PARTIAL marks=", _marks(code), " panel=", _panel_lines(debugger))
		await _play(observer, debugger, 2, [[outer, "kotlin_outer"]], [true, false, false])
		code.clear_breakpointed_lines()
		_check(_marks(code).is_empty() and _panel_lines(debugger).is_empty(), "final removal did not propagate")
		await _play(observer, debugger, 3, [], [false, false, false])
		print("HEADLESS_BREAKPOINT_CLEAN marks=", _marks(code), " panel=", _panel_lines(debugger))
	if get_editor_interface().is_playing_scene():
		get_editor_interface().stop_playing_scene()
	remove_debugger_plugin(observer)
	print("HEADLESS_BREAKPOINT_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

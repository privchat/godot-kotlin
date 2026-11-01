extends Node

# M2-B 收尾 — the method and signal channels: "信号能在 Connections 面板选到 Kotlin 方法"
# (spec §4, M2-B acceptance row, last clause).
#
# What is being measured, and from which engine fact:
#
#   * The panel fills its "Method" tree from `ScriptInstance::get_method_list`
#     (editor/scene/connections_dialog.cpp:401-413), which is `Info3.get_method_list_func`
#     (core/object/script_language_extension.h:913-928). `Object::get_method_list` appends the very same list
#     after ClassDB (core/object/object.cpp:688-692), so a headless run reaches the panel's data path
#     unchanged — that is J-a.
#   * The panel's signal side calls `script_base->get_script_signal_list()` (:1603) → our
#     `_get_script_signal_list`. It is the *only* signal channel a GDExtension language has: Info3's 26
#     callbacks never mention a signal. `Script.get_script_signal_list` is bound directly
#     (core/object/script_language.cpp:180), so J-b reads the raw Array[Dictionary] we produced.
#   * "Compatible methods only" compares the signal's argument list against each method's, using
#     `arguments` and `flags` (connections_dialog.cpp:311-350). J-c reproduces that comparison on the real
#     dicts, which is what makes "选到" a measurement instead of a claim.
#   * `Object::has_signal` (:1488), `Object::connect` (:1604-1606) and `Object::emit_signalp` (:1271-1280) all
#     ask `has_script_signal`, so a declared signal is connectable even though no `SignalData` exists until
#     the first connect creates one. J-c connects, emits and disconnects.
#   * The carry-forward this batch closes: `_enter_tree`/`_exit_tree` are `GDVIRTUAL0`
#     (scene/main/node.h:435-436, called at node.cpp:362 and :427), so the engine asks our instance for those
#     names and until now the table answered "no". J-d asserts they now run, and measures the Inspector's two
#     names with their real arity split (editor/inspector/editor_inspector.cpp:315, :1003, :4470).

var failures := 0
var loader = null
var loader_registered := false

func _ready() -> void:
	print("PHASE1J_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	loader = KotlinFormatLoader.new()
	if loader != null:
		ResourceLoader.add_resource_format_loader(loader)
		loader_registered = true

	var attached_script = KotlinScript.new()
	_check(attached_script != null, "J-a", "KotlinScript.new() produced nothing")
	if attached_script == null:
		_finish()
		return
	_check(attached_script.kotlin_bind_class("Player"), "J-a", "kotlin_bind_class(Player) refused")
	var a = Node2D.new()
	a.set_script(attached_script)
	add_child(a)
	var b = Node2D.new()
	b.set_script(attached_script)
	add_child(b)
	var c = Node2D.new()
	c.set_script(attached_script)
	add_child(c)

	# ---- J-a: the instance method list, i.e. the panel's "Method" tree -------------------
	# Every name asserted here is a name ClassDB does not have on Node2D, so a hit can only be ours.
	var before = _script_probe()
	var methods = a.get_method_list()
	for wanted in ["kotlin_ping", "kotlin_state", "kotlin_bump", "_get_property_warning", "_is_read_only"]:
		var entry = _method(methods, wanted)
		print("PHASE1J_METHOD ", wanted, "=", str(entry))
		_check(entry != null, "J-a", "%s is missing from get_method_list()" % wanted)
		if entry == null:
			continue
		_check(int(entry["flags"]) & METHOD_FLAG_NORMAL != 0, "J-a", "%s is not METHOD_FLAG_NORMAL: %s" % [wanted, str(entry)])
		_check(entry.has("default_args"), "J-a", "%s has no default_args key; MethodInfo::from_dict reads it" % wanted)
	var ping = _method(methods, "kotlin_ping")
	_check(ping != null and ping["args"].size() == 0, "J-a", "kotlin_ping does not declare zero arguments")
	_check(ping != null and int(ping["return"]["type"]) == TYPE_STRING, "J-a",
		"kotlin_ping's return type is not STRING: %s" % str(ping))
	var bump = _method(methods, "kotlin_bump")
	_check(bump != null and bump["args"].size() == 1, "J-a", "kotlin_bump does not publish one argument: %s" % str(bump))
	if bump != null and bump["args"].size() == 1:
		_check(str(bump["args"][0]["name"]) == "amount", "J-a",
			"the argument is named %s, not amount" % str(bump["args"][0]["name"]))
		_check(int(bump["args"][0]["type"]) == TYPE_INT, "J-a", "amount is not INT: %s" % str(bump["args"][0]))
		_check(str(bump["args"][0]["class_name"]) == "", "J-a", "an INT argument carries a class_name: %s" % str(bump["args"][0]))
		_check(int(bump["return"]["type"]) == TYPE_STRING, "J-a", "kotlin_bump does not return STRING: %s" % str(bump))
	# `get_method_argument_count_func` stays null, so the arity the panel reads has to come from this list.
	var warning = _method(methods, "_get_property_warning")
	if warning != null:
		_check(warning["args"].size() == 1 and str(warning["args"][0]["name"]) == "property", "J-a",
			"_get_property_warning does not publish (property): %s" % str(warning))
		_check(warning["args"].size() == 1 and int(warning["args"][0]["type"]) == TYPE_STRING, "J-a",
			"the declaration says String; the published metadata says %s" % str(warning["args"][0]))
	var read_only = _method(methods, "_is_read_only")
	_check(read_only != null and int(read_only["return"]["type"]) == TYPE_BOOL, "J-a",
		"_is_read_only does not return BOOL: %s" % str(read_only))
	_check(_method(methods, "kotlin_absent") == null, "J-a",
		"an undeclared name appeared in the list — the table is not the source")
	var listed = _script_probe()
	print("PHASE1J_LIST_REACHES method_list=", _value(listed, "method_list="),
		" method_free=", _value(listed, "method_free="))
	_check(_delta(before, listed, "method_list=") >= 1.0, "J-a", "get_method_list_func was never reached")
	_check(_value(listed, "method_list=") == _value(listed, "method_free="), "J-a",
		"the engine copied the list but never freed it: %s" % listed)
	# Measured, and it is the contract rather than a defect: `Object::callp` tries the script instance before
	# ClassDB (core/object/object.cpp:882-897), so calling the engine's own bound `get_method_list` reaches us
	# as a call for a name we do not declare. GDScript's instance answers the same probe with "no method".
	# What has to stay true is that it costs exactly one INVALID_METHOD and that the name is attributable.
	_check(_delta(before, listed, "err_invalid_method=") == 1.0, "J-a",
		"listing methods produced %d dispatch errors instead of one: %s" % [_delta(before, listed, "err_invalid_method="), listed])
	_check(_text(listed, " miss_names=").contains("get_method_list:"), "J-a",
		"the miss histogram does not attribute the probe: %s" % _text(listed, " miss_names="))

	# ---- J-b: the Script channel, i.e. the panel's signal side ----------------------------
	_check(attached_script.has_script_signal("kotlin_damaged"), "J-b", "has_script_signal(kotlin_damaged) is false")
	_check(not attached_script.has_script_signal("kotlin_missing"), "J-b",
		"has_script_signal answered true for a name we never declared")
	var signal_list = attached_script.get_script_signal_list()
	print("PHASE1J_SCRIPT_SIGNALS=", str(signal_list))
	_check(signal_list.size() == 1, "J-b", "the script published %d signals: %s" % [signal_list.size(), str(signal_list)])
	if signal_list.size() >= 1:
		var published = signal_list[0]
		for key in ["name", "args", "default_args", "flags", "return"]:
			_check(published.has(key), "J-b", "the signal dict has no %s key; MethodInfo::from_dict reads it" % key)
		_check(str(published["name"]) == "kotlin_damaged", "J-b", "the signal is named %s" % str(published["name"]))
		_check(published["args"].size() == 1 and str(published["args"][0]["name"]) == "amount", "J-b",
			"amount is missing from the published argument list: %s" % str(published))
		_check(published["args"].size() == 1 and int(published["args"][0]["type"]) == TYPE_INT, "J-b",
			"the published argument type is not INT: %s" % str(published))
		_check(int(published["return"]["type"]) == TYPE_NIL, "J-b", "a signal must not claim a return: %s" % str(published))
	# The same table the instance channel publishes in C structs, here as dictionaries.
	var script_methods = attached_script.get_script_method_list()
	print("PHASE1J_SCRIPT_METHOD_COUNT=", script_methods.size(), " NAMES=", _names(script_methods))
	_check(script_methods.size() >= 7, "J-b", "the Script channel published only %d methods" % script_methods.size())
	for wanted in ["kotlin_bump", "_enter_tree", "_exit_tree", "_ready", "_get_property_warning", "_is_read_only"]:
		_check(_method(script_methods, wanted) != null, "J-b", "%s is absent from get_script_method_list()" % wanted)
	var probed = _script_probe()
	print("PHASE1J_CONTAINERS=", probed)
	_check(_value(probed, "signal_appended=") >= 1.0, "J-b", "no signal dictionary reached the engine's Array")
	_check(_value(probed, "script_methods_appended=") >= 7.0, "J-b",
		"the method dictionaries did not all land: %s" % probed)
	_check(_value(probed, "container_fail=") == 0.0, "J-b", "a container construction or append failed: %s" % probed)

	# ---- J-c: connect and emit on the owner ---------------------------------------------
	_check(a.has_signal("kotlin_damaged"), "J-c", "Object::has_signal does not see the script's signal")
	_check(not a.has_signal("kotlin_missing"), "J-c", "has_signal returned true for an undeclared name")
	# Emitting a script signal that was never connected is legal: `emit_signalp` only errors in debug builds
	# when `has_script_signal` says no, and otherwise returns without a slot to call (object.cpp:1271-1280).
	var err_before = c.emit_signal("kotlin_damaged", 1)
	print("PHASE1J_EMIT_UNCONNECTED=", err_before)
	_check(err_before == ERR_UNAVAILABLE, "J-c",
		"an unconnected declared signal returned %s instead of ERR_UNAVAILABLE" % str(err_before))
	_check(c.call("kotlin_state").contains("bumps=0"), "J-c", "the unconnected emit still reached a method")
	_check(a.connect("kotlin_damaged", Callable(b, "kotlin_bump")) == OK, "J-c", "connect() refused the script signal")
	_check(a.is_connected("kotlin_damaged", Callable(b, "kotlin_bump")), "J-c", "is_connected does not see the connection")
	var err_after = a.emit_signal("kotlin_damaged", 7)
	print("PHASE1J_EMIT_CONNECTED=", err_after, " B=", b.call("kotlin_state"))
	_check(err_after == OK, "J-c", "the connected emit returned %s" % str(err_after))
	_check(b.call("kotlin_state").contains("bumps=7"), "J-c",
		"the emit never reached kotlin_bump: %s" % b.call("kotlin_state"))
	_check(a.call("kotlin_state").contains("bumps=0"), "J-c", "the emitter ran its own slot as well")
	# A second emission on the same connection. 4.8 binds no `Object.get_signal`, and
	# `node.kotlin_damaged` is a GDScript-instance behavior — `GDScriptInstance::get` answers a declared
	# signal name with `Signal(owner, name)` (modules/gdscript/gdscript.cpp:1671-1677) — so the
	# property-channel half of that sugar is recorded as a carry-forward rather than asserted here.
	var err_second = a.emit_signal("kotlin_damaged", 3)
	print("PHASE1J_EMIT_SECOND=", err_second, " B=", b.call("kotlin_state"))
	_check(err_second == OK, "J-c", "the second emit returned %s" % str(err_second))
	_check(b.call("kotlin_state").contains("bumps=10"), "J-c",
		"the second emit did not reach the slot: %s" % b.call("kotlin_state"))
	# The panel's own compatibility comparison, run against the published dicts.
	var signals = a.get_signal_list()
	var signal_info = _signal(signals, "kotlin_damaged")
	print("PHASE1J_SIGNAL_LIST=", str(signals))
	_check(signal_info != null, "J-c", "get_signal_list() does not contain kotlin_damaged")
	if signal_info != null and bump != null:
		_check(int(signal_info["flags"]) == METHOD_FLAG_NORMAL, "J-c",
			"a signal published non-normal flags: %s" % str(signal_info))
		var compatible = signal_info["args"].size() == bump["args"].size()
		for i in signal_info["args"].size():
			if i < bump["args"].size() and int(signal_info["args"][i]["type"]) != int(bump["args"][i]["type"]):
				compatible = false
		_check(compatible, "J-c",
			"the panel's filter would drop kotlin_bump for kotlin_damaged: %s vs %s" % [str(signal_info), str(bump)])
	# An arity mismatch is the real error branch: connect to a method that takes nothing and emit one argument.
	# On `c`, whose signal has no other slot, so the counters attribute to this call alone.
	var probe_mismatch = _script_probe()
	c.connect("kotlin_damaged", Callable(b, "kotlin_ping"))
	c.emit_signal("kotlin_damaged", 2)
	var after_mismatch = _script_probe()
	print("PHASE1J_ARITY_MISMATCH=", after_mismatch)
	_check(_delta(probe_mismatch, after_mismatch, "err_too_many=") == 1.0, "J-c",
		"the too-many-arguments branch did not answer for kotlin_ping: %s" % after_mismatch)
	_check(_delta(probe_mismatch, after_mismatch, "table_hits=") == 0.0, "J-c",
		"a wrong-arity call ran the body anyway: %s" % after_mismatch)
	_check(b.call("kotlin_state").contains("bumps=10"), "J-c", "the wrong-arity call still changed state")
	c.disconnect("kotlin_damaged", Callable(b, "kotlin_ping"))
	a.disconnect("kotlin_damaged", Callable(b, "kotlin_bump"))
	_check(not a.is_connected("kotlin_damaged", Callable(b, "kotlin_bump")), "J-c", "disconnect did not remove the slot")

	# ---- J-d: the engine virtuals the carry-forward said were missing --------------------
	var tree_node = Node2D.new()
	tree_node.set_script(attached_script)
	add_child(tree_node)
	var entered = str(tree_node.call("kotlin_state"))
	print("PHASE1J_ENTERED=", entered)
	_check(entered.contains("enter=1"), "J-d", "_enter_tree did not run when the node entered the tree: %s" % entered)
	_check(entered.contains("exit=0"), "J-d", "_exit_tree ran on entry: %s" % entered)
	remove_child(tree_node)
	var exited = str(tree_node.call("kotlin_state"))
	print("PHASE1J_EXITED=", exited)
	_check(exited.contains("enter=1"), "J-d", "removing the node entered it again: %s" % exited)
	_check(exited.contains("exit=1"), "J-d", "_exit_tree did not run on removal: %s" % exited)
	add_child(tree_node)
	remove_child(tree_node)
	var twice = str(tree_node.call("kotlin_state"))
	print("PHASE1J_TWICE=", twice)
	_check(twice.contains("enter=2"), "J-d", "the second tree entry did not reach the same instance: %s" % twice)
	_check(twice.contains("exit=2"), "J-d", "the second tree exit did not reach the same instance: %s" % twice)
	tree_node.free()

	# The Inspector's two names, called the way the Inspector calls them.
	var warned = str(a.callv("_get_property_warning", ["lives"]))
	print("PHASE1J_WARNING=", warned)
	_check(warned.contains("kotlin: lives is managed"), "J-d",
		"_get_property_warning(lives) did not produce the warning: %s" % warned)
	_check(str(a.call("kotlin_state")).contains("last_warn=lives"), "J-d",
		"the warning did not reach the instance: %s" % a.call("kotlin_state"))
	_check(str(a.callv("_get_property_warning", ["speed"])) == "", "J-d", "an unwarned property produced text")
	# editor_inspector.cpp:1003 calls the same name with zero arguments. The declaration keeps GDScript's
	# one-argument shape, so the honest answer is TOO_FEW — measured rather than hidden by a second overload.
	# It has to be a deferred call: a direct `call()` with the wrong arity is a GDScript runtime error and
	# aborts this function, which would cost every assertion after it.
	var probe_zero = _script_probe()
	a.call_deferred("_get_property_warning")
	await get_tree().process_frame
	var after_zero = _script_probe()
	print("PHASE1J_ZERO_ARITY=", after_zero)
	_check(_delta(probe_zero, after_zero, "err_too_few=") == 1.0, "J-d",
		"the zero-argument call did not answer TOO_FEW: %s" % after_zero)
	_check(_delta(probe_zero, after_zero, "table_hits=") == 0.0, "J-d",
		"the zero-argument call ran the body anyway: %s" % after_zero)
	var ro = a.call("_is_read_only")
	print("PHASE1J_READ_ONLY=", str(ro))
	_check(ro == false, "J-d", "_is_read_only is not false: %s" % str(ro))

	# ---- J-e: the histogram the previous batch carried forward ----------------------------
	var final = _script_probe()
	print("PHASE1J_FINAL=", final)
	for closed in ["_enter_tree", "_exit_tree", "_get_property_warning", "_is_read_only"]:
		_check(not _text(final, " miss_names=").contains(closed), "J-e",
			"%s is still reported as a table miss: %s" % [closed, _text(final, " miss_names=")])
	for hit in ["_ready", "_enter_tree", "_exit_tree", "_get_property_warning", "_is_read_only", "kotlin_bump"]:
		_check(_text(final, " hits=").contains(hit + ":"), "J-e",
			"%s never ran through the table: %s" % [hit, _text(final, " hits=")])
	_check(_value(final, "prop_get_fail=") == 0.0, "J-e", "a declared property failed to produce a value: %s" % final)
	_check(_value(final, "err_invalid_argument=") == 0.0, "J-e",
		"a method or signal path reported an invalid argument: %s" % final)

	attached_script = null
	for node in [a, b, c]:
		remove_child(node)
		node.free()
	await get_tree().process_frame
	await get_tree().process_frame
	var after = _script_probe()
	print("PHASE1J_AFTER_FREE=", after)
	_check(_value(after, "instances_alive=") == 0.0, "J-e", "the registry still lists instances: %s" % after)
	_check(_value(after, "script_refs_held=") == 0.0, "J-e", "an instance still claims a script reference: %s" % after)
	_check(_value(after, "container_fail=") == 0.0, "J-e", "a container leaked a failure once the nodes were gone: %s" % after)
	_check(_value(after, "pending_release=") == 0.0, "J-e", "a deferred reference never drained: %s" % after)
	_check(_value(after, "base_script_gone=") == 0.0, "J-e",
		"the registration-time probe was destroyed by refcounting: %s" % after)

	_finish()

# --- helpers ----------------------------------------------------------------------------

func _script_probe() -> String:
	var probe = KotlinScript.new()
	return str(probe.probe_state())

func _method(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

func _signal(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

func _names(list: Array) -> String:
	var out := ""
	for entry in list:
		out += str(entry["name"]) + ","
	return out

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	return float(state.substr(index + key.length()).split(" ")[0])

func _delta(before: String, after: String, key: String) -> float:
	return _value(after, key) - _value(before, key)

func _text(state: String, key: String) -> String:
	var index := state.find(key)
	if index < 0:
		return ""
	return state.substr(index + key.length()).split(" ")[0]

func _finish() -> void:
	if loader != null and loader_registered:
		ResourceLoader.remove_resource_format_loader(loader)
		loader_registered = false
	print("PHASE1J_RESULT failures=", failures)
	if failures == 0:
		print("PHASE1J_OK")
	get_tree().quit(1 if failures > 0 else 0)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("PHASE1J_FAIL ", case, ": ", detail)

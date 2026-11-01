extends Node

# M2-B — script-instance properties: the value channel, the Inspector's data model, and the scene
# round-trip.
#
# What is being measured (spec §4 M2-B acceptance row: "Inspector 显示 @Export var speed: Float；
# 改值→保存→重开场景，值正确恢复"):
#
#   * `GDExtensionScriptInstanceInfo3` now carries `set_func`/`get_func`/`get_property_list_func`/
#     `free_property_list_func`/`get_property_type_func`/`validate_property_func`/
#     `property_can_revert_func`/`property_get_revert_func`.
#   * A script outranks ClassDB in `Object::set`/`Object::get` (core/object/object.cpp:203-209 and
#     :273-279), so the negative answer is load-bearing: I-d asserts `position` still moves the node.
#   * "Exported" is a usage bit over the list we return: `SceneState::pack` keeps the entries with
#     `PROPERTY_USAGE_STORAGE` and reads them through `Object::get`
#     (scene/resources/packed_scene.cpp:942-963), so I-f saves a scene and reads the text.
#   * Reload order matters the other way: `Object::get_property_list` pushes `script` *before* appending
#     the script instance's properties (object.cpp:601-605), so the script is attached before `speed` is
#     set. I-a asserts that ordering in the list, I-g reads values a hand-written `.tscn` set.
#   * The return slot of a property getter is the *uninitialised* `Variant ret` of `Object::get`
#     (variant.h:879 — `Variant() {}` leaves `type` unset), so every failure path writes nothing and every
#     success path constructs. The same rule now covers `call_func`'s void and error paths, which is what
#     I-h's `_ready` check exercises.

const KT_PATH := "res://scripts/player.kt"
const DISK_SCENE := "res://scene/phase1i_player.tscn"
const SAVED_PATH := "user://phase1i_saved.tscn"

var failures := 0
var loader = null
var loader_registered := false

func _ready() -> void:
	print("PHASE1I_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	loader = KotlinFormatLoader.new()
	if loader != null:
		ResourceLoader.add_resource_format_loader(loader)
		loader_registered = true

	var attached_script = KotlinScript.new()
	_check(attached_script != null, "I-a", "KotlinScript.new() produced nothing")
	if attached_script == null:
		_finish()
		return
	_check(attached_script.kotlin_bind_class("Player"), "I-a", "kotlin_bind_class(Player) refused")
	var a = Node2D.new()
	a.set_script(attached_script)
	add_child(a)
	var b = Node2D.new()
	b.set_script(attached_script)
	add_child(b)

	# ---- I-a: the property list the Inspector reads --------------------------------------
	var speed = _prop(a, "speed")
	print("PHASE1I_PROP_SPEED=", str(speed))
	_check(speed != null, "I-a", "get_property_list() has no speed entry")
	if speed != null:
		_check(int(speed["type"]) == TYPE_FLOAT, "I-a", "speed is not FLOAT: %s" % str(speed))
		_check(int(speed["hint"]) == PROPERTY_HINT_RANGE, "I-a", "speed has no RANGE hint: %s" % str(speed))
		_check(str(speed["hint_string"]) == "0.0,20.0,0.1", "I-a",
			"speed range text is %s, not 0.0,20.0,0.1" % str(speed["hint_string"]))
		_check(int(speed["usage"]) & PROPERTY_USAGE_STORAGE != 0, "I-a", "speed would not be saved: %s" % str(speed))
		_check(int(speed["usage"]) & PROPERTY_USAGE_EDITOR != 0, "I-a", "speed would not be edited: %s" % str(speed))
		_check(str(speed["class_name"]) == "", "I-a", "speed carries a class_name: %s" % str(speed))
	var lives = _prop(a, "lives")
	print("PHASE1I_PROP_LIVES=", str(lives))
	_check(lives != null and int(lives["type"]) == TYPE_INT, "I-a", "lives is missing or not INT: %s" % str(lives))
	_check(lives != null and int(lives["usage"]) & PROPERTY_USAGE_STORAGE != 0, "I-a",
		"lives would not be saved: %s" % str(lives))
	# The order the reload path depends on: script first, then the script's own properties.
	var script_index = _index(a, "script")
	var speed_index = _index(a, "speed")
	print("PHASE1I_ORDER script=", script_index, " speed=", speed_index)
	_check(script_index >= 0 and speed_index > script_index, "I-a",
		"speed precedes script in the list (%d vs %d): setting it during instantiate would hit no instance" % [script_index, speed_index])

	# ---- I-b: set/get round trip, per instance -------------------------------------------
	_check(a.get("speed") == 1.0, "I-b", "a fresh instance does not start at the declared default: %s" % str(a.get("speed")))
	_check(a.get("lives") == 3, "I-b", "lives does not start at 3: %s" % str(a.get("lives")))
	a.set("speed", 8.5)
	b.set("lives", 7)
	_check(a.get("speed") == 8.5, "I-b", "speed did not hold 8.5: %s" % str(a.get("speed")))
	_check(b.get("lives") == 7, "I-b", "lives did not hold 7: %s" % str(b.get("lives")))
	_check(b.get("speed") == 1.0, "I-b", "the second instance inherited the first one's speed: %s" % str(b.get("speed")))
	_check(a.get("lives") == 3, "I-b", "the first instance inherited the second one's lives: %s" % str(a.get("lives")))
	# The subscript channel, i.e. the one the Inspector and `Dictionary`-style access both use.
	a["speed"] = 11.0
	_check(a["speed"] == 11.0, "I-b", "the subscript channel does not reach the script property: %s" % str(a["speed"]))
	# and the Kotlin field itself, read through a method rather than the property path
	var state_a: String = a.call("kotlin_state")
	print("PHASE1I_STATE_A=", state_a)
	_check(state_a.contains("speed=11.0"), "I-b", "the property write never reached the Kotlin field: %s" % state_a)
	_check(_text(_script_probe(), "props=").contains("speed"), "I-b",
		"the binding did not record that a declared property was consumed")

	# ---- I-c: a wrong-typed write is refused, not coerced ---------------------------------
	# `Object::set` hands the caller's Variant to the script instance untouched (object.cpp:203-209), so
	# this is where a coercion decision would have to be made. It is not made yet — see the report.
	var probe_c = _script_probe()
	var state_before = a.call("kotlin_state")
	a.set("speed", "fast")
	var probe_d = _script_probe()
	print("PHASE1I_BAD_SET=", probe_d)
	_check(_delta(probe_c, probe_d, "prop_set_fail=") == 1.0, "I-c", "a String for a FLOAT was not refused: %s" % probe_d)
	_check(_delta(probe_c, probe_d, "prop_set_ok=") == 0.0, "I-c", "a refused write still counted as a success")
	_check(a.get("speed") == 11.0, "I-c", "the refused write moved the value: %s" % str(a.get("speed")))
	_check(a.call("kotlin_state") == state_before, "I-c", "the refused write reached the Kotlin object")
	# Lossless INT -> FLOAT is allowed; invalid strings and precision loss remain rejected.
	var probe_e = probe_d
	a.set("speed", 5)
	var probe_f = _script_probe()
	print("PHASE1I_INT_FOR_FLOAT=", probe_f)
	_check(_delta(probe_e, probe_f, "prop_set_fail=") == 0.0, "I-c", "lossless INT for FLOAT was refused")
	_check(_delta(probe_e, probe_f, "prop_set_ok=") == 1.0, "I-c", "INT for FLOAT did not produce a success")
	_check(a.get("speed") == 5.0 and typeof(a.get("speed")) == TYPE_FLOAT, "I-c", "INT was not converted to FLOAT")
	a.set("speed", 9007199254740993)
	_check(a.get("speed") == 5.0, "I-c", "precision-losing INT write changed the value")
	a.set("speed", INF)
	_check(a.get("speed") == 5.0, "I-c", "infinite FLOAT write changed the value")
	a.set("speed", NAN)
	_check(a.get("speed") == 5.0, "I-c", "NaN FLOAT write changed the value")

	# ---- I-d: undeclared names fall through to ClassDB ------------------------------------
	var probe_g = _script_probe()
	a.set("position", Vector2(300, 40))
	var probe_h = _script_probe()
	print("PHASE1I_POSITION=", str(a.position), " ", probe_h)
	_check(a.position == Vector2(300, 40), "I-d", "a script property shadowed Node2D.position")
	_check(a.get("position") == Vector2(300, 40), "I-d", "the native getter stopped answering position")
	_check(_delta(probe_g, probe_h, "prop_set_fail=") == 0.0, "I-d",
		"falling through to ClassDB was reported as a rejected property")
	_check(_delta(probe_g, probe_h, "prop_miss=") >= 1.0, "I-d", "position never reached our set callback")
	_check(a.property_can_revert("kotlin_not_a_property") == false, "I-d",
		"an undeclared name is revertible — can_revert is answering for the wrong table")
	# `validate_property` runs over the native entries (see I-h), and the contract we chose is to observe and
	# not mutate, because the struct the engine hands us is stack storage whose `name` and `hint_string` point
	# at its own locals (core/object/script_language_extension.h:859-866). If we had written anything into it,
	# the native entry would come back damaged.
	# The reference is not a hardcoded guess: `Node2D` registers `position` as
	# `PROPERTY_HINT_RANGE, "-99999,99999,or_less,or_greater,hide_control,suffix:px"`
	# (scene/2d/node_2d.cpp:504), and a first attempt that expected HINT_NONE failed on that string. So this
	# compares our node's entry to the same name on a node with *no* script instance attached — the engine's
	# own answer, which our validator may not move.
	var raw := Node2D.new()
	var expected_entry = _prop(raw, "position")
	var position_entry = _prop(a, "position")
	raw.free()
	print("PHASE1I_POSITION_ENTRY=", str(position_entry), " REFERENCE=", str(expected_entry))
	_check(position_entry != null and expected_entry != null, "I-d",
		"position is missing from one of the two property lists")
	for key in ["name", "class_name", "type", "hint", "hint_string", "usage"]:
		if position_entry != null and expected_entry != null:
			_check(str(position_entry[key]) == str(expected_entry[key]), "I-d",
				"validate_property changed the native %s: %s vs %s" % [key,
					str(position_entry[key]), str(expected_entry[key])])

	# ---- I-e: the revert button's two calls ----------------------------------------------
	# ClassDB-bound on Object (object.cpp:1915-1916), so a plain scene run reaches the script instance.
	a.set("speed", 17.25)
	_check(a.property_can_revert("speed"), "I-e", "speed has no revert answer")
	var revert = a.property_get_revert("speed")
	print("PHASE1I_REVERT_SPEED=", str(revert), " current=", str(a.get("speed")))
	_check(revert == 1.0, "I-e", "speed reverts to %s instead of the declared default" % str(revert))
	_check(a.property_can_revert("lives"), "I-e", "lives has no revert answer")
	_check(a.property_get_revert("lives") == 3, "I-e", "lives reverts to %s" % str(a.property_get_revert("lives")))
	var probe_i = _script_probe()
	a.set("lives", 9)
	_check(a.property_get_revert("lives") == 3, "I-e", "the revert value followed the live value")
	# `position` is left as a print, not an assertion: whether the *native* revert answer exists depends on
	# Node2D overriding `_property_can_revert` (core/object/object.cpp:652-665 falls through to
	# `_property_can_revertv`, which only classes that override it can answer through). What matters here is
	# that our negative answer does not stop the engine from asking the next owner of that name.
	print("PHASE1I_NATIVE_REVERT_POSITION=", str(a.property_can_revert("position")),
		" ", str(a.property_get_revert("position")))
	# Exactly two reaches in this window: `lives`, then `position`. `Object::property_get_revert` is
	# ClassDB-bound (object.cpp:1916) and GDScript reaches a bound method through `Object::callp`, which asks
	# the script instance first (object.cpp:883) — so every call here lands in `miss_names` *and* in the
	# revert counter, and the counter is the one that proves the property callback ran.
	_check(_delta(probe_i, _script_probe(), "get_revert=") == 2.0, "I-e",
		"the revert getters in this window were not exactly two: %s" % _script_probe())

	# ---- I-f: save the scene, read the text, reload it ------------------------------------
	var disk_script = ResourceLoader.load(KT_PATH)
	_check(disk_script != null and disk_script.get_class() == "KotlinScript", "I-f",
		"the .kt did not load as a Script resource: %s" % str(disk_script))
	if disk_script != null:
		var holder = Node2D.new()
		holder.name = "Player"
		holder.set_script(disk_script)
		holder.set("speed", 12.5)
		holder.set("lives", 7)
		var packed = PackedScene.new()
		var pack_error = packed.pack(holder)
		_check(pack_error == OK, "I-f", "PackedScene.pack() failed: %s" % error_string(pack_error))
		var save_error = ResourceSaver.save(packed, SAVED_PATH)
		_check(save_error == OK, "I-f", "ResourceSaver.save() failed: %s" % error_string(save_error))
		var file = FileAccess.open(SAVED_PATH, FileAccess.READ)
		var text := ""
		if file != null:
			text = file.get_as_text()
			file.close()
		print("PHASE1I_SAVED_TEXT<<<")
		print(text)
		print("PHASE1I_SAVED_TEXT>>>")
		_check(text.contains("speed = 12.5"), "I-f", "the saved scene has no speed value: %s" % text)
		_check(text.contains("lives = 7"), "I-f", "the saved scene has no lives value: %s" % text)
		_check(text.contains(KT_PATH), "I-f", "the saved scene does not reference the .kt: %s" % text)
		# The instance the pack read from still agrees with what the text now carries.
		_check(holder.call("kotlin_state").contains("speed=12.5"), "I-f", "the packed node lost its own value")
		holder.free()

		var reloaded = load(SAVED_PATH)
		_check(reloaded != null, "I-f", "the saved scene would not load back")
		if reloaded != null:
			var restored = reloaded.instantiate()
			add_child(restored)
			print("PHASE1I_RESTORED=", str(restored.get("speed")), " ", str(restored.get("lives")),
				" ", str(restored.call("kotlin_state")))
			_check(restored.get("speed") == 12.5, "I-f",
				"the reloaded scene reads speed=%s, not 12.5" % str(restored.get("speed")))
			_check(restored.get("lives") == 7, "I-f",
				"the reloaded scene reads lives=%s, not 7" % str(restored.get("lives")))
			_check(str(restored.call("kotlin_state")).contains("speed=12.5"), "I-f",
				"the engine value came back but the Kotlin field did not")
			restored.free()

	# ---- I-g: a hand-written scene on disk ----------------------------------------------
	# The load direction without our own save in the middle: `phase1i_player.tscn` is text written by
	# hand, so this is what the editor would write for a user who dragged the slider and saved.
	var disk_scene = load(DISK_SCENE)
	_check(disk_scene != null, "I-g", "the hand-written scene would not load: %s" % str(disk_scene))
	if disk_scene != null:
		var node = disk_scene.instantiate()
		add_child(node)
		print("PHASE1I_DISK=", str(node.get("speed")), " ", str(node.get("lives")), " ", str(node.call("kotlin_state")))
		_check(node.get("speed") == 4.25, "I-g", "the text scene set speed to %s" % str(node.get("speed")))
		_check(node.get("lives") == 11, "I-g", "the text scene set lives to %s" % str(node.get("lives")))
		_check(str(node.call("kotlin_state")).contains("speed=4.25"), "I-g",
			"the text value did not reach the Kotlin field: %s" % str(node.call("kotlin_state")))
		_check(str(node.call("kotlin_state")).contains("tag=player-ready"), "I-g",
			"the scripted node did not run its own _ready on entry: %s" % str(node.call("kotlin_state")))
		node.free()

	# ---- I-h: counters, the void/error return slot, and a clean end ----------------------
	# `_ready` is the void script method; its return slot used to be left uninitialised for the engine to
	# move-construct. Calling it by name goes through `call_func` -> `returnVoid()`, so a non-crashing null
	# here is the measurement of that fix.
	var ready_before = int((a.call("kotlin_state") as String).split(" ")[2].split("=")[1])
	var called = a.call("_ready")
	print("PHASE1I_VOID_CALL=", str(called))
	_check(called == null, "I-h", "a void script method returned %s instead of nothing" % str(called))
	_check(int((a.call("kotlin_state") as String).split(" ")[2].split("=")[1]) == ready_before + 1, "I-h",
		"the void call did not run the body")

	var final = _script_probe()
	print("PHASE1I_FINAL=", final)
	_check(_value(final, "prop_list=") > 0.0, "I-h", "the engine never asked for our property list")
	_check(_value(final, "prop_free=") == _value(final, "prop_list="), "I-h",
		"list reaches are not matched by free callbacks: %s" % final)
	_check(_value(final, "prop_get_ok=") >= 6.0, "I-h", "too few successful property reads: %s" % final)
	_check(_value(final, "prop_set_ok=") >= 8.0, "I-h", "too few successful property writes: %s" % final)
	_check(_value(final, "prop_get_fail=") == 0.0, "I-h", "a declared property failed to produce a value: %s" % final)
	_check(_value(final, "prop_type=") >= 0.0, "I-h", "the property-type counter is missing from the report")
	# `get_property_type` is wired (the Info3 slot is a real callback) but has zero reaches in a headless game
	# run: the only entry point into it is `Object::get_static_property_type`
	# (core/object/object.cpp:2089-2101), and that method is not script-bound at all — `extension_api.json`
	# has no `Object.get_static_property_type` — so the caller is the editor's property-list builder. That
	# measurement belongs to the Inspector pass, not to this driver.
	print("PHASE1I_GET_PROPERTY_TYPE_REACHES=", _value(final, "prop_type="))
	_check(_value(final, "can_revert=") > 0.0, "I-h", "property_can_revert was never reached")
	# Measured, and it overturns the assumption this batch started with: `validate_property` is NOT an
	# editor-only callback. Every `Object::get_property_list()` walks the owner's class chain through
	# `Object::_get_property_list_inner` → `_get_property_list_from_classdb(..., this)`
	# (core/object/object.cpp:2069-2072) and validates each native entry with the object as validator
	# (core/object/class_db.cpp:1385), which then reaches the script instance last (object.cpp:646-649).
	_check(_value(final, "prop_validate=") > 0.0, "I-h",
		"validate_property never fired even for the native properties: %s" % final)
	# This line used to carry the forward the next batch closed: the engine asked our instances for
	# `_enter_tree`/`_exit_tree` by name, the table answered "no", and a Kotlin `_enter_tree()` would have
	# been dropped. They are real method-table entries now, measured by phase1j.gd (J-d), so the histogram
	# printed here must no longer list them as misses.
	print("PHASE1I_VALIDATE_REACHES=", _value(final, "prop_validate="),
		" MISSES=", _text(final, "miss_names="))
	for closed in ["_enter_tree", "_exit_tree"]:
		_check(not _text(final, " miss_names=").contains(closed), "I-h",
			"%s is still reported as a table miss: %s" % [closed, _text(final, "miss_names=")])
	_check(_text(final, "props=").contains("lives"), "I-h", "the per-name property histogram is empty: %s" % final)
	_check(_value(final, "err_invalid_argument=") == 0.0, "I-h",
		"a property path reported a method argument error: %s" % final)

	attached_script = null
	disk_script = null
	remove_child(b)
	b.free()
	remove_child(a)
	a.free()
	await get_tree().process_frame
	await get_tree().process_frame
	var after = _script_probe()
	print("PHASE1I_AFTER_FREE=", after)
	_check(_value(after, "instances_alive=") == 0.0, "I-h", "the registry still lists instances: %s" % after)
	_check(_value(after, "script_refs_held=") == 0.0, "I-h", "an instance still claims a script reference: %s" % after)
	_check(_value(after, "pending_release=") == 0.0, "I-h", "a deferred reference never drained: %s" % after)
	_check(_value(after, "ref_take_fail=") == 0.0, "I-h", "a reference call was refused")
	_check(_value(after, "ref_bind_fail=") == 0.0, "I-h", "the RefCounted method binds are unresolved")
	_check(_value(after, "base_script_gone=") == 0.0, "I-h",
		"the registration-time probe was destroyed by refcounting: %s" % after)

	_finish()

# --- helpers ----------------------------------------------------------------------------

func _script_probe() -> String:
	var probe = KotlinScript.new()
	return str(probe.probe_state())

func _prop(node, name: String) -> Variant:
	for entry in node.get_property_list():
		if str(entry["name"]) == name:
			return entry
	return null

func _index(node, name: String) -> int:
	var list = node.get_property_list()
	for i in list.size():
		if str(list[i]["name"]) == name:
			return i
	return -1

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
	print("PHASE1I_RESULT failures=", failures)
	if failures == 0:
		print("PHASE1I_OK")
	get_tree().quit(1 if failures > 0 else 0)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("PHASE1I_FAIL ", case, ": ", detail)

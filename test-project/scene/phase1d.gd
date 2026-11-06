extends Node

# M2 spike 2 acceptance driver — the §6.4 bypass experiment plus instance_create/notification.
#
# The script object is produced by `KotlinScript.new()` (a GDExtension class whose parent is
# `ScriptExtension`) and attached with `Node.set_script()`. Nothing here goes through ResourceLoader,
# so a green run proves the missing ResourceFormatLoaderExtension only blocks "load a .kt from disk",
# not M2-A itself.
#
# The engine-side evidence is the same shape as spike 1: the counters below can only move if the engine
# called into Kotlin, and `kotlin_ping` returning "pong" proves the value crossed back out.

var failures := 0

func _ready() -> void:
	print("PHASE1D_BEGIN godot=", Engine.get_version_info().get("string", "?"))

	# S2-a: class surface
	_check(ClassDB.class_exists("KotlinScript"), "S2-a", "KotlinScript not registered")
	if not ClassDB.class_exists("KotlinScript"):
		_finish()
		return
	print("PHASE1D_PARENT=", ClassDB.get_parent_class("KotlinScript"))
	_check(ClassDB.get_parent_class("KotlinScript") == "ScriptExtension", "S2-a", "wrong parent class")
	_check(ClassDB.is_parent_class("KotlinScript", "Script"), "S2-a", "not a Script")

	# S2-b: the script object answers through ScriptExtension virtuals forwarded by the engine
	var script = KotlinScript.new()
	_check(script != null and is_instance_valid(script), "S2-b", "KotlinScript.new() produced nothing")
	if script == null:
		_finish()
		return
	# An in-memory script has no path, so the class has to be named. Without this the object carries no
	# table and `instance_create` refuses it — the old default of "whatever the registry happens to list
	# first" is gone, because it mounted the wrong class's methods onto a node and still read as a pass.
	_check(script.kotlin_bind_class("Player"), "S2-b", "kotlin_bind_class(Player) refused: Player is not in the generated registry")
	print("PHASE1D_CLASS=", script.get_class())
	var can: bool = script.can_instantiate()
	print("PHASE1D_CAN_INSTANTIATE=", can)
	_check(can, "S2-b", "Script.can_instantiate() did not reach our _can_instantiate")
	var base: StringName = script.get_instance_base_type()
	print("PHASE1D_BASE_TYPE=", base)
	_check(base == &"Node2D", "S2-b", "_get_instance_base_type returned the wrong StringName")
	var src: String = script.get_source_code()
	print("PHASE1D_SOURCE_CODE_LEN=", src.length())
	# P3-3: a bound script serves the `.kt` its table was generated from (the editor shows the author's text), and the
	# answer is the file itself, byte for byte — not a reconstruction.
	_check(script.has_source_code() and src == FileAccess.get_file_as_string("res://scripts/player.kt"), "S2-b",
		"the bound script's source is not res://scripts/player.kt (has=%s len=%d)" % [script.has_source_code(), src.length()])

	var state0: String = script.probe_state()
	print("PHASE1D_STATE_BEFORE=", state0)
	_check(_counter(state0, "instance_create=") == 0.0, "S2-b", "instance_create fired before set_script")

	# S2-c: attach before entering the tree, so NOTIFICATION_READY reaches the script instance
	var node = Node2D.new()
	node.set_script(script)
	_check(node.get_script() == script, "S2-c", "Node.get_script() did not keep the Kotlin script")
	add_child(node)

	var state1: String = script.probe_state()
	print("PHASE1D_STATE_ATTACHED=", state1)
	_check(_counter(state1, "instance_create=") == 1.0, "S2-c", "engine never ran _instance_create")
	_check(_counter(state1, "instance_create_fail=") == 0.0, "S2-c", "script_instance_create3 failed")
	_check(_counter(state1, "ready=") == 1.0, "S2-c", "NOTIFICATION_READY(13) never reached Kotlin")
	_check(_counter(state1, "notification=") >= 1.0, "S2-c", "no notification reached the script instance")
	print("PHASE1D_LAST_NOTIFICATION=", _counter(state1, "last_notification="))
	_check(_counter(state1, "null_instance=") == 0.0, "S2-c", "a callback arrived with freed instance data")

	# S2-d: method dispatch through the script instance
	var known: bool = node.has_method("kotlin_ping")
	print("PHASE1D_HAS_METHOD=", known)
	_check(known, "S2-d", "Object.has_method() did not consult has_method_func")
	var pong = node.call("kotlin_ping")
	print("PHASE1D_PONG=", pong)
	_check(pong == "pong", "S2-d", "call_func did not return the Kotlin value")
	_check(_hits(script.probe_state())["kotlin_ping"] == 1.0, "S2-d", "kotlin_ping never ran in Kotlin")

	# S2-e: to_string_func and detach; free_func must run when the script is removed
	var text: String = str(node)
	print("PHASE1D_TOSTRING=", text)
	# P5-146 — a script without `_to_string` answers "not handled", so the engine prints its own `<Class#id>`, as for a
	# GDScript or C# script (before P5-146 this binding answered `KotlinScriptInstance#id` itself).
	# (A Node prints `name:<Class#id>`, Node::to_string, scene/main/node.cpp.)
	_check(text.contains("<%s#%d>" % [node.get_class(), node.get_instance_id()]), "S2-e", "to_string did not fall back to the engine's form: %s" % text)
	_check(_counter(script.probe_state(), "to_string=") >= 1.0, "S2-e", "Object.to_string() skipped the instance")

	node.set_script(null)
	var state2: String = script.probe_state()
	print("PHASE1D_STATE_DETACHED=", state2)
	_check(_counter(state2, "instance_free=") == 1.0, "S2-e", "free_func did not run on set_script(null)")
	node.free()
	_check(not is_instance_valid(node), "S2-e", "node survived free()")

	# S2-f: a second attach after detach must work, i.e. the callback table is reusable
	node = Node2D.new()
	node.set_script(script)
	add_child(node)
	var state3: String = script.probe_state()
	print("PHASE1D_STATE_SECOND=", state3)
	_check(_counter(state3, "instance_create=") == 2.0, "S2-f", "second instance_create did not fire")
	_check(_counter(state3, "ready=") == 2.0, "S2-f", "second NOTIFICATION_READY never reached Kotlin")
	_check(_counter(state3, "instance_create_fail=") == 0.0, "S2-f", "instance creation failed")
	node.set_script(null)
	node.free()

	# S2-g: the refcount hooks only fire for a RefCounted owner (RefCounted::unreference is the only
	# caller — core/object/ref_counted.cpp:96-101), which is why the Node2D above never triggered them.
	# The script is Enemy, not Player: `_instance_create` enforces the declared base, so a `: Node2D()`
	# class refuses an owner that is not one and only a `: GodotScript()` class (base "Object") attaches here.
	var boxed_script := KotlinScript.new()
	_check(boxed_script.kotlin_bind_class("Enemy"), "S2-g", "kotlin_bind_class(Enemy) refused")
	var boxed = RefCounted.new()
	boxed.set_script(boxed_script)
	var state4: String = script.probe_state()
	_check(_counter(state4, "instance_create=") == 3.0, "S2-g", "RefCounted owner did not get a script instance")
	boxed = null
	var state5: String = script.probe_state()
	print("PHASE1D_STATE_BOXED=", state5)
	_check(_counter(state5, "ref_dec=") >= 1.0, "S2-g", "refcount_decremented_func never fired")
	_check(_counter(state5, "instance_free=") == 3.0, "S2-g", "the RefCounted-owned instance leaked")

	var final_state: String = script.probe_state()
	print("PHASE1D_STATE_FINAL=", final_state)
	_check(_counter(final_state, "null_instance=") == 0.0, "S2-h", "instance data outlived its owner")
	_check(_counter(final_state, "instance_create_fail=") == 0.0, "S2-h", "instance creation failed")
	_check(_counter(final_state, "created=") >= 1.0, "S2-h", "KotlinScript class was never instantiated")

	# S2-i: the `Ref<Script>` return slot. `_instance_create` hands back a raw pointer, but
	# `get_base_script()` returns a live C++ `Ref`, which only `ref_set_object` can fill
	# (gdextension_interface.h:2673-2681). This is the shape every script-inheritance language needs, and
	# the one ABI claim §3bis carried as "landed, unverified".
	var base_script: Script = script.get_base_script()
	print("PHASE1D_BASE_SCRIPT=", base_script, " id=", base_script.get_instance_id() if base_script != null else -1)
	_check(base_script != null and is_instance_valid(base_script), "S2-i", "get_base_script() did not receive the Kotlin Ref")
	if base_script != null:
		print("PHASE1D_BASE_CLASS=", base_script.get_class())
		_check(base_script.get_class() == "KotlinScript", "S2-i", "the Ref slot held the wrong object type")
		_check(base_script != script, "S2-i", "self reference: walking base scripts would loop forever")
		_check(base_script.get_base_script() == null, "S2-i", "the base-script chain did not terminate")
		# A method call proves the pointer is a live, fully initialised Kotlin-owned object, not a hole.
		var base_state: String = base_script.probe_state()
		print("PHASE1D_BASE_PROBE_LEN=", base_state.length())
		_check(base_state.contains("created="), "S2-i", "Ref target does not behave like a KotlinScript")
	var state6: String = script.probe_state()
	print("PHASE1D_STATE_REF=", state6)
	_check(_counter(state6, "base_calls=") >= 2.0, "S2-i", "_get_base_script never ran in Kotlin")
	_check(_counter(state6, "base_sets=") == 1.0, "S2-i", "ref_set_object did not fill exactly one slot: %s" % state6)
	base_script = null

	# The probe object is destroyed at SCENE deinitialize, so its class counters have to close out.
	_check(_counter(state6, "base_live=") == 1.0, "S2-i", "the base script probe was already gone")
	print("PHASE1D_LANG_VIRTUAL=", _counter(state6, "lang_virtual="))
	script = null
	_finish()

func _finish() -> void:
	print("PHASE1D_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("PHASE1D_FAIL ", case, ": ", detail)

# `probe_state` is "created=1 freed=0 ..."; pull the integer out of one key.
func _counter(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	return float(rest.split(" ")[0])

# `probe_state` carries "hits=_ready:2,kotlin_state:2" — the per-name dispatch histogram. The leading
# space keeps the search off "table_hits=".
func _hits(state: String) -> Dictionary:
	var index := state.find(" hits=")
	if index < 0:
		return {}
	var names := state.substr(index + 6).split(" ")[0]
	var out := {}
	if names.is_empty():
		return out
	for entry in names.split(","):
		var parts: PackedStringArray = entry.split(":")
		if parts.size() == 2:
			out[parts[0]] = float(parts[1])
	return out

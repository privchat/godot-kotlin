extends Node

# M2 spike 4 acceptance driver — the Kotlin half of the second-level bypass (spec §8 6.4).
#
# phase1f proved the engine accepts a script-supplied `ResourceFormatLoader` and turns `res://scripts/
# player.kt` into a path-addressable `Script` resource. This driver runs the same route against the
# Kotlin class (`KotlinFormatLoader : ResourceFormatLoader`), where every answer comes out of our own
# `get_virtual_func` table and the objects cross the boundary through the procs 4.8 actually exports:
#  * `_recognize_path`/`_get_resource_type`/`_load` read a Godot `String` argument (the binding's first
#    string *reader* — `string_to_utf8_chars`),
#  * `_load` writes an OBJECT into the engine's live Variant return slot,
#  * `_handles_type` compares a `StringName` argument,
#  * the returned script still gets the engine's NOTIFICATION_READY and per-instance state.
#
# It also measures the two things this route cannot do, so the gap is a number rather than a worry:
# `_get_recognized_extensions` stays unanswered (no PackedStringArray writer proc in 4.8) and `_exists`
# is left to the engine's `FileAccess::exists` default.

const KT_PATH := "res://scripts/player.kt"

var failures := 0
var loader = null

func _ready() -> void:
	print("PHASE1G_BEGIN godot=", Engine.get_version_info().get("string", "?"))

	# G-a: the class exists, is instantiable, and its own probe reads the Kotlin-side counters.
	loader = KotlinFormatLoader.new()
	_check(loader != null and is_instance_valid(loader), "G-a", "KotlinFormatLoader.new() produced nothing")
	if loader == null:
		_finish()
		return
	_check(loader.get_class() == "KotlinFormatLoader", "G-a", "wrong class: %s" % loader.get_class())
	_check(loader.is_class("ResourceFormatLoader"), "G-a", "the class is not a ResourceFormatLoader")
	_check(loader.is_class("RefCounted"), "G-a", "the class is not refcounted, so ResourceLoader cannot own it")
	var state0: String = loader.probe_state()
	print("PHASE1G_STATE_ZERO=", state0)
	_check(_value(state0, "created=") == 1.0, "G-a", "_create_instance_func did not run once: %s" % state0)

	# G-b: register it with the engine's loader list and read the same path back as a Script resource.
	# P5-165 — `_get_recognized_extensions` is answered now (it was left unanswered at first, and that kept every `.kt`
	# out of the editor's filesystem), so `kt` must appear in the recognized list for the Script hint.
	ResourceLoader.add_resource_format_loader(loader)
	var recognized = ResourceLoader.get_recognized_extensions_for_type("Script")
	print("PHASE1G_RECOGNIZED=", ",".join(recognized))
	_check(recognized.has("kt"), "G-b", "_get_recognized_extensions did not list kt: %s" % ",".join(recognized))
	_check(ResourceLoader.exists(KT_PATH), "G-b", "exists() false with the Kotlin loader registered (FileAccess fallback did not serve it)")
	print("PHASE1G_TYPE=", str(ResourceLoader.get_resource_type(KT_PATH)))
	_check(ResourceLoader.get_resource_type(KT_PATH) == "KotlinScript", "G-b", "_get_resource_type did not answer KotlinScript (P1-8: the concrete type, as GDScript reports GDScript)")

	var script = ResourceLoader.load(KT_PATH)
	print("PHASE1G_LOADED=", str(script))
	_check(script != null and is_instance_valid(script), "G-b", "_load returned nothing the engine could adopt")
	if script == null:
		_finish()
		return
	_check(script.get_class() == "KotlinScript", "G-b", "loaded object is %s" % script.get_class())
	var state1: String = loader.probe_state()
	print("PHASE1G_STATE_LOADED=", state1)
	_check(_value(state1, "load=") >= 1.0, "G-b", "_load was never called: %s" % state1)
	_check(_value(state1, "load_scripts=") == 1.0, "G-b", "_load did not hand back an object: %s" % state1)
	_check(_value(state1, "load_fails=") == 0.0, "G-b", "_load reported a failure: %s" % state1)
	# The argument widths this spike relies on: `use_sub_threads` is a 1-byte bool and `cache_mode` an
	# int64 (method_ptrcall.h). A default REUSE load passes false / CACHE_MODE_REUSE(1), so reading 0 and
	# 1 back out of the Variant slot is the measurement, not an assumption.
	_check(_value(state1, "sub_threads=") == 0.0, "G-b", "bool argument read wrong: %s" % state1)
	_check(_value(state1, "cache_mode=") == 1.0, "G-b", "int argument read wrong: %s" % state1)
	print("PHASE1G_PATH_SEEN=", state1.substr(state1.find("path=")))

	# G-c: the disk-loaded script behaves like spike 3's in-memory ones — the engine's ready
	# notification reaches Player's `_ready`, and each instance holds its own state.
	var a = Node2D.new()
	a.set_script(script)
	add_child(a)
	var sa: String = a.call("kotlin_state")
	print("PHASE1G_STATE_A=", sa)
	_check(sa.contains("script=Player"), "G-c", "state did not come from the Player class: %s" % sa)
	_check(sa.contains("tag=player-ready"), "G-c", "_ready override never ran for the disk-loaded script: %s" % sa)
	_check(sa.contains("ready=1"), "G-c", "ready was not counted once: %s" % sa)
	_check(a.call("kotlin_ping") == "pong", "G-c", "kotlin_ping did not dispatch")
	_check(a.call("kotlin_bump", 6) == "bumps=6", "G-c", "int arguments did not cross for the disk-loaded script")

	# G-d: the engine treats it as a real resource — path assigned, cache hit, second REUSE load is the
	# same object. `get_reference_count()` is recorded rather than asserted: it is the ownership evidence
	# the source reading could not settle (construct_object3 init_refs, Variant→Ref references again).
	print("PHASE1G_REF_AFTER_LOAD=", script.get_reference_count(), " path=", script.resource_path,
		" cached=", ResourceLoader.has_cached(KT_PATH))
	_check(script.resource_path == KT_PATH, "G-d", "the engine assigned no path: %s" % script.resource_path)
	_check(ResourceLoader.has_cached(KT_PATH), "G-d", "the loaded script is not in the resource cache")
	_check(script.get_reference_count() >= 1, "G-d", "a just-loaded resource cannot have zero references")
	var reused = ResourceLoader.load(KT_PATH)
	_check(reused != null and reused.get_instance_id() == script.get_instance_id(), "G-d", "REUSE made a second instance")

	# G-e: CACHE_MODE_IGNORE forces a second `_load`, and the two instances must not share state.
	var fresh = ResourceLoader.load(KT_PATH, "Script", ResourceLoader.CACHE_MODE_IGNORE)
	var state2: String = loader.probe_state()
	print("PHASE1G_FRESH=", str(fresh), " STATE=", state2)
	# The same reading phase1f takes from the GDScript loader, so the two `_load` implementations are
	# compared on identical terms rather than on how the arithmetic was expected to look.
	print("PHASE1G_REF_FRESH=", fresh.get_reference_count())
	_check(fresh != null and fresh.get_instance_id() != script.get_instance_id(), "G-e", "IGNORE did not produce a new instance")
	_check(_value(state2, "load_scripts=") == 2.0, "G-e", "the second load never reached _load: %s" % state2)
	# Both halves of the type-hint argument: the REUSE load passed an empty type, this one "Script".
	_check(_value(state2, "type_named=") >= 1.0, "G-e", "_recognize_path never saw a named type hint: %s" % state2)
	_check(_value(state2, "type_empty=") >= 1.0, "G-e", "_recognize_path never saw an empty type hint: %s" % state2)
	# Three KotlinScript objects exist by now: the registration-time base probe plus this run's two loads.
	_check(_value(_script_probe(), "created=") == 4.0, "G-e", "the loads did not each construct one script object")
	var b = Node2D.new()
	b.set_script(fresh)
	add_child(b)
	var sb: String = b.call("kotlin_state")
	print("PHASE1G_STATE_B=", sb)
	_check(sb.contains("ready=1") and sb.contains("tag=player-ready"), "G-e", "the second instance lost its own ready: %s" % sb)
	_check(sb != sa, "G-e", "two disk-loaded instances share state")

	# G-f: a path the loader does not claim must be refused, not half-loaded.
	var other = ResourceLoader.load("res://scene/Main.tscn.ignore")
	_check(other == null, "G-f", "the loader claimed a path it should not recognize")

	# G-g: unregistering keeps what is loaded and stops new recognitions.
	var load_before := _value(loader.probe_state(), "load=")
	_check(ResourceLoader.exists(KT_PATH), "G-g", "the registered loader should answer exists()")
	ResourceLoader.remove_resource_format_loader(loader)
	print("PHASE1G_TYPE_REMOVED=", str(ResourceLoader.get_resource_type(KT_PATH)))
	_check(ResourceLoader.get_resource_type(KT_PATH) == "", "G-g", "_get_resource_type still answers after removal")
	_check(b.call("kotlin_ping") == "pong", "G-g", "removing the loader broke an already-loaded script")
	var ignored = ResourceLoader.load(KT_PATH, "", ResourceLoader.CACHE_MODE_IGNORE)
	_check(ignored == null, "G-g", "the removed loader still served a fresh load")
	_check(_value(loader.probe_state(), "load=") == load_before, "G-g", "_load ran after removal")

	# G-h: refcount accounting. `_load` constructs through `classdb_construct_object3` (refcount 1) and
	# the engine's Variant→Ref conversion references it again, so the question the source could not settle
	# is settled here by comparing against phase1f's identical readings and by watching `freed` at exit.
	remove_child(a)
	a.free()
	remove_child(b)
	b.free()
	print("PHASE1G_REF_BEFORE_RELEASE=", script.get_reference_count())
	script = null
	fresh = null
	reused = null
	var scriptState: String = _script_probe()
	print("PHASE1G_SCRIPT_STATE=", scriptState)
	print("PHASE1G_CACHED_REF=", str(ResourceLoader.get_cached_ref(KT_PATH)))
	print("PHASE1G_LOADER_STATE=", loader.probe_state())
	_check(_value(scriptState, "freed=") <= _value(scriptState, "created=") - 1.0, "G-h",
		"objects were freed more times than constructed: %s" % scriptState)
	_finish()

func _script_probe() -> String:
	# Read the language's own counters through a throwaway instance: `probe_state` is class-level, so no
	# attachment is needed and this object disappears immediately.
	# No explicit release: a RefCounted goes when this local does, which is the accounting GDScript uses.
	var probe = KotlinScript.new()
	return str(probe.probe_state())

func _finish() -> void:
	print("PHASE1G_RESULT failures=", failures)
	if failures == 0:
		print("PHASE1G_OK")
	get_tree().quit(1 if failures > 0 else 0)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("PHASE1G_FAIL ", case, ": ", detail)

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	return float(state.substr(index + key.length()).split(" ")[0])

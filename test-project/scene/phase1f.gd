extends Node

# M2-B 前置实测（spec §8 6.4）— 第二级绕过：磁盘 → Script 资源，能不能走通？
#
# spike 2/3 attach a script by constructing one in memory (`KotlinScript.new()`) and calling
# `set_script`. Neither proves a user can put a file on disk and have the engine find it, which is the
# half of M2-B that decides whether the missing `ResourceFormatLoaderExtension` is a real blocker.
#
# 4.8-beta2 turned out to expose `ResourceFormatLoader` itself as a scriptable RefCounted class with 11
# overridable virtuals (`_load` required), plus `ResourceLoader.add_resource_format_loader`. This driver
# measures that route with the loader written in **GDScript** first (scripts/kt_format_loader.gd),
# because the open question is an engine question: does the recognizer → loader → cache → attach
# sequence work at all, and in what call order? If it does, the next batch only ports a proven
# mechanism to Kotlin.

const KT_PATH := "res://scripts/player.kt"
# Preloaded rather than reached through a global class name: a `class_name` registration would depend on
# an editor filesystem scan, and this driver has to run headless.
const KtFormatLoader := preload("res://scripts/kt_format_loader.gd")

var failures := 0
var loader = null
var loader_registered := false

func _ready() -> void:
	print("PHASE1F_BEGIN godot=", Engine.get_version_info().get("string", "?"))

	# F-a: the baseline failure signature with no Kotlin-aware loader registered.
	# `ResourceLoader.load` on an unrecognized extension is an intentional negative probe here, so the
	# "No loader found for resource" ERROR line in this log is expected, not a regression.
	_check(not ResourceLoader.exists(KT_PATH), "F-a", "the engine already loads .kt without a loader")
	print("PHASE1F_TYPE_BEFORE=", str(ResourceLoader.get_resource_type(KT_PATH)))
	_check(ResourceLoader.get_resource_type(KT_PATH) == "", "F-a", "get_resource_type answered for .kt with no loader")
	var orphan = ResourceLoader.load(KT_PATH)
	print("PHASE1F_UNHANDLED=", str(orphan))
	_check(orphan == null, "F-a", "loading .kt succeeded with no loader registered — the baseline is wrong")

	# F-b: register a scriptable ResourceFormatLoader and load the same path.
	loader = KtFormatLoader.new()
	_check(loader != null, "F-b", "could not instantiate the GDScript ResourceFormatLoader")
	if loader == null:
		_finish()
		return
	ResourceLoader.add_resource_format_loader(loader)
	loader_registered = true

	var recognized = ResourceLoader.get_recognized_extensions_for_type("Script")
	print("PHASE1F_RECOGNIZED=", ",".join(recognized))
	_check(recognized.has("kt"), "F-b", "the registered loader never reached get_recognized_extensions_for_type")
	_check(ResourceLoader.exists(KT_PATH), "F-b", "exists() still false after the loader was registered")
	print("PHASE1F_TYPE_AFTER=", str(ResourceLoader.get_resource_type(KT_PATH)))
	_check(ResourceLoader.get_resource_type(KT_PATH) == "Script", "F-b", "get_resource_type did not report Script")

	var script = ResourceLoader.load(KT_PATH)
	print("PHASE1F_LOADED=", str(script))
	_check(script != null and is_instance_valid(script), "F-b", "the loader produced no live resource")
	if script == null:
		_finish()
		return
	_check(script.get_class() == "KotlinScript", "F-b", "loaded object is %s, not KotlinScript" % script.get_class())
	_check(script is Script, "F-b", "the loaded object is not a Script")
	print("PHASE1F_LOADER_STATS=", loader.stats())
	_check(int(loader.calls.get("_recognize_path", 0)) >= 1, "F-b", "the engine never asked the loader to recognize the path")
	_check(int(loader.calls.get("_load", 0)) == 1, "F-b", "_load did not run exactly once: %s" % loader.stats())

	# F-c: the resource from disk behaves like the ones spike 3 built in memory — per-instance state,
	# and the engine's own ready notification reaching Player's `_ready`.
	var a = Node2D.new()
	a.set_script(script)
	add_child(a)
	var sa: String = a.call("kotlin_state")
	print("PHASE1F_STATE_A=", sa)
	_check(sa.contains("script=Player"), "F-c", "state did not come from the Player script class: %s" % sa)
	_check(sa.contains("tag=player-ready"), "F-c", "_ready override never ran for the disk-loaded script: %s" % sa)
	_check(sa.contains("ready=1"), "F-c", "ready was not counted once for the disk-loaded script: %s" % sa)
	_check(a.call("kotlin_ping") == "pong", "F-c", "kotlin_ping did not dispatch on the disk-loaded script")
	_check(a.call("kotlin_bump", 5) == "bumps=5", "F-c", "arguments did not cross for the disk-loaded script")

	# F-d: the engine gave the resource a path and a cache entry, i.e. it is a real resource, not a
	# transient object. `set_path`/`set_path_cache` happen engine-side (resource_loader.cpp:596/602).
	print("PHASE1F_REF_AFTER_LOAD=", script.get_reference_count())
	print("PHASE1F_PATH=", script.resource_path, " cached=", ResourceLoader.has_cached(KT_PATH))
	_check(script.resource_path == KT_PATH, "F-d", "the engine did not assign the load path: %s" % script.resource_path)
	_check(ResourceLoader.has_cached(KT_PATH), "F-d", "the loaded script is not in the resource cache")
	var second = ResourceLoader.load(KT_PATH)
	_check(second != null and second.get_instance_id() == script.get_instance_id(), "F-d", "a second REUSE load made a different instance")

	# F-e: the type-hint route, with the cache bypassed so `_load` really runs again.
	var fresh = ResourceLoader.load(KT_PATH, "Script", ResourceLoader.CACHE_MODE_IGNORE)
	print("PHASE1F_FRESH=", str(fresh), " stats=", loader.stats())
	_check(fresh != null and fresh.get_instance_id() != script.get_instance_id(), "F-e", "CACHE_MODE_IGNORE did not produce a new instance")
	_check(int(loader.calls.get("_load", 0)) == 2, "F-e", "_load did not run for the type-hinted ignore-cache load: %s" % loader.stats())
	var b = Node2D.new()
	b.set_script(fresh)
	add_child(b)
	var sb: String = b.call("kotlin_state")
	print("PHASE1F_STATE_B=", sb)
	print("PHASE1F_REF_FRESH=", fresh.get_reference_count())
	_check(sb.contains("ready=1") and sb.contains("tag=player-ready"), "F-e", "the second instance did not get its own ready: %s" % sb)
	_check(sb != sa, "F-e", "two disk-loaded instances share state")

	# F-f: unregistering must not corrupt what is already loaded, and must end the recognizer's reach.
	# Two measured engine behaviors shape this case: `ResourceLoader::exists` short-circuits to true for
	# anything already in ResourceCache (resource_loader.cpp:1250-1252), and
	# `remove_resource_format_loader` raises `Condition "i >= loader_count"` when the loader is absent
	# (:1296) — so removal happens exactly once here and `_finish` will not repeat it.
	var load_count_before := int(loader.calls.get("_load", 0))
	ResourceLoader.remove_resource_format_loader(loader)
	loader_registered = false
	print("PHASE1F_TYPE_REMOVED=", str(ResourceLoader.get_resource_type(KT_PATH)))

	_check(ResourceLoader.get_resource_type(KT_PATH) == "", "F-f", "get_resource_type still answers after removal")
	_check(ResourceLoader.exists(KT_PATH), "F-f", "the cached path stopped reporting exists(), which the engine cache says it must")
	_check(b.call("kotlin_ping") == "pong", "F-f", "removing the loader broke a script that was already loaded")
	print("PHASE1F_REF_BEFORE_RELEASE=", script.get_reference_count())
	# A REUSE load still hands back the cached instance; only a fresh load has to fail. Both log an
	# ERROR-class line by design (F-a's "No loader found" is the other), so they are expected here.
	var reused = ResourceLoader.load(KT_PATH)
	_check(reused != null and reused.get_instance_id() == script.get_instance_id(), "F-f", "the cache did not serve the REUSE load")
	var ignored = ResourceLoader.load(KT_PATH, "", ResourceLoader.CACHE_MODE_IGNORE)
	print("PHASE1F_AFTER_REMOVAL=", str(ignored), " load_delta=", int(loader.calls.get("_load", 0)) - load_count_before)
	_check(ignored == null, "F-f", "the removed loader still served a fresh load")
	_check(int(loader.calls.get("_load", 0)) == load_count_before, "F-f", "_load ran after the loader was removed")

	_finish()

func _finish() -> void:
	# Only the paths that bailed out early still hold a registered loader; a double removal would log
	# `Condition "i >= loader_count" is true.` (resource_loader.cpp:1296).
	if loader_registered:
		ResourceLoader.remove_resource_format_loader(loader)
		loader_registered = false
	print("PHASE1F_LOADER_FINAL=", str(loader), " registered=", loader_registered)
	print("PHASE1F_RESULT failures=", failures)
	if failures == 0:
		print("PHASE1F_OK")
	get_tree().quit(1 if failures > 0 else 0)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("PHASE1F_FAIL ", case, ": ", detail)

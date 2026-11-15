extends Node

# P5-328 — matrix 1.14 (singletons) parity, run in BOTH the Kotlin project and the official C# reference project by
# parity/csharp_reference.py, which swaps res://scripts/singleton_store.kt -> res://scripts/SingletonStore.cs and
# compares every SINGLE line.
#
# The C# baseline column said only "全", a document inference. The measurement pins what each language's typed
# singleton entry point actually reaches:
#   * C# emits `static partial class Engine` plus a separate `EngineInstance` type and a lazily fetched
#     `Engine.Singleton` property (modules/mono/editor/bindings_generator.cpp:2183-2184, :4443-4453, :2316-2334).
#     `EditorInterface` is the only compat singleton demoted to a normal class (:3911-3914, :5202-5204).
#   * Kotlin emits one `object` per singleton whose `instanceId` is the engine's own, fetched by
#     NodeAccess.singletonId (binding/src/nativeMain/kotlin/godot/binding/NodeAccess.kt:12-16).
#
# There is no GDScript twin class here: the driver's OWN singleton reads are the language-neutral witness. Every
# engine-owned value (instance ids, the globalized path, the project name, the bus count, the locale, the version
# dictionary) is read in GDScript and handed IN, so no printed cell carries an absolute id, an absolute path or a
# project name — the two projects live in different directories and are named differently.
#
# Every cell below must hold in BOTH languages and increments `failures` when it does not.

const STORE_PATH := "res://scripts/singleton_store.kt"

var failures := 0
var store_res = null
var store = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("SINGLE_FAIL ", detail)

func _ready() -> void:
	print("SINGLE_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_res = load(STORE_PATH)
	_check(store_res != null, "the singleton script resource did not load")
	if store_res == null:
		print("SINGLE_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "singleton_probe", failures)
		return
	store = Node.new()
	store.set_script(store_res)
	add_child(store)
	_list()
	_identity()
	_engine()
	_os()
	_project()
	_time()
	_servers()
	_utility()
	_version()
	remove_child(store)
	store.free()
	print("SINGLE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "singleton_probe", failures)

# --- 1.14 the engine's own singleton registry, through the typed entry point (shared) ---------------------------
# Engine.get_singleton_list is a real engine channel: core/core_bind.cpp:2033-2041 builds the array from
# ::Engine::get_singleton()->get_singletons(), bound at :2152. get_singletons skips editor-only entries when the
# process is not the editor (core/config/engine.cpp:396-401), and has_singleton is a silent map lookup (:392-394).
func _list() -> void:
	var answer := str(store.call("kotlin_list"))
	var engine_size := Engine.get_singleton_list().size()
	_check(answer.begins_with("size=%d " % engine_size),
		"the store's singleton list size is not the engine's own %d: %s" % [engine_size, answer])
	print("SINGLE_LIST ", answer)

# --- 1.14 the typed entry point holds the engine's OWN object, not a language-private wrapper (shared) ----------
func _identity() -> void:
	var answer := str(store.call("kotlin_id", Engine.get_instance_id(), OS.get_instance_id(),
		ProjectSettings.get_instance_id()))
	_check(answer == "engine=true os=true project=true",
		"the language's singleton handles are not the engine's own objects: %s" % answer)
	print("SINGLE_ID ", answer)

# --- 1.14 a writable singleton property: write, read back, restore (shared) -------------------------------------
# The restore is witnessed twice: the store reports it, and GDScript reads the engine again afterwards.
func _engine() -> void:
	var before := Engine.get_time_scale()
	var answer := str(store.call("kotlin_engine", 0.75))
	var after := Engine.get_time_scale()
	_check(answer.begins_with("wrote=true restored=true "),
		"the timeScale write/read/restore round trip failed: %s" % answer)
	_check(after == before, "the store left timeScale at %s want=%s" % [after, before])
	print("SINGLE_ENGINE ", answer)

# --- 1.14 OS reads (shared) ------------------------------------------------------------------------------------
func _os() -> void:
	var answer := str(store.call("kotlin_os", OS.get_name()))
	_check(answer.begins_with("name=true "), "OS.getName() differs from the engine's own answer: %s" % answer)
	print("SINGLE_OS ", answer)

# --- 1.14 ProjectSettings reads (shared; the absolute path is handed in, never printed) -------------------------
func _project() -> void:
	var global := ProjectSettings.globalize_path("res://")
	var project_name := str(ProjectSettings.get_setting("application/config/name"))
	var answer := str(store.call("kotlin_project", global, project_name))
	_check(answer == "global=true name=true has=true absent=false",
		"the ProjectSettings channel differs from the engine's own answer: %s" % answer)
	print("SINGLE_PROJECT ", answer)

# --- 1.14 the clock singleton advances across a real delay (shared) ---------------------------------------------
func _time() -> void:
	var answer := str(store.call("kotlin_time"))
	_check(answer == "positive=true advanced=true", "Time.getTicksMsec() did not advance: %s" % answer)
	print("SINGLE_TIME ", answer)

# --- 1.14 the server singletons (shared) -----------------------------------------------------------------------
func _servers() -> void:
	var answer := str(store.call("kotlin_servers", AudioServer.get_bus_count(), DisplayServer.get_name(),
		TranslationServer.get_locale()))
	_check(answer == "buses=true display=true locale=true",
		"a server singleton differs from the engine's own answer: %s" % answer)
	print("SINGLE_SERVERS ", answer)

# --- 1.14 the utility singletons (shared) ----------------------------------------------------------------------
# ResourceUID.text_to_id answers INVALID_ID in silence for a malformed uid (core/io/resource_uid.cpp:92-111, the
# `_` in the text hits the else at :106-108), so this cell prints no engine diagnostic.
func _utility() -> void:
	var answer := str(store.call("kotlin_utility", ResourceUID.INVALID_ID, InputMap.has_action("ui_accept")))
	_check(answer == "b64=true uid=true class=true geo=true action=true",
		"a utility singleton channel failed: %s" % answer)
	print("SINGLE_UTILITY ", answer)

# --- 1.14 the version dictionary, normalized the same way on both sides (shared) --------------------------------
func _version() -> void:
	var answer := str(store.call("kotlin_version"))
	var info: Dictionary = Engine.get_version_info()
	var expected := "keys=%d string=%s major=%s status=%s" % [info.size(), info["string"], info["major"], info["status"]]
	_check(answer == expected, "the version dictionary differs from the engine's own: %s want=%s" % [answer, expected])
	print("SINGLE_VERSION ", answer)
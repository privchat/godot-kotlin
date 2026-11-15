extends Node

# P5-331 — matrix 6.5 (background loading threads) parity, run in BOTH the Kotlin project and the official C#
# reference project by parity/csharp_reference.py, which swaps res://scripts/threaded_store.kt ->
# res://scripts/ThreadedStore.cs and compares every THR line.
#
# The C# baseline column said only "引擎侧线程限制", a document inference, and the evidence cell named only
# desktop:threaded_load — a Kotlin-only driver that measures KotlinFormatLoader._load's thread and the binding's
# ledgers. Neither ever compared the LANGUAGE-FACING threaded contract against the official .NET editor. This driver
# does, over the dump's three threaded methods and the four ThreadLoadStatus values:
#   * C# emits ResourceLoader as `static partial class` (modules/mono/editor/bindings_generator.cpp:2183-2184) and
#     its nested enum as `public enum ThreadLoadStatus : long` (:2259) with the common THREAD_LOAD_ prefix stripped
#     (:1457-1489, :1522) -> InvalidResource/InProgress/Failed/Loaded. Kotlin emits `object ResourceLoader` and a
#     `value class ThreadLoadStatus(val value: Long)` keeping the dump's suffixes. THR_ENUM compares the integers.
#   * THE PROGRESS OUT-CHANNEL IS A REAL LANGUAGE DIFFERENCE and THR_PROGRESS prints it instead of hiding it.
#     core/core_bind.cpp:59-71 resizes the caller's Array to 1 and writes r_progress[0]; Godot's Array is a shared
#     mutable reference (core/variant/array.cpp operator= only _ref's, resize mutates _p->array in place, no CoW
#     detach) and C# passes the caller's own native handle (bindings_generator.cpp:5001-5003), so C# reads size=1
#     value=1.0. Kotlin's generated parameter is an immutable List<Any?> and variantSArg builds a FRESH native Array
#     (PackedMarshalling.kt:127-134 -> SignalArguments.kt `is List<*> -> SArg.Items`), so Kotlin reads size=0.
#     Related: ClassDB::is_default_array_arg compares by IDENTITY (core/object/class_db.cpp:2084-2087), so Kotlin's
#     emptyList() default is not the read-only sentinel and still asks the engine to compute progress.
#
# The engine semantics the cells lean on, read in the locked checkout (core/io/resource_loader.cpp):
#   * CACHE_MODE_REUSE on an already-cached path never reaches a worker (:800-810 sets THREAD_LOAD_LOADED and
#     progress 1.0 straight from ResourceCache); CACHE_MODE_IGNORE always spawns one (:845 add_native_task) and so
#     answers a DISTINCT instance. THR_CACHE measures both against this driver's own cached instance id.
#   * Collecting erases the user token (:985-996), so afterwards get_status answers THREAD_LOAD_INVALID_RESOURCE
#     (:893-896) and get answers an empty Ref (:941-948). Both are print_verbose, i.e. silent without --verbose.
#     THR_AFTER and THR_UNKNOWN measure that pair; the scripting get wrapper also SWALLOWS the error
#     (core/core_bind.cpp:73-77), so no diagnostic comes from that channel either.
#   * Main-thread polling is explicitly supported (:917-927 get_status pumps _ensure_load_progress on a repeated
#     same-frame call, :963-981 get busy-waits). THR_REQUEST/STATUS/PROGRESS/GET use engine-frame polling, while
#     THR_SPIN/THR_SUB/THR_MISSING/THR_CACHE/THR_SCRIPT use the language's own bounded synchronous loop, so both
#     userland patterns are measured. THR_SUB passes use_sub_threads = true, i.e. LOAD_THREAD_DISTRIBUTE.
#   * A missing .tres DOES print, but NOT the line a first reading of _load predicts. The base
#     ResourceFormatLoader::recognize_path matches by EXTENSION (core/io/resource_loader.cpp:62-80), so the text
#     loader claims .tres, :285-288 sets found = true, and the `Resource file not found` branch (:325) is never
#     reached. The MEASURED refusal pair is `Cannot open file '<path>'.`
#     (scene/resources/resource_format_text.cpp:1404) then `Failed loading resource: <path>.`
#     (:317 ERR_FAIL_COND_V_MSG(found, …)). THR_MISSING is the only cell that asks for a refusal, and that pair's
#     measured line count is pinned in dev.expected_errors and dev.RELEASE_ERROR_LINES.
#
# There is no GDScript twin class here: the driver's OWN saved .tres files and its OWN ClassDB constants are the
# language-neutral witness. Every expected integer, name and instance id is handed IN, so no cell embeds a formula
# the two languages could evaluate differently. Nothing prints an absolute path or a project name: the two projects
# have different `user://` roots. The scratch directory is wiped at the start AND at the end, and it is a different
# directory from the ones fileio_probe.gd and game_probe.gd use, so their evidence is untouched.
#
# Every cell below must hold in BOTH languages and increments `failures` when it does not.

const STORE_PATH := "res://scripts/threaded_store.kt"
const DIR := "user://thr_probe"

var failures := 0
var store_res = null
var store = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("THR_FAIL ", detail)

func _ready() -> void:
	print("THR_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	_wipe(DIR)
	DirAccess.remove_absolute(DIR)
	store_res = load(STORE_PATH)
	_check(store_res != null, "the background-loading script resource did not load")
	if store_res == null:
		print("THR_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "threaded_probe", failures)
		return
	store = Node.new()
	store.name = "Store"
	store.set_script(store_res)
	add_child(store)
	_check(DirAccess.make_dir_recursive_absolute(DIR) == OK, "the driver could not create its scratch directory")
	_references()
	_enum()
	# Both of these suspend on engine frames, so _ready must await them: calling them bare would let the teardown
	# below free the store, erase the tokens and quit while the poll is still pending (the desktop:threaded_load
	# driver awaits its own _threaded coroutine for the same reason).
	await _request()
	_status()
	_progress()
	_collect()
	_after()
	_unknown()
	_spin()
	_sub()
	_missing()
	_cache()
	await _script()
	remove_child(store)
	store.free()
	_wipe(DIR)
	DirAccess.remove_absolute(DIR)
	_check(not DirAccess.dir_exists_absolute(DIR), "the driver left its scratch directory behind")
	DirAccess.open("user://")
	print("THR_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "threaded_probe", failures)

# --- the driver's own reference resources, written with the same engine calls (never printed) -------------------
func _references() -> void:
	_save(DIR + "/res.tres", "threaded")
	_save(DIR + "/spin.tres", "spin")
	_save(DIR + "/sub.tres", "sub")
	_save(DIR + "/cache.tres", "cache")

func _save(path: String, name: String) -> void:
	var source := Resource.new()
	source.resource_name = name
	var saved := ResourceSaver.save(source, path)
	_check(saved == OK, "the driver could not save its own reference resource %s" % name)
	_check(ResourceLoader.exists(path), "the driver's reference resource %s is not on disk" % name)

# Poll with engine frames, the pattern desktop:threaded_load uses. Returns the engine's own final status.
func _await(path: String) -> int:
	var status := ResourceLoader.load_threaded_get_status(path)
	var spins := 0
	while status == ResourceLoader.THREAD_LOAD_IN_PROGRESS and spins < 600:
		await get_tree().process_frame
		status = ResourceLoader.load_threaded_get_status(path)
		spins += 1
	return status

# --- 6.5 the four ThreadLoadStatus integers (shared) -----------------------------------------------------------
func _enum() -> void:
	var answer := str(store.call("kotlin_enum", ResourceLoader.THREAD_LOAD_INVALID_RESOURCE,
		ResourceLoader.THREAD_LOAD_IN_PROGRESS, ResourceLoader.THREAD_LOAD_FAILED, ResourceLoader.THREAD_LOAD_LOADED))
	_check(answer == "invalid=true progress=true failed=true loaded=true",
		"the language's ThreadLoadStatus constants disagree with the engine's own: %s" % answer)
	print("THR_ENUM ", answer)

# --- 6.5 a request with every default left to the generated signature (shared) ----------------------------------
func _request() -> void:
	var path := DIR + "/res.tres"
	var answer := str(store.call("kotlin_request", path, OK))
	_check(answer == "ok=true", "the language's threaded request did not answer the engine's own Error: %s" % answer)
	print("THR_REQUEST ", answer)
	var status := await _await(path)
	_check(status == ResourceLoader.THREAD_LOAD_LOADED,
		"the driver's own frame polling ended as %d instead of LOADED" % status)

# --- 6.5 one status read, typed enum and integer together (shared) ----------------------------------------------
func _status() -> void:
	var path := DIR + "/res.tres"
	var expected := ResourceLoader.load_threaded_get_status(path)
	var answer := str(store.call("kotlin_status", path, expected))
	_check(answer == "loaded=true value=true",
		"the language's threaded status channel disagrees with the engine's own answer: %s" % answer)
	print("THR_STATUS ", answer)

# --- 6.5 the progress out-channel: THE LANGUAGE DIFFERENCE, printed not hidden ----------------------------------
# C# hands its own Godot.Collections.Array handle and observes the engine's resize+write (size=1 value=1.0).
# Kotlin hands a fresh native Array built from an immutable List and cannot observe it (size=0 value=<none>).
# Both must still report the LOADED status, which is the part of the cell that is shared.
func _progress() -> void:
	var path := DIR + "/res.tres"
	var progress := []
	var expected := ResourceLoader.load_threaded_get_status(path, progress)
	_check(expected == ResourceLoader.THREAD_LOAD_LOADED, "the driver's own progress poll is not LOADED")
	_check(progress.size() == 1, "the engine did not write the driver's own progress array: %s" % str(progress))
	var answer := str(store.call("kotlin_progress", path))
	_check(answer.ends_with("loaded=true"),
		"the language's progress call lost the LOADED status: %s" % answer)
	print("THR_PROGRESS ", answer)

# --- 6.5 collecting the token answers the saved resource (shared) -----------------------------------------------
func _collect() -> void:
	var path := DIR + "/res.tres"
	var answer := str(store.call("kotlin_get", path, "threaded"))
	_check(answer == "non_null=true name=true",
		"the language's threaded collection did not answer the saved resource: %s" % answer)
	print("THR_GET ", answer)

# --- 6.5 after collection the token is gone, silently (shared) --------------------------------------------------
func _after() -> void:
	var path := DIR + "/res.tres"
	var expected := ResourceLoader.load_threaded_get_status(path)
	_check(expected == ResourceLoader.THREAD_LOAD_INVALID_RESOURCE,
		"the engine still reports a token after collection: %d" % expected)
	var answer := str(store.call("kotlin_after", path, expected))
	_check(answer == "status_invalid=true get_null=true",
		"the language's post-collection channel disagrees with the engine's own answer: %s" % answer)
	print("THR_AFTER ", answer)

# --- 6.5 a path that was never requested answers the same pair (shared) -----------------------------------------
func _unknown() -> void:
	var path := DIR + "/unknown.tres"
	var expected := ResourceLoader.load_threaded_get_status(path)
	_check(expected == ResourceLoader.THREAD_LOAD_INVALID_RESOURCE,
		"the engine invented a token for a never-requested path: %d" % expected)
	var answer := str(store.call("kotlin_unknown", path, expected))
	_check(answer == "status_invalid=true get_null=true",
		"the language's never-requested channel disagrees with the engine's own answer: %s" % answer)
	print("THR_UNKNOWN ", answer)

# --- 6.5 synchronous main-thread polling, default single-worker mode (shared) -----------------------------------
func _spin() -> void:
	var answer := str(store.call("kotlin_spin", DIR + "/spin.tres", OK, ResourceLoader.THREAD_LOAD_LOADED))
	_check(answer == "ok=true loaded=true got=true",
		"the language's synchronous polling loop did not reach LOADED and collect: %s" % answer)
	print("THR_SPIN ", answer)

# --- 6.5 the explicit four-argument form with use_sub_threads = true (shared) -----------------------------------
func _sub() -> void:
	var answer := str(store.call("kotlin_sub", DIR + "/sub.tres", OK, ResourceLoader.THREAD_LOAD_LOADED))
	_check(answer == "ok=true loaded=true got=true",
		"the language's distributed sub-thread load did not reach LOADED and collect: %s" % answer)
	print("THR_SUB ", answer)

# --- 6.5 a missing file: request OK, task FAILED, collection null (shared, the one refusal) ---------------------
func _missing() -> void:
	var path := DIR + "/missing.tres"
	_check(not ResourceLoader.exists(path), "the driver's missing path unexpectedly exists")
	var answer := str(store.call("kotlin_missing", path, OK, ResourceLoader.THREAD_LOAD_FAILED))
	_check(answer == "ok=true failed=true get_null=true",
		"the language's failed-load channel disagrees with the engine's own answer: %s" % answer)
	print("THR_MISSING ", answer)

# --- 6.5 cache mode against the driver's own cached instance id (shared) ----------------------------------------
func _cache() -> void:
	var path := DIR + "/cache.tres"
	var held := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_REUSE)
	_check(held != null, "the driver could not cache its own reference resource")
	if held == null:
		return
	var cached_id := held.get_instance_id()
	var cached := ResourceLoader.has_cached(path)
	var reference := ResourceLoader.get_cached_ref(path)
	var ref_ok := reference != null and reference.get_instance_id() == cached_id
	var answer := str(store.call("kotlin_cache", path, cached_id, cached, true, true))
	_check(answer == "cached=true ref=true ignore_distinct=true reuse_same=true requests=true",
		"the language's threaded cache-mode channel disagrees with the engine's own answer: %s" % answer)
	print("THR_CACHE ", answer)
	_check(ref_ok, "the engine's own cached reference is not the instance the driver holds")

# --- 6.5 a Script resource through the same channel, and it still dispatches (shared) ---------------------------
# The store thread-loads STORE_PATH with CACHE_MODE_IGNORE, which in the Kotlin project necessarily re-enters
# KotlinFormatLoader._load on a WorkerThreadPool thread (core/io/resource_loader.cpp:845). The dispatch check below
# is GDScript's own, so it runs identically in both projects: the collected script is attached to a fresh node and
# asked for kotlin_state. desktop:threaded_load remains the quantitative witness for the thread identity itself.
func _script() -> void:
	var answer := str(store.call("kotlin_script", STORE_PATH))
	_check(answer == "non_null=true requested=true loaded=true",
		"the language's threaded script load did not reach LOADED and collect: %s" % answer)
	print("THR_SCRIPT ", answer)
	var requested := ResourceLoader.load_threaded_request(STORE_PATH, "", false, ResourceLoader.CACHE_MODE_IGNORE)
	_check(requested == OK, "the driver's own threaded script request returned %s" % str(requested))
	var status := await _await(STORE_PATH)
	_check(status == ResourceLoader.THREAD_LOAD_LOADED,
		"the driver's own threaded script load ended as %d" % status)
	var collected = ResourceLoader.load_threaded_get(STORE_PATH)
	_check(collected != null, "the driver's own threaded script collection answered null")
	if collected != null:
		var node := Node.new()
		node.name = "Threaded"
		node.set_script(collected)
		add_child(node)
		_check(str(node.call("kotlin_state")) == "script=ThreadedStore",
			"the thread-loaded script does not dispatch: %s" % str(node.call("kotlin_state")))
		remove_child(node)
		node.free()

# Remove every entry under `path`, deepest first. DirAccessUnix::remove rmdir's a directory and unlink's a file
# (drivers/unix/dir_access_unix.cpp:433-461), so an emptied subdirectory can go the same way as a file.
func _wipe(path: String) -> void:
	var dir := DirAccess.open(path)
	if dir == null:
		return
	dir.list_dir_begin()
	var entry := dir.get_next()
	while entry != "":
		var full := path.path_join(entry)
		if dir.current_is_dir():
			_wipe(full)
		DirAccess.remove_absolute(full)
		entry = dir.get_next()
	dir.list_dir_end()
extends Node

# P5-330 — matrix 1.9 (files and resources) parity, run in BOTH the Kotlin project and the official C# reference
# project by parity/csharp_reference.py, which swaps res://scripts/fileio_store.kt -> res://scripts/FileioStore.cs
# and compares every FIO line.
#
# The C# baseline column said only "全", a document inference. The measurement pins what each language's typed
# file/resource surface actually reaches:
#   * C# emits ResourceLoader/ResourceSaver as `static partial class` because the dump marks them singletons
#     (modules/mono/editor/bindings_generator.cpp:2183-2184), and FileAccess/DirAccess as `partial class : RefCounted`
#     carrying the dump's 26 and 14 static methods beside the instance ones. PackedStringArray maps to `string[]`
#     (INSERT_ARRAY :4986 -> INSERT_ARRAY_FULL :4964). Kotlin emits the same split as an `object : GodotObject()` for
#     the two singletons and a `companion object` whose statics take an explicit `owner: GodotScript` first, because a
#     RefCounted handout needs somewhere to register its lease (EngineCall.ownedRef).
#   * `ResourceLoader.Load<T>` is HAND-WRITTEN, not generated: Core/Extensions/ResourceLoaderExtensions.cs:25-28 is
#     `(T)(object)Load(path, typeHint, cacheMode)` under `where T : class`, and its own doc names InvalidCastException
#     (:21-23). Kotlin has no generic load: `load` answers `Resource?` and the generated downcast asks the engine's own
#     class test (engine-api-stats.kt asPackedSceneOrNull -> NodeAccess.isClassOf). FIO_CAST measures that both refuse
#     the wrong type and accept the right one; the refusal MECHANISM is the language difference, not the printed cell.
#
# There is no GDScript twin class here: the driver's OWN reference files are the language-neutral witness. GDScript
# writes ref.txt / ref.bin / ref.csv / ref.var / ref.tres / refsub/inner.txt with the same engine calls and hands
# every read-back value IN, so no cell embeds a formula the two languages could evaluate differently and no
# expectation is derived from the file the language under test just wrote. The resource-metadata witnesses are read
# from the saved .tres AFTER the language saved it, because the uid is generated per save.
#
# Nothing prints an absolute path, a uid literal or a project name: the two projects have different `user://` roots.
# The scratch directory is wiped at the start AND at the end, and it is a different directory from the one
# game_probe.gd uses, so the Kotlin-only 1.9 evidence there is untouched.
#
# Every cell below must hold in BOTH languages and increments `failures` when it does not.

const STORE_PATH := "res://scripts/fileio_store.kt"
const DIR := "user://fio_probe"

var failures := 0
var store_res = null
var store = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("FIO_FAIL ", detail)

func _ready() -> void:
	print("FIO_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	_wipe(DIR)
	DirAccess.remove_absolute(DIR)
	store_res = load(STORE_PATH)
	_check(store_res != null, "the file/resource script resource did not load")
	if store_res == null:
		print("FIO_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "fileio_probe", failures)
		return
	store = Node.new()
	store.name = "Store"
	store.set_script(store_res)
	add_child(store)
	_check(DirAccess.make_dir_recursive_absolute(DIR) == OK, "the driver could not create its scratch directory")
	_references()
	_text()
	_binary()
	_csv()
	_var()
	_hash()
	_missing()
	_dir()
	_mutate()
	_save()
	_meta()
	_cache()
	_cast()
	remove_child(store)
	store.free()
	_wipe(DIR)
	DirAccess.remove_absolute(DIR)
	_check(not DirAccess.dir_exists_absolute(DIR), "the driver left its scratch directory behind")
	# The walk chdir'd the process into the scratch directory; hand the working directory back to a live one.
	DirAccess.open("user://")
	print("FIO_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "fileio_probe", failures)

# --- the driver's own reference files, written with the same engine calls (never printed) ------------------------
func _references() -> void:
	var text := FileAccess.open(DIR + "/ref.txt", FileAccess.WRITE)
	_check(text != null, "the driver could not write its own reference text file")
	text.store_line("alpha")
	text.store_string("beta")
	text.close()
	var binary := FileAccess.open(DIR + "/ref.bin", FileAccess.WRITE)
	_check(binary != null, "the driver could not write its own reference binary file")
	binary.store_8(200)
	binary.store_16(50000)
	binary.store_32(3000000000)
	binary.store_64(9000000000000000000)
	binary.store_double(0.5)
	binary.big_endian = true
	binary.store_32(305419896)
	binary.close()
	var csv := FileAccess.open(DIR + "/ref.csv", FileAccess.WRITE)
	_check(csv != null, "the driver could not write its own reference CSV file")
	csv.store_csv_line(PackedStringArray(["a", "b,c", "d\"e"]))
	csv.close()
	var variant := FileAccess.open(DIR + "/ref.var", FileAccess.WRITE)
	_check(variant != null, "the driver could not write its own reference Variant file")
	variant.store_var({"k": 7, "s": "v"})
	variant.close()
	_check(DirAccess.make_dir_recursive_absolute(DIR + "/refsub") == OK,
		"the driver could not create its own reference subdirectory")
	var inner := FileAccess.open(DIR + "/refsub/inner.txt", FileAccess.WRITE)
	_check(inner != null, "the driver could not write its own reference inner file")
	inner.store_string("x")
	inner.close()

# --- 1.9 text: two lines written, read back three ways, against the driver's own file (shared) -------------------
# get_as_text SEEKS TO 0, reads the whole file and restores the position (core/io/file_access.cpp:537-546), so what
# it answers after one get_line is the WHOLE text, not the tail. eof_reached is feof(f)
# (drivers/unix/file_access_unix.cpp:294-296), which no seek sets.
func _text() -> void:
	var ref := FileAccess.open(DIR + "/ref.txt", FileAccess.READ)
	var first := ref.get_line()
	var pos := ref.get_position()
	var length := ref.get_length()
	var rest := ref.get_as_text()
	var restored := ref.get_position() == pos
	var eof := ref.eof_reached()
	ref.close()
	var whole := FileAccess.get_file_as_string(DIR + "/ref.txt")
	_check(rest == whole, "the engine's own get_as_text did not answer the whole file: %s" % rest)
	_check(not eof, "the engine's own feof survived get_as_text, which restores the position (eof=%s)" % eof)
	var answer := str(store.call("kotlin_text", DIR, whole, first, length, pos, restored, eof))
	_check(answer == "first=true rest=true restored=true length=true pos=true eof=true whole=true",
		"the language's text file channel disagrees with the engine's own answer: %s (engine eof=%s restored=%s)"
		% [answer, eof, restored])
	print("FIO_TEXT ", answer)

# --- 1.9 binary: both byte orders, seek and the two faces of end-of-file (shared) --------------------------------
# seek_end is fseeko(SEEK_END) (drivers/unix/file_access_unix.cpp:262-268), which CLEARS the feof indicator, so a
# fresh seek to the end answers false; only a read attempt past the end sets it. check_errors (:48-62) records
# last_error and prints nothing, so this cell asks for zero engine diagnostics.
func _binary() -> void:
	var ref := FileAccess.open(DIR + "/ref.bin", FileAccess.READ)
	var v8 := ref.get_8()
	var v16 := ref.get_16()
	var v32 := ref.get_32()
	var v64 := ref.get_64()
	var vd := ref.get_double()
	ref.big_endian = true
	var be := ref.get_32()
	ref.seek(0)
	var again := ref.get_8()
	ref.seek_end(0)
	var eof_seek := ref.eof_reached()
	ref.get_8()
	var eof_read := ref.eof_reached()
	ref.close()
	_check(again == v8, "the engine's own seek(0) did not rewind: %s want=%s" % [again, v8])
	_check(not eof_seek, "the engine's own feof survived seek_end(0), which fseeko clears (eof=%s)" % eof_seek)
	_check(eof_read, "the engine's own feof was not set by a read past the end (eof=%s)" % eof_read)
	var answer := str(store.call("kotlin_binary", DIR, v8, v16, v32, v64, vd, be, eof_seek, eof_read))
	_check(answer == "v8=true v16=true v32=true v64=true dbl=true be=true seek=true eof_seek=true eof_read=true",
		"the language's binary file channel disagrees with the engine's own answer: %s (engine seek=%s read=%s)"
		% [answer, eof_seek, eof_read])
	print("FIO_BINARY ", answer)

# --- 1.9 CSV: a field holding the delimiter and a field holding a quote (shared) ---------------------------------
func _csv() -> void:
	var ref := FileAccess.open(DIR + "/ref.csv", FileAccess.READ)
	var fields := ref.get_csv_line()
	ref.close()
	_check(fields.size() == 3, "the driver's own CSV reference did not round-trip: %s" % fields)
	if fields.size() != 3:
		return
	var answer := str(store.call("kotlin_csv", DIR, fields[0], fields[1], fields[2]))
	_check(answer == "size=3 a=true b=true c=true",
		"the language's CSV channel disagrees with the engine's own answer: %s" % answer)
	print("FIO_CSV ", answer)

# --- 1.9 Variant: a Dictionary through store_var/get_var (shared) ------------------------------------------------
func _var() -> void:
	var ref := FileAccess.open(DIR + "/ref.var", FileAccess.READ)
	var entries: Dictionary = ref.get_var()
	ref.close()
	var answer := str(store.call("kotlin_var", DIR, entries["k"], entries["s"]))
	_check(answer == "dict=true size=2 k=true s=true",
		"the language's Variant channel disagrees with the engine's own answer: %s" % answer)
	print("FIO_VAR ", answer)

# --- 1.9 the static whole-file helpers, against the digests of the driver's OWN bytes (shared) -------------------
func _hash() -> void:
	var md5 := FileAccess.get_md5(DIR + "/ref.txt")
	var sha := FileAccess.get_sha256(DIR + "/ref.txt")
	var size := FileAccess.get_size(DIR + "/ref.txt")
	var text := FileAccess.get_file_as_string(DIR + "/ref.txt")
	var answer := str(store.call("kotlin_hash", DIR, md5, sha, size, text))
	_check(answer == "exists=true text=true md5=true sha256=true size=true",
		"the language's whole-file helpers disagree with the engine's own digests: %s" % answer)
	print("FIO_HASH ", answer)

# --- 1.9 a failed open answers null and leaves the reason in the static slot (shared) ----------------------------
# FileAccess::open is SILENT on failure (core/io/file_access.cpp:160-185 unrefs, :187-195 records
# last_file_open_error); DirAccess::open prints only when create_for_path fails, and a missing directory returns
# nullptr silently (core/io/dir_access.cpp:236-248, :250-258). So this cell asks for zero engine diagnostics.
func _missing() -> void:
	var file = FileAccess.open(DIR + "/absent.txt", FileAccess.READ)
	var file_err := FileAccess.get_open_error()
	var folder = DirAccess.open(DIR + "/absent_dir")
	var dir_err := DirAccess.get_open_error()
	_check(file == null, "the engine opened a file that is not there")
	_check(folder == null, "the engine opened a directory that is not there")
	var answer := str(store.call("kotlin_missing", DIR, file_err, dir_err))
	_check(answer == "file_null=true file_err=true dir_null=true dir_err=true",
		"the language's failed-open answers differ from the engine's own: %s" % answer)
	print("FIO_MISSING ", answer)

# --- 1.9 directories: a manual walk and the listing helpers, against the driver's own walk (shared) --------------
# get_next is bound to DirAccess::_get_next, which skips navigational and hidden entries
# (core/io/dir_access.cpp:642, :604-608), and _get_contents SORTS (:588-602), so the listing is deterministic.
func _dir() -> void:
	var ref := DirAccess.open(DIR + "/refsub")
	_check(ref != null, "the driver could not open its own reference directory")
	if ref == null:
		return
	var current := ref.current_is_dir()
	ref.list_dir_begin()
	var walk := ""
	var entry := ref.get_next()
	while entry != "":
		if walk != "":
			walk += ","
		walk += entry + "=" + str(ref.current_is_dir())
		entry = ref.get_next()
	ref.list_dir_end()
	var files := _join(ref.get_files())
	var dirs := _join(ref.get_directories())
	var file_count := ref.get_files().size()
	var dir_count := ref.get_directories().size()
	var answer := str(store.call("kotlin_dir", DIR, files, dirs, file_count, dir_count, walk, current))
	_check(answer == "made=0 current=true walk=true files=true dirs=true count=true inner=true static=true exists=true",
		"the language's directory channel disagrees with the engine's own answer: %s" % answer)
	print("FIO_DIR ", answer)

# --- 1.9 copy, rename and remove through the static absolute helpers (shared) ------------------------------------
func _mutate() -> void:
	var answer := str(store.call("kotlin_dir_mutate", DIR))
	_check(answer == "copied=0 has_copy=true renamed=0 has_new=true old_gone=true removed=0 gone=true source=true",
		"the language's copy/rename/remove channel disagrees with the engine's own answer: %s" % answer)
	print("FIO_MUTATE ", answer)

# --- 1.9 save a Resource and load it back bypassing the cache (shared) -------------------------------------------
func _save() -> void:
	var answer := str(store.call("kotlin_res_save", DIR, "fio-checkpoint"))
	_check(answer == "saved=0 exists=true name=true distinct=true",
		"the language's save/load round trip disagrees with the engine's own answer: %s" % answer)
	print("FIO_SAVE ", answer)

# --- 1.9 resource metadata, read by the driver from the file just saved (shared) ---------------------------------
# The uid is generated per save, so it is read here and handed in rather than printed or predicted.
func _meta() -> void:
	var path := DIR + "/res.tres"
	var type := ResourceLoader.get_resource_type(path)
	var uid := ResourceLoader.get_resource_uid(path)
	var exts := ResourceLoader.get_recognized_extensions_for_type("Resource").size()
	var deps := ResourceLoader.get_dependencies(path).size()
	_check(type == "Resource", "the saved resource's type is %s want=Resource" % type)
	var answer := str(store.call("kotlin_res_meta", DIR, type, uid, exts, deps))
	_check(answer == "type=true uid=true exts=true deps=true",
		"the language's resource-metadata channel disagrees with the engine's own answer: %s" % answer)
	print("FIO_META ", answer)

# --- 1.9 cache modes by engine object identity, against the driver's own resource (shared) -----------------------
# The scripting ResourceLoader/ResourceSaver are the core_bind wrappers (core/core_bind.cpp:78-84 load, :123-131
# has_cached/get_cached_ref, :181-183 save), which delegate to ::ResourceLoader/::ResourceSaver.
# REPLACE does NOT mint a new object: the text loader reuses the cached instance and resets it
# (scene/resources/resource_format_text.cpp:713-717), and ResourceLoader keeps the old one and copies into it
# (core/io/resource_loader.cpp:582-594 -> Resource::copy_from, core/io/resource.cpp:234-261, which copies every
# STORAGE property except resource_path). So the identity survives, the CONTENT is replaced, and the handle the
# caller already held sees the new name. IGNORE bypasses the cache and answers a different object.
# ResourceSaver::save only touches the path under FLAG_CHANGE_PATH (core/io/resource_saver.cpp:121-144), so
# overwriting the file leaves the cache alone.
func _cache() -> void:
	var path := DIR + "/ref.tres"
	var first := Resource.new()
	first.resource_name = "fio-first"
	_check(ResourceSaver.save(first, path) == OK, "the driver could not save its own reference resource")
	var a := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_REUSE)
	var b := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_REUSE)
	_check(a != null and b != null, "the driver could not load its own reference resource")
	if a == null or b == null:
		return
	var reuse := a.get_instance_id() == b.get_instance_id()
	var cached := ResourceLoader.has_cached(path)
	var held := ResourceLoader.get_cached_ref(path)
	var ref_ok := held != null and held.get_instance_id() == a.get_instance_id()
	var second := Resource.new()
	second.resource_name = "fio-second"
	_check(ResourceSaver.save(second, path) == OK, "the driver could not overwrite its own reference resource")
	var c := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_REPLACE)
	var replace_id := c != null and c.get_instance_id() == a.get_instance_id()
	var replace_name := c != null and c.resource_name == "fio-second"
	var renamed := a.resource_name == "fio-second"
	var d := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var ignore := d != null and d.get_instance_id() != a.get_instance_id()
	var answer := str(store.call("kotlin_res_cache", DIR, "fio-second", reuse, cached, ref_ok, replace_id,
		replace_name, renamed, ignore))
	_check(answer == "reuse=true cached=true ref=true replace_id=true replace_name=true renamed=true ignore=true saved=0",
		"the language's cache-mode channel disagrees with the engine's own answer: %s" % answer)
	print("FIO_CACHE ", answer)

# --- 1.9 the wrong type is refused and the right one accepted (shared) -------------------------------------------
# C# Load<PackedScene> hard-casts and throws InvalidCastException, which its store catches; Kotlin's generated
# asPackedSceneOrNull asks the engine's class test and answers null. Same observable, different mechanism.
func _cast() -> void:
	var answer := str(store.call("kotlin_cast", DIR))
	_check(answer == "null=true right=true",
		"the language's typed resource load did not refuse the wrong type and accept the right one: %s" % answer)
	print("FIO_CAST ", answer)

func _join(values: PackedStringArray) -> String:
	var out := ""
	for value in values:
		if out != "":
			out += ","
		out += value
	return out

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
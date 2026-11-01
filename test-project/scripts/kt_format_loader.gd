extends ResourceFormatLoader

# Second-level bypass probe (spec §8 6.4), written in GDScript on purpose.
#
# The question this batch answers is an *engine* question — can a `ResourceFormatLoader` that a script
# supplies recognize a `.kt` on disk, hand back a real `Script` resource, and have `ResourceLoader`
# treat it as a cached, path-addressable resource? Writing the loader in GDScript isolates that from
# our own binding gaps (Variant/object marshalling, `get_virtual_func` tables), so a green run here
# means the next batch only has to port a mechanism that already works.
#
# Every callback records itself, so the driver can read back *which* virtuals the engine actually asks
# for and in what order — that sequence is the specification for the Kotlin version.

const EXTENSION := "kt"
const RESOURCE_TYPE := "Script"

var calls := {}
var order := []
var last_load_path := ""
var load_instances := 0
var bind_refusals := 0

func _bump(name: String) -> void:
	calls[name] = int(calls.get(name, 0)) + 1
	order.append(name)

func stats() -> String:
	var keys: Array = calls.keys()
	keys.sort()
	var counts := []
	for k in keys:
		counts.append("%s:%d" % [k, calls[k]])
	return "counts=" + ",".join(counts) + " order=" + ",".join(order.slice(0, 12))

func _get_recognized_extensions() -> PackedStringArray:
	_bump("_get_recognized_extensions")
	return PackedStringArray([EXTENSION])

func _recognize_path(path: String, type: StringName) -> bool:
	_bump("_recognize_path")
	return path.get_extension() == EXTENSION

func _handles_type(type: StringName) -> bool:
	_bump("_handles_type")
	return type == StringName(RESOURCE_TYPE) or type == StringName("Resource")

func _get_resource_type(path: String) -> String:
	_bump("_get_resource_type")
	if path.get_extension() == EXTENSION:
		return RESOURCE_TYPE
	return ""

func _exists(path: String) -> bool:
	_bump("_exists")
	return FileAccess.file_exists(path)

func _load(path: String, original_path: String, use_sub_threads: bool, cache_mode: int) -> Variant:
	_bump("_load")
	last_load_path = path
	load_instances += 1
	# The payload this probe stands in for: a compiled Kotlin script class. `KotlinScript.new()` is the
	# same construction spike 3 attaches with, so a green run proves the loader path produces a script
	# the rest of the language layer already accepts.
	var script := KotlinScript.new()
	if script == null:
		return ERR_CANT_OPEN
	# A script object carries no class of its own: `KotlinScript.new()` has no path, so the binding cannot
	# resolve a table until something tells it which one. This probe loads by path, so it binds by path —
	# the same registry the Kotlin loader uses. An unresolvable path returns an error instead of an object,
	# because an unbound script answers "no methods" and would mount nothing onto the node.
	if not script.kotlin_bind_path(path):
		bind_refusals += 1
		return ERR_CANT_OPEN
	# An INT return is read as an error code by `ResourceFormatLoader::load` (resource_loader.cpp:168),
	# so only a real object means success here.
	return script

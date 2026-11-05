extends Node

# P1-12 — what the engine answers for script paths after a source was added, renamed or deleted.
#
# `dev.py verify-path-lifecycle` rebuilds between runs and passes the expectation in GODOT_KOTLIN_PATH_EXPECT as
# `path=Class;path=-`: a class name means the path must exist, load as a KotlinScript and mount an instance whose
# `kotlin_state` names that class; `-` means the path must not exist for the engine (no deployed copy, no registry
# entry). No load is attempted for a `-` path, so this scene prints no engine error.

var failures := 0

func _ready() -> void:
	var spec := OS.get_environment("GODOT_KOTLIN_PATH_EXPECT")
	_check(spec != "", "no GODOT_KOTLIN_PATH_EXPECT given")
	for item in spec.split(";", false):
		var parts := item.split("=")
		var path := parts[0]
		var want := parts[1] if parts.size() > 1 else "-"
		var on_disk := FileAccess.file_exists(path)
		var exists := ResourceLoader.exists(path)
		if want == "-":
			_check(not exists, "%s still exists for the engine" % path)
			_check(not on_disk, "%s still has a deployed copy" % path)
			print("PATH_ABSENT ", path)
			continue
		_check(exists and on_disk, "%s exists=%s on_disk=%s, expected both" % [path, exists, on_disk])
		var script = ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
		_check(script != null and script.get_class() == "KotlinScript", "%s loaded as %s" % [path, str(script)])
		if script == null:
			continue
		var holder := Resource.new()
		holder.set_script(script)
		var state := str(holder.call("kotlin_state"))
		_check(state.contains("script=" + want), "%s mounted %s, expected class %s" % [path, state, want])
		print("PATH_PRESENT ", path, " ", state)
		holder = null
		script = null
	print("PATH_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("PATH_FAIL ", detail)

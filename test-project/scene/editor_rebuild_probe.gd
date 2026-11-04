extends Node

# One process, two file generations — the live half of B7a (matrix 4.5 and the 4.6 cells).
#
# `dev.py verify-editor-rebuild` starts this scene in a process that has already mapped the OLD binding library, then
# replaces the deployed file underneath it by atomic rename. The scene samples the same cells repeatedly and prints
# them; the judgement lives here rather than in a log scan for one reason: the claim is that a live process does not
# change, and only the process itself can compare its last sample with its first.
#
# `GODOT_KOTLIN_REBUILD_STATE` names which side of the boundary the process started on, because the two sides have
# opposite expectations and share this one scene:
#   `before` — old image mapped, new `.kt` already on disk: the new method must be unreachable, the new script path
#              must be on disk yet still not resolvable (B6b: `_exists` answers from the compiled registry), and no
#              cell may move across the replacement.
#   `after`  — a fresh process on the new image: every one of those answers the other way.
# The values asserted come from the environment, so the scene does the checking and Python decides what was owed.

const SAMPLE_EVERY := 30
const TOTAL_FRAMES := 600
const PLAYER_PATH := "res://scripts/player.kt"
const LATE_PATH := "res://scripts/late_probe.kt"
const LATE_METHOD := "kotlin_late_method"

var probe_result := preload("res://scene/probe_result.gd")

var actor: Node2D
var frames := 0
var samples := 0
var failures := 0
var load_unbound := 0
var expected_ping := ""
var expected_late := ""
var expected_path := ""
var first_rest := ""
var last_bumps := ""


func _ready() -> void:
	var state := OS.get_environment("GODOT_KOTLIN_REBUILD_STATE")
	expected_ping = OS.get_environment("GODOT_KOTLIN_EXPECT_PING")
	expected_late = "present" if state == "after" else "absent"
	expected_path = "registered" if state == "after" else "unregistered"
	print("REBUILD_STATE=", state, " pid=", OS.get_process_id(), " expect_late_method=", expected_late,
		" expect_late_path=", expected_path)
	actor = Node2D.new()
	var script: Script = load(PLAYER_PATH)
	if script == null:
		_fail("player.kt did not load in a process that is supposed to run it")
		_probe_finish()
		return
	actor.set_script(script)
	add_child(actor)
	_sample("ready")
	var flag := OS.get_environment("GODOT_KOTLIN_REBUILD_READY")
	if flag != "":
		# The handoff the driver watches. Godot's stdout is fully buffered whenever it is not a terminal, so the
		# harness cannot see this first sample go past; the file is the only signal that says "the process is
		# ticking and has not seen the new library yet", which is when the mid-run deploy has to land.
		if FileAccess.open(flag, FileAccess.WRITE) == null:
			_fail("could not write the ready flag to " + flag)


func _process(_delta: float) -> void:
	frames += 1
	if frames % SAMPLE_EVERY == 0:
		_sample("frame")
	if frames >= TOTAL_FRAMES:
		# Stop before the last read so `probe_result.finish`'s own frames cannot re-enter this scene.
		set_process(false)
		_late_check()
		_probe_finish()


func _cells() -> String:
	var ping: String = actor.call("kotlin_ping")
	var late: bool = actor.has_method(LATE_METHOD)
	var disk: bool = FileAccess.file_exists(LATE_PATH)
	var registered: bool = ResourceLoader.exists(LATE_PATH)
	# `kotlin_bump` answers its own counter line, so the cell carries the number and not the label twice.
	return "ping=%s late_method=%s late_disk=%s late_registered=%s bumps=%s" % [
		ping, late, disk, registered, _bumps_of(actor.call("kotlin_bump", 1))]


func _bumps_of(answer: String) -> String:
	return answer.substr("bumps=".length()) if answer.begins_with("bumps=") else answer


func _sample(label: String) -> void:
	var cells := _cells()
	var bumps := _bump(cells)
	var rest := cells.replace("bumps=" + bumps, "bumps=+")
	samples += 1
	print("REBUILD_SAMPLE ", label, " frame=", frames, " ", cells)
	if first_rest == "":
		first_rest = rest
		_expect(cells)
	elif rest != first_rest:
		_fail("a cell moved inside one live process: " + first_rest + " -> " + rest)
	elif last_bumps != "" and int(bumps) != int(last_bumps) + 1:
		_fail("the live instance's own counter did not advance by one: " + last_bumps + " -> " + bumps)
	last_bumps = bumps


func _late_check() -> void:
	if actor == null or not is_instance_valid(actor):
		_fail("the live instance was not there at the end of the run")
		return
	var loaded: Resource = load(LATE_PATH)
	if expected_path == "registered":
		if loaded == null:
			_fail("the new script path is registered in this image but did not load")
		else:
			var holder := Node2D.new()
			holder.set_script(loaded)
			add_child(holder)
			var answer: String = holder.call("kotlin_late_ping")
			var on_player: String = actor.call(LATE_METHOD)
			print("REBUILD_LATE_LOADED=", answer, " player_answer=", on_player)
			if answer != "late-from-late-probe":
				_fail("the late script loaded but answered " + answer)
			if on_player != "late-on-player":
				_fail("the new method on the player answered " + on_player)
			holder.free()
	elif loaded != null:
		_fail("an unregistered path loaded anyway: " + LATE_PATH)
	else:
		load_unbound += 1
		print("REBUILD_LATE_REFUSED load_unbound=", load_unbound)


func _expect(cells: String) -> void:
	if not cells.contains("ping=" + expected_ping):
		_fail("kotlin_ping answered " + cells + ", expected ping=" + expected_ping)
	if expected_late == "present" and not cells.contains("late_method=true"):
		_fail("the new method is not reachable in a process on the new image: " + cells)
	if expected_late == "absent" and not cells.contains("late_method=false"):
		_fail("a method the mapped image never compiled is reachable: " + cells)
	if not cells.contains("late_disk=true"):
		_fail("the new source is not on disk, so the refusal below would prove nothing: " + cells)
	if expected_path == "registered" and not cells.contains("late_registered=true"):
		_fail("the registry does not know a path this image compiled: " + cells)
	if expected_path == "unregistered" and not cells.contains("late_registered=false"):
		_fail("the old registry answered for a path it never recorded: " + cells)


func _bump(cells: String) -> String:
	var start := cells.find("bumps=")
	return "" if start < 0 else cells.substr(start + "bumps=".length()).split(" ")[0]


func _fail(message: String) -> void:
	failures += 1
	print("REBUILD_FAIL ", message)


func _probe_finish() -> void:
	print("REBUILD_RESULT failures=", failures, " samples=", samples, " load_unbound=", load_unbound)
	probe_result.finish(get_tree(), "editor_rebuild_probe", failures)

extends Node

# P3-3/P3-4 — the game the editor runs while the build panel builds. It records, per process, whether the library
# it loaded knows the loop probe's script (P3-4 adds that script with a build while this game is running), so a
# restart can be told apart from a process that kept the old image.

func _ready() -> void:
	var state := "absent"
	if ResourceLoader.exists("res://scripts/tmp_loop_probe.kt"):
		var script = load("res://scripts/tmp_loop_probe.kt")
		var probe = script.new() if script != null else null
		state = str(probe.call("kotlin_version")) if probe != null else "unbound"
		if probe != null:
			probe.free()
	var log := FileAccess.open("user://editor-loop-game.txt", FileAccess.READ_WRITE)
	if log == null:
		log = FileAccess.open("user://editor-loop-game.txt", FileAccess.WRITE)
	log.seek_end()
	log.store_line("pid=%d loop=%s" % [OS.get_process_id(), state])
	log.close()
	print("EDITOR_BUILD_GAME started pid=", OS.get_process_id(), " loop=", state)

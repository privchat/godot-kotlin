extends Node

const FIXTURE := "res://scripts/kotlin_movie_capture.kt"
var writer: MovieWriter

func _ready() -> void:
	var script := load(FIXTURE) as Script
	if script == null or not script.can_instantiate():
		push_error("MovieWriter script was unavailable at autoload startup.")
		get_tree().quit(1)
		return
	writer = script.new() as MovieWriter
	if writer == null:
		push_error("Could not instantiate the script MovieWriter.")
		get_tree().quit(1)
		return
	MovieWriter.add_writer(writer)
	print("SCRIPT_CAPTURE_REGISTER path_available=", not Engine.get_write_movie_path().is_empty())
	if "--discard-writer" in OS.get_cmdline_user_args():
		writer.free()
		writer = null
		print("SCRIPT_CAPTURE_DISCARDED true")

func discard_active() -> void:
	if is_instance_valid(writer):
		var id := writer.get_instance_id()
		writer.free()
		writer = null
		print("SCRIPT_CAPTURE_ACTIVE_DISCARDED ", not is_instance_id_valid(id))

func _exit_tree() -> void:
	if is_instance_valid(writer):
		var id := writer.get_instance_id()
		writer.free()
		writer = null
		print("SCRIPT_CAPTURE_RELEASED ", not is_instance_id_valid(id))

extends Node

func _ready() -> void:
	var record := FileAccess.open("res://editor_play_record.txt", FileAccess.WRITE)
	if record == null:
		get_tree().quit(2)
		return
	record.store_string("%s|%s|%s" % [
		DisplayServer.get_name(), scene_file_path, ",".join(OS.get_cmdline_user_args())])
	record.close()

	var requested_breakpoint := "reached"
	get_tree().quit(0 if requested_breakpoint == "reached" else 2)

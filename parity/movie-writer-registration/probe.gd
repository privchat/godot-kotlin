extends SceneTree

func _initialize() -> void:
	var add := ClassDB.class_has_method(&"MovieWriter", &"add_writer", true)
	var remove := ClassDB.class_has_method(&"MovieWriter", &"remove_writer", true)
	var find := ClassDB.class_has_method(&"MovieWriter", &"find_writer_for_file", true)
	var methods: Array[Dictionary] = ClassDB.class_get_method_list(&"MovieWriter", true)
	var hooks := 0
	for method in methods:
		if str(method.name) in ["_get_audio_mix_rate", "_get_audio_speaker_mode", "_handles_file", "_get_supported_extensions", "_write_begin", "_write_frame", "_write_end"]:
			hooks += 1
	print("MOVIE_WRITER_SURFACE registered_add=", add, " registered_remove=", remove,
		" registered_find=", find, " virtual_hooks=", hooks)
	quit(0 if add and not remove and not find and hooks == 7 else 1)

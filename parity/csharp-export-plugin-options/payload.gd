extends Node

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var mode := args[0] if args.size() == 2 else ""
	var expected := args[1] if args.size() == 2 else ""
	var marker := "res://publication/options.txt"
	var actual := FileAccess.get_file_as_string(marker) if FileAccess.file_exists(marker) else ""
	var debug_feature := OS.has_feature("publication_debug")
	var release_feature := OS.has_feature("publication_release")
	var features := debug_feature == (mode == "debug") and release_feature == (mode == "release")
	var passed := mode in ["none", "debug", "release"] and actual == expected and features
	print("PLUGIN_OPTIONS_PRODUCT matched=", passed)
	get_tree().quit(0 if passed else 1)

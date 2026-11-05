extends Node

# P5-7 (NEXT_TODO line 56) — same shape as P2-12 for the .kt saver (matrix 3.1): a user scene that registers its own KotlinFormatSaver and quits without removing it: the exact state a
# failed GDScript function leaves behind (phase1l before its cleanup, P2-11's first run). The engine still holds the
# loader at shutdown, after this extension has unregistered its classes. The process has to exit cleanly anyway.

func _ready() -> void:
	var loader = KotlinFormatSaver.new()
	ResourceSaver.add_resource_format_saver(loader)
	print("LEAKED_SAVER registered=", loader != null)
	# Deliberately no remove_resource_format_saver and no cleanup.
	print("LEAKED_SAVER_RESULT failures=0")
	get_tree().quit(0)

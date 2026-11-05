extends Node

# P2-12 — a user scene that registers its own KotlinFormatLoader and quits without removing it: the exact state a
# failed GDScript function leaves behind (phase1l before its cleanup, P2-11's first run). The engine still holds the
# loader at shutdown, after this extension has unregistered its classes. The process has to exit cleanly anyway.

func _ready() -> void:
	var loader = KotlinFormatLoader.new()
	ResourceLoader.add_resource_format_loader(loader)
	print("LEAKED_LOADER registered=", loader != null)
	# Deliberately no remove_resource_format_loader and no cleanup.
	print("LEAKED_LOADER_RESULT failures=0")
	get_tree().quit(0)

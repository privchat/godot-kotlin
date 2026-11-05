extends Node

# P3-3 — the game the editor runs while the build panel builds; it only has to stay alive until the editor stops it.

func _ready() -> void:
	print("EDITOR_BUILD_GAME started pid=", OS.get_process_id())

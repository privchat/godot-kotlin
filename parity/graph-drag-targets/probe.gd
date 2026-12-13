extends SceneTree

const FIXTURE := "res://scripts/kotlin_graph_drag_targets.kt"

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var ok := await preload("res://drag.gd").new().run(root, FIXTURE,
		OS.get_environment("GRAPH_DRAG_TARGET_LOGS"), "--expect-stale" in OS.get_cmdline_user_args())
	quit(0 if ok else 1)

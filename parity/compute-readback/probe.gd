extends SceneTree

const FIXTURE := "res://scripts/kotlin_compute_readback.kt"


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var passed := preload("res://compute.gd").new().run(root, FIXTURE)
	if passed and "--dual-draw" in OS.get_cmdline_user_args():
		passed = load("res://dual_draw.gd").new().run(root, load(FIXTURE))
	quit(0 if passed else 1)

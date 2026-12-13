extends SceneTree

const FIXTURE := "res://scripts/kotlin_compute_readback.kt"


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var passed := preload("res://compute.gd").new().run(root, FIXTURE)
	quit(0 if passed else 1)

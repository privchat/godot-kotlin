extends SceneTree

const FIXTURE := "res://scripts/kotlin_texture_mip_readback.kt"


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var passed := preload("res://mips.gd").new().run(root, FIXTURE)
	quit(0 if passed else 1)

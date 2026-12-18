extends SceneTree

const FIXTURE := "res://scripts/kotlin_texture_mip_readback.kt"


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var passed := preload("res://mips.gd").new().run(root, FIXTURE)
	var extended := preload("res://mips.gd").new().run(root, FIXTURE, true)
	preload("res://tail_pair.gd").run_pairs(root)
	quit(0 if passed and extended else 1)

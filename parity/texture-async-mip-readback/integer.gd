extends SceneTree

func _initialize() -> void:
	call_deferred("exercise")

func exercise() -> void:
	var probe := load("res://mips.gd").new() as RefCounted
	var passed: bool = probe.run(root, "res://scripts/kotlin_texture_mip_readback.kt", true, probe.integer_cases())
	quit(0 if passed else 1)

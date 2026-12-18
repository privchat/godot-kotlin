extends SceneTree

func _initialize() -> void:
	call_deferred("exercise")

func exercise() -> void:
	var probe := load("res://mips.gd").new() as RefCounted
	var passed: bool = probe.run(root, "res://scripts/kotlin_texture_mip_readback.kt", true, probe.channel_cases("--normalized" in OS.get_cmdline_user_args()))
	quit(0 if passed else 1)

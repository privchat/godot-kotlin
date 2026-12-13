extends SceneTree

const FIXTURE := "res://scripts/kotlin_rd_volume_readback.kt"


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var probe := preload("res://readback.gd").new()
	var passed := await probe.run(root, FIXTURE, OS.get_environment("RD_PARTIAL_LOGS"),
			"--expect-missing-partial-mips" in OS.get_cmdline_user_args())
	quit(0 if passed else 1)

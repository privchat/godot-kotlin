extends SceneTree

func _initialize() -> void:
	probe.call_deferred()

func probe() -> void:
	var workflow := preload("res://scene/graph_port_workflow.gd").new()
	var passed: bool = await workflow.run(root, load("res://scripts/kotlin_graph_lines.kt"))
	quit(0 if passed else 1)

extends Node

# P3-1 — the game half of the editor workflow: the scene editors A and B saved and reopened is instanced at run time;
# its Kotlin instances must carry the edited values, and the connection made in the editor must call the Kotlin method.

var failures := 0

func _ready() -> void:
	var packed = load("res://scene/editor_workflow.tscn")
	_check(packed != null, "the editor-saved scene does not load")
	if packed == null:
		_done()
		return
	var scene = packed.instantiate()
	add_child(scene)
	await get_tree().process_frame
	var player = scene.get_node("Player")
	var holder = scene.get_node("Holder")
	var p_state := str(player.call("kotlin_state"))
	var h_state := str(holder.call("kotlin_state"))
	print("EDITOR_WORKFLOW_RUN player=", p_state)
	print("EDITOR_WORKFLOW_RUN holder=", h_state)
	_check(p_state.contains("speed=7.5 lives=9") and player.get("title") == "Hero", "the player did not start with the edited values")
	_check(int(holder.call("kotlin_target_id")) == player.get_instance_id(), "the holder's target is not the player")
	_check(int(holder.call("kotlin_style_id")) != 0, "the holder's style resource did not arrive")
	_check(holder.get("queue") == [1, 2, 3], "the holder's queue is %s" % str(holder.get("queue")))
	var item = holder.get("style")
	_check(item is Resource and item.resource_path == "res://scene/editor_workflow_item.tres" and str(item.call("kotlin_describe")) == "shield:4",
		"the external KotlinItem the editor assigned did not load: %s" % str(item))
	player.call("kotlin_damaged", 5)
	var after := str(holder.call("kotlin_state"))
	_check(after.contains("hits=5 calls=1"), "the editor-made connection did not call kotlin_hit: %s" % after)
	scene.queue_free()
	await get_tree().process_frame
	_done()

func _done() -> void:
	print("EDITOR_WORKFLOW_RUN_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("EDITOR_WORKFLOW_RUN_FAIL ", detail)

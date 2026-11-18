extends Node

func _ready() -> void:
	var failures := 0
	var store := Node.new()
	store.set_script(load("res://scripts/boolean_choice_store.kt"))
	add_child(store)
	var expected := ["30:47:68:3:LR", "30:47:68:3:RR", "34:47:68:3:LR", "30:43:56:3:RR"]
	for n in range(4):
		var result: String = str(store.call("kotlin_choice", n))
		print("BOOLEAN_CHOICE n=", n, " result=", result)
		if result != expected[n]:
			failures += 1
			print("BOOLEAN_CHOICE_FAIL n=", n, " expected=", expected[n], " actual=", result)
	print("BOOLEAN_CHOICE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "boolean_choice_probe", failures)

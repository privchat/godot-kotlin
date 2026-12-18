extends Node

const STORE := "res://scripts/break_store.kt"

func _table(outer: int, inner: int) -> Array:
	return [EngineDebugger.is_breakpoint(outer, STORE), EngineDebugger.is_breakpoint(inner, STORE),
		EngineDebugger.is_breakpoint(1, STORE)]

func _ready() -> void:
	var outer := -1
	var inner := -1
	var lines := FileAccess.get_file_as_string(STORE).split("\n")
	for row in lines.size():
		if lines[row].contains("fun kotlin_outer("):
			outer = row + 1
		if lines[row].contains("fun kotlin_inner("):
			inner = row + 1
	await get_tree().create_timer(0.25).timeout
	EngineDebugger.send_message("hbprobe:tables", ["before", _table(outer, inner)])
	var store = Node.new() if EngineDebugger.is_breakpoint(inner, STORE) else load(STORE).new()
	var receiver = store
	if store is Node:
		store.set_script(load(STORE))
		receiver = Node.new()
		receiver.set_script(load(STORE))
		receiver.label = "nested"
		receiver.hits = 12
		EngineDebugger.send_message("hbprobe:owners", [store.get_instance_id(), receiver.get_instance_id()])
	var hook := func(value): return receiver.call("kotlin_inner", value)
	var answer: String = store.call("kotlin_outer", "headless", 4, hook)
	if receiver != store:
		if receiver.hits != 16 or store.hits != 4:
			answer = "unexpected member mutation"
		receiver.free()
	store.free()
	await get_tree().create_timer(0.1).timeout
	EngineDebugger.send_message("hbprobe:tables", ["after", _table(outer, inner)])
	var state: String = KotlinScript.new().probe_state()
	var live := int(state.get_slice("instances_alive=", 1).get_slice(" ", 0))
	EngineDebugger.send_message("hbprobe:done", [answer, DisplayServer.get_name(), live])
	await get_tree().create_timer(0.3).timeout
	get_tree().quit()

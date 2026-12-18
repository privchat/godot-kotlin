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
	var kind := OS.get_environment("GODOT_KOTLIN_PROBE_OWNER")
	var tracked := []
	var answer := _exercise(kind, tracked)
	await get_tree().create_timer(0.1).timeout
	EngineDebugger.send_message("hbprobe:tables", ["after", _table(outer, inner)])
	var state: String = KotlinScript.new().probe_state()
	var live := int(state.get_slice("instances_alive=", 1).get_slice(" ", 0))
	var released := tracked.size() == 2 and tracked.all(func(item): return item.get_ref() == null)
	EngineDebugger.send_message("hbprobe:done", [answer, DisplayServer.get_name(), live, kind, released])
	await get_tree().create_timer(0.3).timeout
	get_tree().quit()

func _exercise(kind: String, tracked: Array) -> String:
	if kind not in ["Object", "RefCounted", "Node"]:
		return "unexpected owner type"
	var store = ClassDB.instantiate(kind)
	var receiver = ClassDB.instantiate(kind)
	for target in [store, receiver]:
		tracked.append(weakref(target))
		target.set_script(load(STORE))
		target.hits = 99
		target.set_script(null)
		target.set_script(load(STORE))
	receiver.label = "nested"
	receiver.hits = 12
	EngineDebugger.send_message("hbprobe:owners", [store.get_instance_id(), receiver.get_instance_id()])
	var hook := func(value): return receiver.call("kotlin_inner", value)
	var answer: String = store.call("kotlin_outer", "headless", 4, hook)
	if receiver.hits != 16 or store.hits != 4:
		answer = "unexpected member mutation"
	if kind != "RefCounted":
		receiver.free()
		store.free()
	return answer

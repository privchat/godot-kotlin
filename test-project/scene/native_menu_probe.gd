extends Node

# P5-158 — matrix 1.2/1.3: the six generated Callable reads that need a real macOS display server, run in a window
# (never headless). Each callback is set through the engine's public setter and read back from Kotlin as a kept copy:
# empty before it is set, held (the copy calls what was set), replaced on the engine side (the old copy still calls the
# old lambda, a fresh read calls the new one), expired (a node-bound callback whose node was freed is invalid), and
# released (true once, then false). The held-Callable ledger must balance at the end.

var failures := 0
var calls := []

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("MENU_FAIL ", detail)

func _held_live() -> float:
	var state := str(KotlinScript.new().probe_state())
	return float(state.get_slice("cb_held_live=", 1).get_slice(" ", 0).get_slice("]", 0))

func _ready() -> void:
	DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_MOUSE_PASSTHROUGH, true)
	await get_tree().process_frame
	var display := DisplayServer.get_name()
	var ds_menu := DisplayServer.has_feature(DisplayServer.FEATURE_GLOBAL_MENU)
	var nm_menu := NativeMenu.has_feature(NativeMenu.FEATURE_GLOBAL_MENU)
	print("MENU_DISPLAY name=", display, " ds_global_menu=", ds_menu, " native_menu=", nm_menu, " window=", DisplayServer.window_get_size())
	_check(display == "macOS" and ds_menu and nm_menu, "not a real macOS display server with a global menu: %s %s %s" % [display, ds_menu, nm_menu])
	var store := Node.new()
	store.set_script(load("res://scripts/menu_store.kt"))
	add_child(store)
	var before := _held_live()
	var root := "_dock"
	var ds_idx := DisplayServer.global_menu_add_item(root, "Kotlin probe item", Callable(), Callable())
	var rid := NativeMenu.create_menu()
	var nm_idx := NativeMenu.add_item(rid, "Kotlin probe native", Callable(), Callable())
	var setters := {
		"ds_item": func(cb): DisplayServer.global_menu_set_item_callback(root, ds_idx, cb),
		"ds_key": func(cb): DisplayServer.global_menu_set_item_key_callback(root, ds_idx, cb),
		"nm_item": func(cb): NativeMenu.set_item_callback(rid, nm_idx, cb),
		"nm_key": func(cb): NativeMenu.set_item_key_callback(rid, nm_idx, cb),
		"nm_open": func(cb): NativeMenu.set_popup_open_callback(rid, cb),
		"nm_close": func(cb): NativeMenu.set_popup_close_callback(rid, cb),
	}
	for kind in setters:
		var idx: int = ds_idx if kind.begins_with("ds_") else nm_idx
		var set_cb: Callable = setters[kind]
		var empty := str(store.call("kotlin_hold", kind, root, rid, idx))
		set_cb.call(func(v): calls.append("%s:old:%s" % [kind, v]))
		var held := str(store.call("kotlin_hold", kind, root, rid, idx))
		var ran_old: bool = store.call("kotlin_call_held", kind, 1)
		set_cb.call(func(v): calls.append("%s:new:%s" % [kind, v]))
		var ran_old_again: bool = store.call("kotlin_call_held", kind, 2)
		var fresh := str(store.call("kotlin_call_fresh", kind, root, rid, idx, 3))
		var target := Node.new()
		set_cb.call(Callable(target, "get_name"))
		var rebound := str(store.call("kotlin_hold", kind, root, rid, idx))
		target.free()
		var expired_valid: bool = store.call("kotlin_valid", kind)
		var released := str(store.call("kotlin_release", kind))
		var mine := calls.filter(func(c): return c.begins_with(kind + ":"))
		print("MENU_CASE ", kind, " empty=", empty, " | ", held, " | old=", ran_old, "/", ran_old_again, " | ", fresh, " | ", rebound,
			" | expired_valid=", expired_valid, " | ", released, " calls=", mine)
		_check(empty == "null", "%s: the unset callback read %s" % [kind, empty])
		_check(held == "held retained=true valid=true" and ran_old and ran_old_again, "%s: the held copy %s ran %s/%s" % [kind, held, ran_old, ran_old_again])
		_check(fresh == "fresh_ran=true fresh_released=true", "%s: the fresh read after the replacement answered %s" % [kind, fresh])
		_check(mine == ["%s:old:1" % kind, "%s:old:2" % kind, "%s:new:3" % kind], "%s: the copies called %s" % [kind, str(mine)])
		_check(rebound == "held retained=true valid=true" and not expired_valid, "%s: the node-bound copy %s stayed valid=%s after its node was freed" % [kind, rebound, expired_valid])
		_check(released == "released=true again=false", "%s: release answered %s" % [kind, released])
		set_cb.call(Callable())
	DisplayServer.global_menu_remove_item(root, ds_idx)
	NativeMenu.free_menu(rid)
	var after := _held_live()
	print("MENU_LEDGER cb_held_live ", before, " -> ", after, " state=", store.call("kotlin_state"))
	_check(after == before, "held Callables leaked: %s -> %s" % [before, after])
	store.free()
	print("MENU_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)

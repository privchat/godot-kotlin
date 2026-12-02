extends SceneTree

const KOTLIN := "res://addons/godot-kotlin/godot_kotlin.gdextension"
const PRIVCHAT := "res://addons/privchat/privchat.gdextension"

var client: Node
var callback_result := ""

func _initialize() -> void:
	_run.call_deferred()

func _exercise(note: String, times: int) -> void:
	var formatter := ClassDB.instantiate("PrivchatFlatBuffers") as RefCounted
	formatter.call("set_max_bytes", 4096)
	var limited := int(formatter.call("get_max_bytes")) == 4096
	var idle := not bool(client.call("is_initialized"))
	callback_result = "%s/%d/idle=%s/limited=%s" % [note, times, idle, limited]

func _run() -> void:
	var loaded := GDExtensionManager.get_loaded_extensions()
	var registered := loaded.has(KOTLIN) and loaded.has(PRIVCHAT) and ClassDB.class_exists("PrivchatNativeClient") and ClassDB.class_exists("PrivchatFlatBuffersSchema")
	var crossed := true
	var released := true
	for _run_index in range(3):
		var user_script: Script = load("res://scripts/debug_store.kt")
		client = ClassDB.instantiate("PrivchatNativeClient") as Node
		var script_owner: Object = user_script.new()
		if not client or not script_owner:
			quit(1)
			return
		root.add_child(client)
		await process_frame
		var state := String(script_owner.call("kotlin_state"))
		callback_result = ""
		var received := String(script_owner.call("debug_capture", Callable(self, "_exercise"), "privchat", 3))
		print("PRIVCHAT_KOTLIN_CALL state=", state, " received=", received, " callback=", callback_result)
		crossed = crossed and "label=debugstore count=7" in state and received == "fired=true note=privchat times=3" and callback_result == "privchat/3/idle=true/limited=true"
		var client_ref: WeakRef = weakref(client)
		var kotlin_ref: WeakRef = weakref(script_owner)
		client.call("shutdown")
		client.free()
		client = null
		script_owner.free()
		script_owner = null
		await process_frame
		released = released and client_ref.get_ref() == null and kotlin_ref.get_ref() == null
	print("PRIVCHAT_KOTLIN_COEXIST registered=", registered, " crossed=", crossed, " released=", released)
	quit(0 if registered and crossed and released else 1)

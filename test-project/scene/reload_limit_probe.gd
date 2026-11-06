extends Node

# P5-116 — matrix 4.6: whether a *running game* can swap the Kotlin library in place. The engine answers this, not
# the binding: `GDExtensionManager::reload_extension` (core/extension/gdextension_manager.cpp:161-176) fails with
# "GDExtensions can only be reloaded in an editor build." in an export template (no TOOLS_ENABLED) and with
# "GDExtension reloading is disabled." in a tools build that is not the editor — the flag is only set for the editor
# process (main/main.cpp:2213). So in-place code replacement exists in the editor (P5-16) and nowhere a game runs; this
# scene asks the engine directly, from inside the running game, and then shows the loaded library is untouched.

const LIBRARY := "res://addons/godot-kotlin/godot_kotlin.gdextension"

var failures := 0

func _ready() -> void:
	_check(GDExtensionManager.is_extension_loaded(LIBRARY), "the Kotlin extension is not loaded in this game")
	var status := GDExtensionManager.reload_extension(LIBRARY)
	print("RELOAD_LIMIT status=", status, " editor_hint=", Engine.is_editor_hint(), " template=", OS.has_feature("template"))
	_check(status == GDExtensionManager.LOAD_STATUS_FAILED, "a running game was allowed to reload the extension: status %d" % status)
	var store := Node.new()
	store.set_script(load("res://scripts/break_store.kt"))
	add_child(store)
	var state := str(store.call("kotlin_state"))
	print("RELOAD_LIMIT after=", state)
	_check(state.begins_with("script=BreakStore"), "the Kotlin library stopped answering after the refused reload: %s" % state)
	store.free()
	print("RELOAD_LIMIT_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "reload_limit_probe", failures)

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("RELOAD_LIMIT_FAIL ", detail)

extends SceneTree

const FIXTURE := "res://fixture.gdextension"
const KOTLIN := "res://addons/godot-kotlin/godot_kotlin.gdextension"

var failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var manager := Engine.get_singleton(&"GDExtensionManager")
	var before: PackedStringArray = manager.get_loaded_extensions()
	_check(before.has(KOTLIN) and not before.has(FIXTURE), "Kotlin started before native fixture")
	_check(_kotlin_call(), "Kotlin call before native load")

	var loaded: int = manager.load_extension(FIXTURE)
	_check(loaded == GDExtensionManager.LOAD_STATUS_OK, "native fixture loaded")
	if loaded == GDExtensionManager.LOAD_STATUS_OK:
		var both: PackedStringArray = manager.get_loaded_extensions()
		_check(both.has(KOTLIN) and both.has(FIXTURE) and both.size() == before.size() + 1, "both libraries listed")
		_check(manager.load_extension(FIXTURE) == GDExtensionManager.LOAD_STATUS_ALREADY_LOADED,
			"duplicate load refused")
		_check(_kotlin_call(), "Kotlin call while native fixture is loaded")
		_check(manager.unload_extension(FIXTURE) == GDExtensionManager.LOAD_STATUS_OK, "native fixture unloaded")
		_check(manager.get_loaded_extensions() == before, "original library list restored")
		_check(_kotlin_call(), "Kotlin call after native unload")

	print("NATIVE_COEXISTENCE_RESULT failures=", failures)
	quit(int(failures != 0))


func _kotlin_call() -> bool:
	var script := load("res://scripts/kotlin_item.kt") as Script
	if script == null or not script.can_instantiate():
		return false
	var item := script.new() as Resource
	return item != null and item.has_method(&"kotlin_describe") and item.call(&"kotlin_describe") == "item:1"


func _check(ok: bool, detail: String) -> void:
	if not ok:
		failures += 1
		print("NATIVE_COEXISTENCE_FAIL ", detail)

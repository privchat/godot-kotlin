@tool
extends EditorPlugin

const SLOT_A = "ParityTypedDock147A"
const SLOT_B = "ParityTypedDock147B"
const SECTION_A = "docks/" + SLOT_A
const SECTION_B = "docks/" + SLOT_B
const STATE_KEY = "workspace_state"
const PREFIX = "CSHARP_EDITOR_DOCK_LAYOUT_"

var first: EditorDock
var second: EditorDock
var phase := ""
var layout_applied := false


func _enter_tree() -> void:
	phase = OS.get_environment("GODOT_KOTLIN_DOCK_LAYOUT_PHASE")
	if phase.is_empty():
		return
	var dock_script: Script = load("res://scripts/@SCRIPT@")
	if dock_script == null:
		_finish("missing_script=false")
		return
	first = _register(dock_script, SLOT_A, EditorDock.DOCK_SLOT_LEFT_UL)
	second = _register(dock_script, SLOT_B, EditorDock.DOCK_SLOT_RIGHT_UL)
	_run.call_deferred()


func _register(dock_script: Script, key: String, slot: int) -> EditorDock:
	var dock := EditorDock.new()
	dock.set_script(dock_script)
	dock.title = key
	dock.layout_key = key
	dock.default_slot = slot
	add_dock(dock)
	return dock


func _unregister() -> bool:
	var freed := true
	for dock: EditorDock in [first, second]:
		if is_instance_valid(dock):
			var id := dock.get_instance_id()
			remove_dock(dock)
			dock.free()
			freed = freed and not is_instance_id_valid(id)
	first = null
	second = null
	return freed


func _set_window_layout(_configuration: ConfigFile) -> void:
	layout_applied = true


func _exit_tree() -> void:
	_unregister()


func _file() -> String:
	return EditorInterface.get_editor_paths().get_project_settings_dir().path_join("editor_layout.cfg")


func _config() -> ConfigFile:
	var cfg := ConfigFile.new()
	cfg.load(_file())
	return cfg


func _matches(cfg: ConfigFile, section: String, marker: String) -> bool:
	var value: Variant = cfg.get_value(section, STATE_KEY, false)
	return value is Dictionary and value.is_typed_key() and value.get_typed_key_builtin() == TYPE_STRING_NAME \
		and typeof(value.get(&"revision")) == TYPE_STRING_NAME and value.get(&"revision") == StringName(marker) \
		and typeof(value.get(&"position")) == TYPE_VECTOR2 and value.get(&"position") == Vector2(1.25, -2.5) \
		and typeof(value.get(&"accent")) == TYPE_COLOR and value.get(&"accent") == Color(1.5, 0.25, 0.5) \
		and typeof(value.get(&"transform")) == TYPE_TRANSFORM2D \
		and value.get(&"transform") == Transform2D(Vector2(0, 1), Vector2(-1, 0), Vector2(2.5, -4))


func _foreign(cfg: ConfigFile) -> bool:
	return cfg.get_value("Foreign147", "sentinel", false) == "independent" \
		and cfg.get_value(SECTION_A, "independent_key", false) == 47


func _saved(a: String, b: String, before_a: int, before_b: int) -> bool:
	for frame in range(240):
		await get_tree().process_frame
		if first.call("saved_count") > before_a and second.call("saved_count") > before_b:
			var cfg := _config()
			if _matches(cfg, SECTION_A, a) and _matches(cfg, SECTION_B, b):
				return true
	return false


func _run() -> void:
	var filesystem := EditorInterface.get_resource_filesystem()
	# The scan applies the saved layout and schedules deferred editor work.
	var settled_frames := 0
	for frame in range(480):
		var ready := not filesystem.is_scanning() and (phase == "save" or layout_applied)
		settled_frames = settled_frames + 1 if ready else 0
		if settled_frames >= 60:
			break
		await get_tree().process_frame
	if settled_frames < 60:
		_finish("layout_ready=false")
		return
	match phase:
		"save":
			var cfg := _config()
			cfg.set_value("Foreign147", "sentinel", "independent")
			cfg.set_value(SECTION_A, "independent_key", 47)
			var seed := cfg.save(_file()) == OK
			first.call("stage", "alpha", false)
			second.call("stage", "beta", false)
			queue_save_layout()
			var initial := await _saved("alpha", "beta", 0, 0)
			var before_a: int = first.call("saved_count")
			var before_b: int = second.call("saved_count")
			first.call("stage", "unexpected", true)
			second.call("stage", "beta-later", false)
			queue_save_layout()
			var atomic := await _saved("alpha", "beta-later", before_a, before_b)
			var scope: bool = first.call("observed_section") == SECTION_A and second.call("observed_section") == SECTION_B
			var closed: bool = first.call("closed_draft") and second.call("closed_draft")
			cfg = _config()
			var foreign := _foreign(cfg)
			_finish("seed=%s initial=%s atomic=%s scope=%s closed=%s foreign=%s" % [seed, initial, atomic, scope, closed, foreign])
		"restore", "recover":
			var restored: bool = first.call("loaded_count") > 0 and first.call("restored") == "alpha" \
				and second.call("loaded_count") > 0 and second.call("restored") == "beta-later"
			var scoped: bool = first.call("observed_section") == SECTION_A and second.call("observed_section") == SECTION_B
			var cfg := _config()
			var foreign := _foreign(cfg)
			if phase == "restore":
				var value: Dictionary = cfg.get_value(SECTION_A, STATE_KEY, {})
				value[&"position"] = Plane(1, 0, 0, INF)
				cfg.set_value(SECTION_A, STATE_KEY, value)
				_finish("restored=%s scope=%s foreign=%s poison=%s" % [restored, scoped, foreign, cfg.save(_file()) == OK])
			else:
				_finish("restored=%s scope=%s foreign=%s" % [restored, scoped, foreign])
		"reject":
			var refused: bool = first.call("loaded_count") == 0 and first.call("restored") == ""
			var unaffected: bool = second.call("loaded_count") > 0 and second.call("restored") == "beta-later"
			var cfg := _config()
			var malformed: Dictionary = cfg.get_value(SECTION_A, STATE_KEY, {})
			var poisoned: Variant = malformed.get(&"position")
			var untouched: bool = poisoned is Plane and not poisoned.is_finite() and _foreign(cfg)
			_finish("refused=%s unaffected=%s untouched=%s" % [refused, unaffected, untouched])
		_:
			_finish("known_phase=false")


func _finish(outcome: String) -> void:
	var cleanup := _unregister()
	for _frame in range(4):
		await get_tree().process_frame
	const LIFETIME := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(LIFETIME):
		var collector := Node.new()
		collector.set_script(load(LIFETIME))
		collector.call("CollectWrappers")
		collector.free()
		await get_tree().process_frame
	var failures := int("false" in outcome or not cleanup)
	print(PREFIX + phase.to_upper() + " " + outcome + " cleanup=" + str(cleanup))
	print(PREFIX + "RESULT phase=%s failures=%d" % [phase, failures])
	get_tree().quit(failures)

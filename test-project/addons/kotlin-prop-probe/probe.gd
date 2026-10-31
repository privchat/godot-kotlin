@tool
extends EditorPlugin

# M2-B — the same property callbacks, measured inside an *editor* process.
#
# Why a plugin and not a scene: `EditorNode::init_plugins()` (editor/editor_node.cpp:1298-1312) reads
# `editor_plugins/enabled` from project settings with no `DisplayServer` or window gate, so an enabled plugin
# runs `_enter_tree` during a headless `--editor` pass. The Inspector itself cannot be reached that way —
# `EditorNode::run_editor_script` is only wired to File > Run (editor_node.cpp:6707) — so this is the
# strongest headless evidence available for the "Inspector 显示" half of spec §4's M2-B row.
#
# What it has to prove here, and `phase1i.gd` already proves in a game process:
#   * the list we hand the editor carries the declared metadata;
#   * `script` still precedes our entries, so the editor attaches before it sets;
#   * reads and writes land on the Kotlin object, and the revert pair answers from the declared default;
#   * `EditorInspector` — the widget the Inspector is built from — consumes the instance without crashing.
#     That last one is the only part that touches editor GUI code, so it runs last: everything above has
#     already printed if it fails.
#
# `get_property_type` is deliberately not asserted. Its only entry point is
# `Object::get_static_property_type` (core/object/object.cpp:2090-2101), which is not script-bound, and the
# only in-tree caller is `Object::get_static_property_type_indexed` from the animation track editor
# (editor/animation/animation_track_editor.cpp:2879, :7837). It is the animation path, not the Inspector.

const KT_PATH := "res://scripts/player.kt"

var loader = null
var node = null
var insp = null

func _enter_tree() -> void:
	print("EDITPROP_BEGIN godot=", Engine.get_version_info().get("string", "?"),
		" editor_hint=", Engine.is_editor_hint())
	loader = KotlinFormatLoader.new()
	if loader == null:
		print("EDITPROP_FAIL: KotlinFormatLoader.new() produced nothing in the editor")
		return
	ResourceLoader.add_resource_format_loader(loader)
	var script = ResourceLoader.load(KT_PATH)
	print("EDITPROP_LOADED=", str(script), " class=", str(script.get_class()) if script != null else "<none>")
	if script == null:
		print("EDITPROP_FAIL: the .kt did not load as a Script in the editor process")
		return

	node = Node2D.new()
	node.set_script(script)

	# --- the list the Inspector builds its rows from ---------------------------------------
	var speed_index := -1
	var script_index := -1
	var speed = null
	var lives = null
	for i in node.get_property_list().size():
		var entry = node.get_property_list()[i]
		match str(entry["name"]):
			"script":
				script_index = i
			"speed":
				speed_index = i
				speed = entry
			"lives":
				lives = entry
	print("EDITPROP_SPEED=", str(speed))
	print("EDITPROP_LIVES=", str(lives))
	print("EDITPROP_ORDER script=", script_index, " speed=", speed_index)
	print("EDITPROP_READ=", str(node.get("speed")), " ", str(node.get("lives")))
	node.set("speed", 3.5)
	node.set("lives", 8)
	print("EDITPROP_WRITE=", str(node.get("speed")), " ", str(node.get("lives")),
		" state=", str(node.call("kotlin_state")))
	print("EDITPROP_REVERT can=", str(node.property_can_revert("speed")),
		" value=", str(node.property_get_revert("speed")))

	# --- the editor's Inspector widget over this instance ----------------------------------
	# `EditorInspector::edit` ends in `update_tree()` (editor/inspector/editor_inspector.cpp:5498), and
	# `update_tree` returns early unless `is_visible_in_tree()` (:4415-4418). So the inspector has to be
	# parented under a control that is really in the editor tree — `EditorInterface.get_base_control()` —
	# or nothing is built and the run proves nothing.
	# `set_hide_script` is C++-only (:5582 is not in the `_bind_methods` list at :6486-6492), so it is not
	# called from here; the default is what the editor uses for a node inspector anyway.
	var probe_before = _counters()
	if ClassDB.class_exists(&"EditorInspector"):
		insp = EditorInspector.new()
		var base = EditorInterface.get_base_control()
		base.add_child(insp)
		insp.edit(node)
		print("EDITPROP_VISIBLE_IN_TREE=", str(insp.is_visible_in_tree()))
		print("EDITPROP_ROWS=", str(_row_names(insp)))
		base.remove_child(insp)
		insp.free()
		insp = null
	else:
		print("EDITPROP_ROWS=class absent")
	var probe_after = _counters()
	node.free()
	node = null
	print("EDITPROP_PROBE_BEFORE=", probe_before)
	print("EDITPROP_PROBE_AFTER=", probe_after)
	print("EDITPROP_DELTA_LIST=", _delta(probe_before, probe_after, "prop_list="),
		" GET=", _delta(probe_before, probe_after, "prop_get_ok="),
		" MISS=", _delta(probe_before, probe_after, "prop_miss="),
		" VALIDATE=", _delta(probe_before, probe_after, "prop_validate="))

	print("EDITPROP_FINAL=", _counters())
	print("EDITPROP_ALIVE=", _value(_counters(), "instances_alive="),
		" HELD=", _value(_counters(), "script_refs_held="), " NULL=", _value(_counters(), "null_instance="))

func _exit_tree() -> void:
	# Everything above can stop early on a script error, and a leaked edited node would look like a binding
	# leak in the exit report, so both owners are released here whatever happened.
	if node != null and is_instance_valid(node):
		node.free()
	if insp != null and is_instance_valid(insp):
		insp.queue_free()
	if loader != null:
		ResourceLoader.remove_resource_format_loader(loader)
		loader = null
	print("EDITPROP_LOADER_REMOVED")

# The row names the Inspector actually built: every `EditorProperty` descendant reports the property it was
# instantiated for (`get_edited_property`, editor_inspector.cpp:1699), which is the list the user reads.
func _row_names(from: Node, into: Array[String] = []) -> Array[String]:
	for child in from.get_children():
		if child is EditorProperty:
			into.append(str(child.get_edited_property()))
		_row_names(child, into)
	return into

func _counters() -> String:
	var probe = KotlinScript.new()
	return str(probe.probe_state())

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	return float(state.substr(index + key.length()).split(" ")[0])

func _delta(before: String, after: String, key: String) -> float:
	return _value(after, key) - _value(before, key)

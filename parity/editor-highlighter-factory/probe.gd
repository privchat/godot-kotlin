@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const FIRST := "res://highlight-first.gd"
const SECOND := "res://highlight-second.gd"
const WRONG := "res://highlight-wrong.gd"
const DECLINE := "res://highlight-decline.gd"
const UNREGISTERED := "res://highlight-unregistered.gd"
const MODE := &"r146_factory_mode"
const CALLS := &"r146_factory_calls"
const SERIAL := &"r146_factory_serial"
const WRONG_REJECTED := &"r146_wrong_rejected"
const REFUSED_ID := &"r146_refused_id"

var factory: EditorSyntaxHighlighter

func _enter_tree() -> void:
	run.call_deferred()


func _exit_tree() -> void:
	remove_factory()


func remove_factory() -> void:
	if factory != null:
		EditorInterface.get_script_editor().unregister_syntax_highlighter(factory)
		factory = null


func frames(count := 7) -> void:
	for frame in count:
		await get_tree().process_frame


func open(path: String) -> Dictionary:
	var resource := load(path) as Script
	EditorInterface.edit_script(resource, 0, 0, true)
	await frames()
	var script_editor := EditorInterface.get_script_editor()
	var tab := script_editor.get_current_editor()
	var code := tab.get_base_editor() as CodeEdit if tab != null else null
	if code == null or script_editor.get_current_script() != resource:
		return {"id": 0, "attached": false, "serial": 0, "color": Color.BLACK, "offered": false}
	var offered := false
	for popup in script_editor.find_children("*", "PopupMenu", true, false):
		for index in popup.item_count:
			if popup.get_item_text(index) != "Syntax Highlighter":
				continue
			var menu := popup.get_node_or_null(NodePath(popup.get_item_submenu(index))) as PopupMenu
			if menu == null:
				continue
			menu.about_to_popup.emit()
			for item in menu.item_count:
				if menu.get_item_text(item) == "Parity tab colors":
					menu.id_pressed.emit(menu.get_item_id(item))
					offered = true
					break
			break
		if offered:
			break
	var highlighter := code.syntax_highlighter
	if highlighter == null:
		return {"id": 0, "attached": false, "serial": 0, "color": Color.BLACK, "offered": false}
	var rows := highlighter.get_line_syntax_highlighting(0)
	return {"id": highlighter.get_instance_id(), "attached": highlighter.get_text_edit() == code,
		"serial": int(highlighter.get_meta(SERIAL, 0)), "offered": offered, "color": rows.get(0, {}).get("color", Color.BLACK)}


func closed(path: String) -> bool:
	var result := EditorInterface.get_script_editor().close_file(path) == OK
	await frames()
	return result


func released(id: int) -> bool:
	if id == 0:
		return false
	for attempt in 12:
		if not is_instance_id_valid(id):
			return true
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
			var gc := Node.new()
			gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			gc.call("CollectWrappers")
			gc.free()
		await get_tree().process_frame
	return not is_instance_id_valid(id)


func language_contract(implementation: Script) -> Dictionary:
	factory = EditorSyntaxHighlighter.new()
	factory.set_script(implementation)
	var prototype := factory.get_instance_id()
	EditorInterface.get_script_editor().register_syntax_highlighter(factory)
	Engine.set_meta(CALLS, 0)
	Engine.set_meta(MODE, "good")
	var languages: Variant = factory.call("_get_supported_languages")
	var packed: bool = typeof(languages) == TYPE_PACKED_STRING_ARRAY \
		and languages == PackedStringArray(["GDScript", "Kotlin", "C#"])
	var typed := false
	for method in implementation.get_script_method_list():
		if method.name == "_get_supported_languages":
			typed = method.return.type == TYPE_PACKED_STRING_ARRAY
			break
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	EditorInterface.edit_script(implementation, 0, 0, true)
	await frames()
	var scripts := EditorInterface.get_script_editor()
	var tab := scripts.get_current_editor()
	var code := tab.get_base_editor() as CodeEdit if tab != null else null
	var selected := code.syntax_highlighter if code != null else null
	var id := selected.get_instance_id() if selected != null else 0
	var automatic: bool = selected != null and code != null and int(selected.get_meta(SERIAL, 0)) == 1 \
		and selected.get_text_edit() == code and scripts.get_current_script() == implementation
	selected = null
	remove_factory()
	var closed_source := await closed(SCRIPT)
	var released_tab := await released(id)
	var released_factory := await released(prototype)
	var cleaned := closed_source and released_tab and released_factory
	return {"packed": packed, "typed": typed, "automatic": automatic, "cleaned": cleaned}


func run() -> void:
	await frames(12)
	var implementation := load(SCRIPT) as Script
	if implementation == null or not implementation.is_tool() or not implementation.can_instantiate():
		print("CSHARP_EDITOR_HIGHLIGHTER_FACTORY_RESULT failures=1")
		get_tree().quit(1)
		return
	factory = EditorSyntaxHighlighter.new()
	factory.set_script(implementation)
	var prototype := factory.get_instance_id()
	EditorInterface.get_script_editor().register_syntax_highlighter(factory)
	Engine.set_meta(CALLS, 0)
	Engine.set_meta(MODE, "good")
	var first := await open(FIRST)
	var second := await open(SECOND)
	var distinct: bool = first.id != second.id and first.id != prototype and second.id != prototype \
		and first.attached and second.attached and first.offered and second.offered and first.serial == 1 and second.serial == 2
	var colors: bool = first.color == Color.RED and second.color == Color(0, 1, 0)
	var first_closed: bool = await closed(FIRST)
	var first_released: bool = await released(first.id)
	var isolated: bool = first_closed and first_released and is_instance_id_valid(second.id) \
		and is_instance_id_valid(prototype) and (await open(SECOND)).id == second.id

	Engine.set_meta(MODE, "wrong")
	var wrong := await open(WRONG)
	var refused_type: bool = Engine.get_meta(WRONG_REJECTED, false) and wrong.serial == 0 and not wrong.offered \
		and Engine.get_meta(CALLS, 0) == 3
	var wrong_closed := await closed(WRONG)
	Engine.set_meta(MODE, "decline")
	var declined := await open(DECLINE)
	var temporary := int(Engine.get_meta(REFUSED_ID, 0))
	var declined_released := await released(temporary)
	var refused_configuration: bool = declined.serial == 0 and not declined.offered and declined_released and Engine.get_meta(CALLS, 0) == 4
	var decline_closed := await closed(DECLINE)
	remove_factory()
	var prototype_released := await released(prototype)
	Engine.set_meta(MODE, "good")
	var remaining: bool = is_instance_id_valid(second.id) and (await open(SECOND)).id == second.id
	var unregistered := await open(UNREGISTERED)
	var stopped: bool = remaining and unregistered.serial == 0 and not unregistered.offered and Engine.get_meta(CALLS) == 4
	var end_closed := await closed(UNREGISTERED)
	var second_closed := await closed(SECOND)
	var second_released: bool = await released(second.id)
	var cleanup := wrong_closed and decline_closed and prototype_released and end_closed and second_closed and second_released
	var languages := await language_contract(implementation)
	for key in [MODE, CALLS, WRONG_REJECTED, REFUSED_ID]:
		Engine.remove_meta(key)
	var passed := distinct and colors and isolated and refused_type and refused_configuration and stopped and cleanup
	print("CSHARP_EDITOR_HIGHLIGHTER_FACTORY_SHARED distinct=", distinct, " colors=", colors, " isolated=", isolated,
		" refused_type=", refused_type, " refused_configuration=", refused_configuration,
		" stopped=", stopped, " cleanup=", cleanup)
	print("CSHARP_EDITOR_HIGHLIGHTER_FACTORY_LANGUAGES packed=", languages.packed,
		" automatic=", languages.automatic, " cleanup=", languages.cleaned)
	passed = passed and languages.packed and languages.automatic and languages.cleaned
	if SCRIPT.ends_with(".kt"):
		print("CSHARP_EDITOR_HIGHLIGHTER_FACTORY_KOTLIN_METADATA typed=", languages.typed)
		passed = passed and languages.typed
	print("CSHARP_EDITOR_HIGHLIGHTER_FACTORY_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)

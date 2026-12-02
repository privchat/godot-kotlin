@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const LABELS := ["Parity Icons", "Icon Slot 0", "Icon Slot 1"]
var platform: EditorExportPlatformExtension

func _enter_tree() -> void:
	var script := load(SCRIPT) as Script
	if script != null and script.can_instantiate() and script.is_tool():
		platform = EditorExportPlatformExtension.new()
		platform.set_script(script)
		add_export_platform(platform)
	check.call_deferred()

func _exit_tree() -> void:
	unregister()

func unregister() -> bool:
	if platform == null:
		return false
	remove_export_platform(platform)
	var cleaned: bool = platform.call(&"cleanup_called")
	platform = null
	return cleaned

func check() -> void:
	if platform == null:
		result(false)
		return
	var initial := await configure(0)
	var first := dimensions(initial) == [Vector2i(31, 11), Vector2i(41, 12), Vector2i(42, 12)]
	var unused: int = platform.call(&"unused_id")
	var temporary: bool = unused != 0 and not is_instance_id_valid(unused) and platform.call(&"outside_refused")

	var changed := await configure(1)
	var rejected: bool = dimensions(changed) == [Vector2i(32, 11), Vector2i.ZERO, Vector2i(52, 12)] \
		and platform.call(&"invalid_class_refused")
	var replaced := freed(initial)
	unused = platform.call(&"unused_id")
	temporary = temporary and unused != 0 and not is_instance_id_valid(unused)

	var removed := (await configure(2)).is_empty() and freed(changed)
	var recovered_ids := await configure(3)
	var recovered := dimensions(recovered_ids) == [Vector2i(34, 11), Vector2i(71, 12), Vector2i(72, 12)]
	var empty := (await configure(2)).is_empty()
	var cleaned := unregister()
	await frames(12)
	var released := empty and cleaned and items().is_empty() and freed(recovered_ids)
	print("CSHARP_EDITOR_DEPLOY_ICON_HANDOFF first=", first, " rejected=", rejected, " temporary=", temporary,
		" replaced=", replaced, " removed=", removed, " recovered=", recovered, " released=", released)
	result(first and rejected and temporary and replaced and removed and recovered and released)

func configure(phase: int) -> Array[int]:
	platform.call(&"configure", phase)
	await frames(12)
	return items()

func frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame
		if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs") and frame % 4 == 3:
			var collector := Node.new()
			collector.set_script(load("res://scripts/BuildProfileLifetime.cs"))
			collector.call(&"CollectWrappers")
			collector.free()

func items() -> Array[int]:
	for button in get_tree().root.find_children("*", "MenuButton", true, false):
		if button.tooltip_text != "Remote Deploy":
			continue
		var popup: PopupMenu = button.get_popup()
		var selected: Array[int] = []
		for index in range(popup.item_count):
			if popup.get_item_text(index) not in LABELS:
				continue
			var icon := popup.get_item_icon(index)
			selected.append(icon.get_instance_id() if icon != null else 0)
		return selected
	return []

func dimensions(ids: Array[int]) -> Array[Vector2i]:
	var result: Array[Vector2i] = []
	for id in ids:
		var icon := instance_from_id(id) as GradientTexture2D if id != 0 else null
		result.append(Vector2i(icon.get_width(), icon.get_height()) if icon != null else Vector2i.ZERO)
	return result

func freed(ids: Array[int]) -> bool:
	return not ids.is_empty() and ids.all(func(id: int) -> bool: return id == 0 or not is_instance_id_valid(id))

func result(passed: bool) -> void:
	print("CSHARP_EDITOR_DEPLOY_ICON_HANDOFF_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)

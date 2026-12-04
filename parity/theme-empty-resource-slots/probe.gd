@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const ITEM := &"KotlinParityCustom"
const TYPE := &"Button"
const TEXT_THEME := "user://kotlin-parity-empty-theme.tres"
const BINARY_THEME := "user://kotlin-parity-empty-theme.res"
var notifications := 0

func _enter_tree() -> void:
	verify.call_deferred()

func frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func install(adapter: EditorPlugin, theme: Theme, icon: Texture2D, font: Font, style: StyleBox, sound: AudioStream) -> void:
	if adapter != null:
		adapter.call("install_slots", theme, icon, font, style, sound)
	else:
		theme.set_icon(ITEM, TYPE, icon)
		theme.set_font(ITEM, TYPE, font)
		theme.set_stylebox(ITEM, TYPE, style)
		theme.set_sound(ITEM, TYPE, sound)

func clear_slots(adapter: EditorPlugin, theme: Theme) -> void:
	if adapter != null:
		adapter.call("clear_slots", theme)
	else:
		theme.set_icon(ITEM, TYPE, null)
		theme.set_font(ITEM, TYPE, null)
		theme.set_stylebox(ITEM, TYPE, null)
		theme.set_sound(ITEM, TYPE, null)

func ids(theme: Theme) -> Array[int]:
	var result: Array[int] = []
	for item in [theme.get_icon(ITEM, TYPE), theme.get_font(ITEM, TYPE),
			theme.get_stylebox(ITEM, TYPE), theme.get_sound(ITEM, TYPE)]:
		result.append(item.get_instance_id() if item != null else 0)
	return result

func vacant(theme: Theme) -> bool:
	return not theme.has_icon(ITEM, TYPE) and not theme.has_font(ITEM, TYPE) \
		and not theme.has_stylebox(ITEM, TYPE) and not theme.has_sound(ITEM, TYPE) \
		and String(ITEM) in theme.get_icon_list(TYPE) and String(ITEM) in theme.get_font_list(TYPE) \
		and String(ITEM) in theme.get_stylebox_list(TYPE) and String(ITEM) in theme.get_sound_list(TYPE)

func all_gone(identities: Array[int]) -> bool:
	for id in identities:
		if is_instance_id_valid(id):
			return false
	return true

func verify() -> void:
	await frames(120)
	if DisplayServer.get_name() != "headless":
		get_tree().quit(1)
		return
	var adapter: EditorPlugin
	if not SCRIPT.is_empty():
		var script := load(SCRIPT) as Script
		if script == null or not script.is_tool() or not script.can_instantiate():
			get_tree().quit(1)
			return
		adapter = EditorPlugin.new()
		adapter.set_script(script)
		add_child(adapter)
	var control := Button.new()
	add_child(control)
	var theme := Theme.new()
	control.theme = theme
	theme.changed.connect(func(): notifications += 1)
	var fallback := ids(theme)
	clear_slots(adapter, theme)
	var empty := vacant(theme) and ids(theme) == fallback
	var icon := GradientTexture1D.new()
	var font := FontVariation.new()
	var style := StyleBoxFlat.new()
	var sound := AudioStreamWAV.new()
	var original: Array[int] = [icon.get_instance_id(), font.get_instance_id(), style.get_instance_id(), sound.get_instance_id()]
	install(adapter, theme, icon, font, style, sound)
	var installed := ids(theme) == original and control.get_theme_icon(ITEM) == icon \
		and control.get_theme_font(ITEM) == font and control.get_theme_stylebox(ITEM) == style \
		and control.get_theme_sound(ITEM) == sound
	await frames(2)
	var changes_before := notifications
	icon.emit_changed()
	await frames(2)
	var connected := notifications > changes_before
	clear_slots(adapter, theme)
	var cleared := vacant(theme) and ids(theme) == fallback and control.get_theme_icon(ITEM) != icon \
		and control.get_theme_font(ITEM) != font and control.get_theme_stylebox(ITEM) != style \
		and control.get_theme_sound(ITEM) != sound
	await frames(2)
	changes_before = notifications
	icon.emit_changed()
	font.emit_changed()
	style.emit_changed()
	sound.emit_changed()
	await frames(2)
	var detached := notifications == changes_before
	icon = null
	font = null
	style = null
	sound = null
	await frames(3)
	var released := all_gone(original)
	var persistence := true
	for location in [TEXT_THEME, BINARY_THEME]:
		var saved := ResourceSaver.save(theme, location) == OK
		var loaded: Theme = ResourceLoader.load(location, "Theme", ResourceLoader.CACHE_MODE_IGNORE) as Theme if saved else null
		persistence = persistence and loaded != null and vacant(loaded) and ids(loaded) == fallback
		if saved:
			DirAccess.remove_absolute(ProjectSettings.globalize_path(location))
	var second_icon := GradientTexture1D.new()
	var second_font := FontVariation.new()
	var second_style := StyleBoxFlat.new()
	var second_sound := AudioStreamWAV.new()
	var second: Array[int] = [second_icon.get_instance_id(), second_font.get_instance_id(), second_style.get_instance_id(), second_sound.get_instance_id()]
	install(adapter, theme, second_icon, second_font, second_style, second_sound)
	var rebound := ids(theme) == second
	second_icon = null
	second_font = null
	second_style = null
	second_sound = null
	theme = null
	control.free()
	if adapter != null:
		adapter.free()
	await frames(3)
	var disposed := all_gone(second)
	print("CSHARP_THEME_EMPTY_RESOURCE_SLOTS empty=", empty, " installed=", installed, " connected=", connected,
		" cleared=", cleared, " detached=", detached, " released=", released, " persistence=", persistence,
		" rebound=", rebound, " disposed=", disposed)
	get_tree().quit(0 if empty and installed and connected and cleared and detached and released and persistence and rebound and disposed else 1)

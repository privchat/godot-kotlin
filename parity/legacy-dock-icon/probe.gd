@tool
extends EditorPlugin

func _enter_tree() -> void:
	verify.call_deferred()

func frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func attach_icon(adapter: EditorPlugin, control: Control, width: int) -> int:
	var icon := GradientTexture1D.new()
	icon.width = width
	adapter.call("install_icon", control, icon)
	return icon.get_instance_id()

func matches(dock: EditorDock, tabs: TabContainer, index: int, id: int) -> bool:
	var icon := dock.dock_icon
	var tab_icon := tabs.get_tab_icon(index)
	return icon != null and tab_icon != null and icon.get_instance_id() == id and tab_icon == icon

func verify() -> void:
	await frames(120)
	var script := load("@SCRIPT@") as Script
	if script == null or not script.is_tool() or not script.can_instantiate():
		print("CSHARP_LEGACY_DOCK_ICON script=false")
		get_tree().quit(1)
		return
	var adapter := EditorPlugin.new()
	adapter.set_script(script)
	add_child(adapter)
	var control := Control.new()
	control.name = "KotlinParityLegacyDockIcon"
	adapter.call("mount_dock", control)
	await frames(2)
	var dock := control.get_parent() as EditorDock
	var tabs: TabContainer = dock.get_parent() as TabContainer if dock != null else null
	if tabs == null:
		print("CSHARP_LEGACY_DOCK_ICON attached=false")
		if dock != null:
			adapter.call("unmount_dock", control)
		control.free()
		adapter.free()
		get_tree().quit(1)
		return
	dock.force_show_icon = true
	var dock_id := dock.get_instance_id()
	var control_id := control.get_instance_id()
	var index := tabs.get_tab_idx_from_control(dock)
	var first := attach_icon(adapter, control, 17)
	await frames(2)
	var installed := index >= 0 and matches(dock, tabs, index, first)
	adapter.call("clear_icon", control)
	await frames(2)
	var cleared := index >= 0 and dock.dock_icon == null and tabs.get_tab_icon(index) == null
	var released := not is_instance_id_valid(first)
	var second := attach_icon(adapter, control, 31)
	await frames(2)
	var rebound := second != first and index >= 0 and matches(dock, tabs, index, second)
	adapter.call("unmount_dock", control)
	control.free()
	adapter.free()
	await frames(2)
	var detached := not is_instance_id_valid(control_id) and not is_instance_id_valid(dock_id)
	var removal_released := not is_instance_id_valid(second)
	print("CSHARP_LEGACY_DOCK_ICON installed=", installed, " cleared=", cleared, " released=", released,
		" rebound=", rebound, " detached=", detached, " removal_released=", removal_released)
	await frames(30)
	get_tree().quit(0 if installed and cleared and released and rebound and detached and removal_released else 1)

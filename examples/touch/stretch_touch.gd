extends SubViewportContainer

# Opt-in for Godot 4.8-stable. The GUI callback receives container-local
# coordinates. Match the integer texture extent used to draw each child.
func _propagate_input_event(event: InputEvent) -> bool:
	if not stretch or size.x <= 0 or size.y <= 0:
		return true
	if not (event is InputEventScreenTouch or event is InputEventScreenDrag):
		return true
	var extent := size
	for child in get_children():
		if not is_instance_valid(child) or not child is SubViewport or child.get_parent() != self:
			continue
		var view := child as SubViewport
		if view.gui_disable_input or view.is_queued_for_deletion():
			continue
		var ratio := Vector2(view.size) / extent
		view.push_input(event.xformed_by(Transform2D.IDENTITY.scaled(ratio)))
	# Suppress the built-in second delivery using the nominal shrink factor.
	return false

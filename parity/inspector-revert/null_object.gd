extends SceneTree

# Object.get preserves the engine's typed null, unlike a literal GDScript null.
func _initialize() -> void:
	var managed := OS.get_environment("REFERENCE_LANGUAGE") == "csharp"
	var holder := Node2D.new()
	holder.set_script(load("res://scripts/ExportObjectStore.cs" if managed else "res://scripts/export_object_store.kt"))
	root.add_child(holder)
	var temp := Sprite2D.new()
	var empty: Variant = temp.get("texture")
	var texture := GradientTexture2D.new()
	holder.set("icon", texture)
	var valid: bool = is_same(holder.get("icon"), texture)
	var before := texture.get_reference_count()
	holder.set("icon", empty)
	var after := texture.get_reference_count()
	var cleared: bool = holder.get("icon") == null and holder.call("kotlin_icon") == "none"
	var typed := typeof(empty) == TYPE_OBJECT and empty == null
	print("NULL_OBJECT typed=", typed, " valid=", valid, " cleared=", cleared, " refs=", before, "/", after)
	var ok := valid and typed and cleared
	if not managed:
		var dead := Node2D.new()
		var stale: Variant = dead
		dead.free()
		holder.set("body", temp)
		holder.set("body", stale)
		var refused: bool = not is_instance_valid(stale) and is_same(holder.get("body"), temp)
		print("NULL_OBJECT stale_refused=", refused)
		ok = ok and before == after + 1 and refused
	holder.free()
	temp.free()
	print("NULL_OBJECT_RESULT passed=", ok)
	quit(0 if ok else 1)

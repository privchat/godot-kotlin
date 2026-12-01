extends SceneTree


class StockMesh extends Mesh:
	var surfaces := 0
	var shapes := 1

	func _get_surface_count() -> int:
		return surfaces

	func _get_blend_shape_count() -> int:
		return shapes

	func _get_blend_shape_name(index: int) -> StringName:
		return &"Tall" if index == 0 else &""


func _initialize() -> void:
	_probe.call_deferred()


func _probe() -> void:
	if "--stock" in OS.get_cmdline_user_args():
		var plain := StockMesh.new()
		var stock_holder := MeshInstance3D.new()
		stock_holder.mesh = plain
		plain.surfaces = 4294967297
		plain.shapes = -4294967295
		var aliased := plain.get_surface_count() == 1 and stock_holder.get_blend_shape_count() == 1 \
			and stock_holder.find_blend_shape_by_name(&"Tall") == 0
		stock_holder.free()
		print("MESH_CALLBACK_COUNTS_STOCK aliased=", aliased)
		quit(0 if aliased else 1)
		return
	var script := load("res://scripts/kotlin_blend_shape_mesh.kt") as Script
	var mesh := script.new() as Mesh if script != null and script.can_instantiate() else null
	if mesh == null or not mesh.has_method("kotlin_set_width_counts"):
		print("MESH_CALLBACK_COUNTS_RESULT unavailable")
		quit(1)
		return
	var holder := MeshInstance3D.new()
	holder.mesh = mesh
	var real_shape := holder.find_blend_shape_by_name(&"Tall") == 0
	mesh.call("kotlin_set_width_counts", 2147483647, -2147483648)
	var high := mesh.get_surface_count() == 2147483647 and holder.get_blend_shape_count() == -2147483648
	mesh.call("kotlin_set_width_counts", -2147483648, 2147483647)
	var low := mesh.get_surface_count() == -2147483648 and holder.get_blend_shape_count() == 2147483647
	var kotlin := not ("--csharp" in OS.get_cmdline_user_args())
	var guarded := true
	if kotlin:
		mesh.call("kotlin_set_width_counts", 4294967297, -4294967295)
		guarded = mesh.get_surface_count() == 0 and holder.get_blend_shape_count() == 0 \
			and holder.find_blend_shape_by_name(&"Tall") == -1
		mesh.call("kotlin_set_width_counts", -4294967295, 4294967297)
		guarded = guarded and mesh.get_surface_count() == 0 and holder.get_blend_shape_count() == 0
	mesh.call("kotlin_set_width_counts", 1, 2)
	var recovered := mesh.get_surface_count() == 1 and holder.get_blend_shape_count() == 2 \
		and holder.find_blend_shape_by_name(&"Raised") == 1
	holder.free()
	print("MESH_CALLBACK_COUNTS range=", high and low, " real_shape=", real_shape, " recovered=", recovered,
		" wide_guard=", str(guarded) if kotlin else "not_applicable")
	var passed := high and low and real_shape and recovered and guarded
	print("MESH_CALLBACK_COUNTS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

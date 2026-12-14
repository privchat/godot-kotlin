extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _mount_shader(shader: Shader) -> SubViewport:
	var container := SubViewportContainer.new()
	var viewport := SubViewport.new()
	viewport.size = Vector2i(64, 32)
	viewport.transparent_bg = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(container)
	container.add_child(viewport)
	var color := ColorRect.new()
	color.position = Vector2(16, 8)
	color.size = Vector2(32, 16)
	color.color = Color.WHITE
	var material := ShaderMaterial.new()
	material.shader = shader
	color.material = material
	viewport.add_child(color)
	return viewport

func _verify_frame(viewport: SubViewport, step: String, expected: int) -> bool:
	for _frame in range(3):
		await process_frame
	RenderingServer.force_draw(false)
	var image := viewport.get_texture().get_image()
	if image == null or image.get_size() != viewport.size:
		print("VISUAL_SHADER_CODE_GPU_MISSING ", step)
		return false
	image.convert(Image.FORMAT_RGBA8)
	var data := image.get_data()
	var inside := Rect2i(16, 8, 32, 16)
	var alpha: int = data[(inside.position.y * image.get_width() + inside.position.x) * 4 + 3]
	var valid := alpha == expected
	for y in image.get_height():
		for x in image.get_width():
			var point := Vector2i(x, y)
			var pixel := (y * image.get_width() + x) * 4
			var expected_alpha := expected if inside.has_point(point) else 0
			if data[pixel + 3] != expected_alpha:
				valid = false
	var digest := HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(data)
	var directory := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	var saved := not directory.is_empty() and image.save_png(directory.path_join(step + ".png")) == OK
	print("VISUAL_SHADER_CODE_GPU step=", step, " alpha=", alpha, " matches=", valid,
		" sha256=", digest.finish().hex_encode())
	return valid and saved

func _probe() -> void:
	var script := load("res://scripts/kotlin_visual_shader_code.kt") as Script
	var node := script.new() as VisualShaderNodeCustom if script and script.can_instantiate() else null
	if node == null:
		print("VISUAL_SHADER_CODE_RESULT failures=1")
		quit(1)
		return
	var shader := VisualShader.new()
	shader.mode = Shader.MODE_CANVAS_ITEM
	var constant := VisualShaderNodeFloatConstant.new()
	constant.constant = 0.75
	var stage := VisualShader.TYPE_FRAGMENT
	shader.add_node(stage, node, Vector2(80, 0), 2)
	shader.add_node(stage, constant, Vector2.ZERO, 3)
	var input_connected := shader.connect_nodes(stage, 3, 0, 2, 0) == OK
	var output_connected := shader.connect_nodes(stage, 2, 0, 0, 1) == OK
	var code := shader.get_code()
	var ports: bool = node.call("received_ports") == true and node.call("get_code_calls") >= 1
	var generated := input_connected and output_connected and "shader_type canvas_item" in code \
		and "parity_alpha_code" in code and " * 0.5;" in code and "COLOR.a =" in code
	var arguments := OS.get_cmdline_user_args()
	var rd := "--require-rendering-device" in arguments
	var gl := "--require-opengl" in arguments
	var gpu := rd or gl
	var unavailable := (rd and RenderingServer.get_rendering_device() == null) or (gl and (
			DisplayServer.get_name() == "headless" or RenderingServer.get_current_rendering_driver_name() != "opengl3"))
	var passes := not unavailable
	if not passes:
		print("VISUAL_SHADER_CODE_GPU_MISSING requested driver")
		quit(1)
		return
	var viewport := _mount_shader(shader) if gpu else null
	if viewport != null:
		var initial := await _verify_frame(viewport, "generated", 96)
		constant.constant = 0.5
		var edited := await _verify_frame(viewport, "edited", 64)
		passes = initial and edited
	if not "--shared" in OS.get_cmdline_user_args():
		passes = _reject_wrong_ports(node) and passes
	var calls: int = node.call("get_code_calls")
	shader.remove_node(stage, 2)
	var removed: bool = not "parity_alpha_code" in shader.get_code() and node.call("get_code_calls") == calls
	var weak: WeakRef = weakref(node)
	node = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := weak.get_ref() == null
	if viewport != null:
		var cleared := await _verify_frame(viewport, "removed", 255)
		passes = cleared and passes
		viewport.get_parent().free()
	print("VISUAL_SHADER_CODE_SHARED ports=", ports, " generated=", generated, " removed=", removed, " released=", released)
	var passed := ports and generated and removed and released and passes
	print("VISUAL_SHADER_CODE_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func _reject_wrong_ports(node: VisualShaderNodeCustom) -> bool:
	var input: Array[String] = ["source"]
	var output: Array[String] = ["dest"]
	var stages := [Shader.MODE_CANVAS_ITEM, VisualShader.TYPE_FRAGMENT]
	var positive: Variant = node.callv("_get_code", [input, output] + stages)
	var typed: bool = positive == "dest = source * 0.5; // parity_alpha_code"
	var before: int = node.call("get_code_calls")
	var refused := true
	var malformed: Array = [
		[["source"], output],
		[PackedStringArray(["source"]), output],
		[[&"source"], output],
		[input, ["dest"]],
		[input, PackedStringArray(["dest"])],
	]
	for pair: Array in malformed:
		refused = (node.callv("_get_code", pair + stages) == null) and refused
	var unchanged: bool = node.call("get_code_calls") == before
	var ordinary: bool = node.callv("ordinary_names", [["source"]]) == 1 \
		and node.callv("ordinary_names", [PackedStringArray(["source"])]) == 1
	print("VISUAL_SHADER_CODE_KOTLIN typed=", typed, " refused=", refused, " unchanged=", unchanged, " ordinary=", ordinary)
	return typed and refused and unchanged and ordinary

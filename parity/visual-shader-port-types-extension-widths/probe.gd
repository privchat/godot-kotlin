extends SceneTree

const STAGE := VisualShader.TYPE_FRAGMENT
const SCALAR := VisualShaderNode.PORT_TYPE_SCALAR
const TRANSFORM := VisualShaderNode.PORT_TYPE_TRANSFORM
const WRAP := 4294967296
const SCALAR_PORT := [true, false]
const TRANSFORM_PORT := [false, true]


func _initialize() -> void:
	_probe.call_deferred()


func _observe(node: VisualShaderNodeCustom, input: int, output: int) -> Array:
	node.call("kotlin_set_port_types", input, output)
	var shader := VisualShader.new()
	shader.mode = Shader.MODE_CANVAS_ITEM
	shader.add_node(STAGE, node, Vector2.ZERO, 2)
	shader.add_node(STAGE, VisualShaderNodeFloatConstant.new(), Vector2.ZERO, 3)
	shader.add_node(STAGE, VisualShaderNodeTransformConstant.new(), Vector2.ZERO, 4)
	shader.add_node(STAGE, VisualShaderNodeTransformDecompose.new(), Vector2.ZERO, 5)
	var inputs := [shader.can_connect_nodes(STAGE, 3, 0, 2, 0), shader.can_connect_nodes(STAGE, 4, 0, 2, 0)]
	var outputs := [shader.can_connect_nodes(STAGE, 2, 0, 0, 1), shader.can_connect_nodes(STAGE, 2, 0, 5, 0)]
	shader.remove_node(STAGE, 2)
	return [inputs, outputs]


func _probe() -> void:
	var script := load("res://scripts/kotlin_visual_shader_hooks.kt") as Script
	var node := script.new() as VisualShaderNodeCustom if script and script.can_instantiate() else null
	if node == null:
		print("VISUAL_SHADER_PORT_ENUM_RESULT unavailable")
		quit(1)
		return
	var id := node.get_instance_id()
	node.call("kotlin_set_port_width_values", 1, 1, 0, 0)
	var stock := _observe(node, SCALAR, SCALAR) == [SCALAR_PORT, SCALAR_PORT]
	var exact := _observe(node, TRANSFORM, SCALAR) == [TRANSFORM_PORT, SCALAR_PORT] \
		and _observe(node, SCALAR, TRANSFORM) == [SCALAR_PORT, TRANSFORM_PORT]
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var refusals: Array[bool] = []
	if not csharp:
		for invalid in [WRAP + TRANSFORM, TRANSFORM - WRAP, VisualShaderNode.PORT_TYPE_MAX, 75]:
			refusals.append(_observe(node, invalid, TRANSFORM) == [SCALAR_PORT, TRANSFORM_PORT])
			refusals.append(_observe(node, TRANSFORM, invalid) == [TRANSFORM_PORT, SCALAR_PORT])
	var recovered := _observe(node, TRANSFORM, TRANSFORM) == [TRANSFORM_PORT, TRANSFORM_PORT]
	node = null
	if csharp:
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := not is_instance_id_valid(id)
	print("VISUAL_SHADER_PORT_ENUM_SHARED stock=", stock, " exact=", exact, " recovered=", recovered, " released=", released)
	print("VISUAL_SHADER_PORT_ENUM_REFUSALS ", "typed" if csharp else str(refusals))
	var passed := stock and exact and recovered and released and (csharp or refusals.count(true) == 8)
	print("VISUAL_SHADER_PORT_ENUM_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

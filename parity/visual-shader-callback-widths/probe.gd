extends SceneTree

const SOURCE := "res://scripts/kotlin_visual_shader_hooks.kt"
const STAGE := VisualShader.TYPE_FRAGMENT
const SCALAR := VisualShaderNode.PORT_TYPE_SCALAR
const WRAP := 4294967296


func _initialize() -> void:
	_probe.call_deferred()


func _observe(script: Script, ports: Array) -> Array:
	var node := script.new() as VisualShaderNodeCustom
	node.call("kotlin_set_port_width_values", ports[0], ports[1], ports[2], ports[3])
	var shader := VisualShader.new()
	shader.mode = Shader.MODE_CANVAS_ITEM
	shader.add_node(STAGE, node, Vector2.ZERO, 2)
	shader.add_node(STAGE, VisualShaderNodeFloatConstant.new(), Vector2.ZERO, 3)
	return [shader.can_connect_nodes(STAGE, 3, 0, 2, 0),
		shader.can_connect_nodes(STAGE, 2, 0, 0, 1),
		node.call("options_requested"), node.get_default_input_port(SCALAR)]


func _probe() -> void:
	var script := load(SOURCE) as Script
	if script == null or not script.can_instantiate():
		print("VISUAL_SHADER_CALLBACK_WIDTHS_RESULT unavailable")
		quit(1)
		return
	var ordinary := _observe(script, [1, 1, 1, 1]) == [true, true, true, 1]
	var absent := _observe(script, [0, 0, 0, 0]) == [false, false, false, 0]
	var min_signed := _observe(script, [1, 1, 1, -2147483648]) == [true, true, true, -2147483648]
	var max_signed := _observe(script, [1, 1, 1, 2147483647]) == [true, true, true, 2147483647]
	var csharp := "--csharp" in OS.get_cmdline_user_args()
	var refusals := PackedStringArray()
	if not csharp:
		for invalid in [WRAP + 1, -WRAP + 1]:
			refusals.append(str(_observe(script, [invalid, 1, 1, 1]) == [false, true, true, 1]))
			refusals.append(str(_observe(script, [1, invalid, 1, 1]) == [true, false, true, 1]))
			refusals.append(str(_observe(script, [1, 1, invalid, 1]) == [true, true, false, 1]))
			refusals.append(str(_observe(script, [1, 1, 1, invalid]) == [true, true, true, 0]))
	var recovered := _observe(script, [1, 1, 1, 1]) == [true, true, true, 1]
	print("VISUAL_SHADER_CALLBACK_WIDTHS_SHARED ordinary=", ordinary, " absent=", absent,
		" min_signed=", min_signed, " max_signed=", max_signed, " recovered=", recovered)
	print("VISUAL_SHADER_CALLBACK_WIDTHS_REFUSALS ", "typed" if csharp else ",".join(refusals))
	var passed := ordinary and absent and min_signed and max_signed and recovered
	passed = passed and (csharp or refusals.count("true") == 8)
	print("VISUAL_SHADER_CALLBACK_WIDTHS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

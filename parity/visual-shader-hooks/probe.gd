extends SceneTree

const SOURCE := "res://scripts/kotlin_visual_shader_hooks.kt"
const STAGE := VisualShader.TYPE_FRAGMENT
const NODE_ID := 2

func _initialize() -> void:
	_probe.call_deferred()

func _graph(node: VisualShaderNodeCustom) -> VisualShader:
	var shader := VisualShader.new()
	shader.mode = Shader.MODE_CANVAS_ITEM
	shader.add_node(STAGE, node, Vector2.ZERO, NODE_ID)
	if shader.connect_nodes(STAGE, NODE_ID, 0, 0, 1) != OK:
		return null
	return shader

func _source_matches(shader: VisualShader, strength: String) -> bool:
	var source := shader.get_code()
	var global_at := source.find("const float PARITY_OPTION_ALPHA = %s;" % strength)
	var fragment_at := source.find("void fragment()")
	var function_at := source.find("COLOR.rgb = vec3(PARITY_OPTION_ALPHA); // parity_fragment_hook")
	var assignment_at := source.find("COLOR.a =")
	return (global_at >= 0 and fragment_at > global_at and function_at > fragment_at
		and assignment_at > function_at and source.count("parity_fragment_hook") == 1)

func _probe() -> void:
	var script := load(SOURCE) as Script
	var stock_node := script.new() as VisualShaderNodeCustom if script and script.can_instantiate() else null
	var selected_node := script.new() as VisualShaderNodeCustom if stock_node else null
	if selected_node == null:
		print("VISUAL_SHADER_HOOKS_RESULT failures=1 mount=false")
		quit(1)
		return
	selected_node.set("properties", "0,1;")
	var stock := _graph(stock_node)
	var selected := _graph(selected_node)
	if stock == null or selected == null:
		print("VISUAL_SHADER_HOOKS_RESULT failures=1 graph=false")
		quit(1)
		return
	var options: bool = stock_node.call("options_requested") == true and selected_node.call("options_requested") == true
	var default_choice := stock_node.get_option_index(0) == 0 and _source_matches(stock, "0.2")
	var selected_choice := selected_node.get_option_index(0) == 1 and _source_matches(selected, "0.8")
	var path := "user://visual-shader-hooks-%s.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(selected, path) == OK
	var restored := ResourceLoader.load(path, "VisualShader", ResourceLoader.CACHE_MODE_IGNORE) as VisualShader if saved else null
	var erased_file := DirAccess.remove_absolute(path) == OK if saved else false
	var restored_node := restored.get_node(STAGE, NODE_ID) as VisualShaderNodeCustom if restored else null
	var persisted: bool = restored_node != null and restored_node != selected_node and restored_node.get_option_index(0) == 1 \
		and restored_node.call("options_requested") == true and erased_file and _source_matches(restored, "0.8")
	var refs := [weakref(stock_node), weakref(selected_node)]
	stock.remove_node(STAGE, NODE_ID)
	selected.remove_node(STAGE, NODE_ID)
	if restored_node != null:
		refs.append(weakref(restored_node))
		restored.remove_node(STAGE, NODE_ID)
	var removed := (not "PARITY_OPTION_ALPHA" in selected.get_code() and not "PARITY_OPTION_ALPHA" in stock.get_code()
		and restored != null and not "PARITY_OPTION_ALPHA" in restored.get_code())
	stock_node = null
	selected_node = null
	restored_node = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame
	var released := refs.size() == 3
	for reference: WeakRef in refs:
		released = released and reference.get_ref() == null
	print("VISUAL_SHADER_HOOKS_SHARED options=", options, " default=", default_choice, " selected=", selected_choice,
		" persisted=", persisted, " removed=", removed, " released=", released)
	var passed: bool = options and default_choice and selected_choice and persisted and removed and released
	print("VISUAL_SHADER_HOOKS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

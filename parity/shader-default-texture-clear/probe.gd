@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const SAMPLER := &"layers"
const SOURCE := "shader_type canvas_item; uniform sampler2D layers[2]; void fragment() { COLOR = texture(layers[0], UV); }"

func _enter_tree() -> void:
	verify.call_deferred()

func texture_id(shader: Shader, index: int) -> int:
	var texture := shader.get_default_texture_parameter(SAMPLER, index)
	return 0 if texture == null else texture.get_instance_id()

func clear_default(adapter: EditorPlugin, shader: Shader, index: int) -> void:
	if adapter != null:
		adapter.call("clear_default", shader, index)
	else:
		shader.set_default_texture_parameter(SAMPLER, null, index)

func roundtrip(shader: Shader, extension: String) -> bool:
	var path := "user://kotlin-parity-shader-defaults." + extension
	if ResourceSaver.save(shader, path) != OK:
		return false
	var reloaded := ResourceLoader.load(path, "Shader", ResourceLoader.CACHE_MODE_IGNORE) as Shader
	DirAccess.remove_absolute(path)
	return reloaded != null and reloaded != shader and reloaded.code == SOURCE and \
		texture_id(reloaded, 0) == 0 and texture_id(reloaded, 1) == 0

func make_texture() -> ImageTexture:
	return ImageTexture.create_from_image(Image.create_empty(2, 2, false, Image.FORMAT_RGBA8))

func verify() -> void:
	for frame in 120:
		await get_tree().process_frame
	var adapter: EditorPlugin
	if not SCRIPT.is_empty():
		var script := load(SCRIPT) as Script
		if script == null or not script.is_tool() or not script.can_instantiate():
			print("CSHARP_SHADER_DEFAULT_TEXTURE_CLEAR script=false")
			get_tree().quit(1)
			return
		adapter = EditorPlugin.new()
		adapter.set_script(script)
		add_child(adapter)
	var shader := Shader.new()
	shader.code = SOURCE
	var initial := texture_id(shader, 0) == 0 and texture_id(shader, 1) == 0
	var first := make_texture()
	var second := make_texture()
	var first_id := first.get_instance_id()
	var second_id := second.get_instance_id()
	if adapter != null:
		adapter.call("bind_defaults", shader, first, second)
	else:
		shader.set_default_texture_parameter(SAMPLER, first)
		shader.set_default_texture_parameter(SAMPLER, second, 1)
	first = null
	second = null
	var installed := texture_id(shader, 0) == first_id and texture_id(shader, 1) == second_id
	var retained := is_instance_id_valid(first_id) and is_instance_id_valid(second_id)
	clear_default(adapter, shader, 0)
	clear_default(adapter, shader, 0)
	var isolated := texture_id(shader, 0) == 0 and texture_id(shader, 1) == second_id
	var released := not is_instance_id_valid(first_id) and is_instance_id_valid(second_id)
	var runtime_only := roundtrip(shader, "tres") and roundtrip(shader, "res")
	var replacement := make_texture()
	var replacement_id := replacement.get_instance_id()
	if adapter != null:
		adapter.call("bind_default", shader, replacement)
	else:
		shader.set_default_texture_parameter(SAMPLER, replacement)
	replacement = null
	var rebound := texture_id(shader, 0) == replacement_id and texture_id(shader, 1) == second_id
	clear_default(adapter, shader, 1)
	var reverse_clear := not is_instance_id_valid(second_id) and texture_id(shader, 1) == 0 and \
		texture_id(shader, 0) == replacement_id
	shader = null
	var disposed := not is_instance_id_valid(replacement_id)
	if adapter != null:
		adapter.free()
	print("CSHARP_SHADER_DEFAULT_TEXTURE_CLEAR initial=", initial, " installed=", installed, " retained=", retained,
		" isolated=", isolated, " released=", released, " runtime_only=", runtime_only,
		" rebound=", rebound, " reverse_clear=", reverse_clear, " disposed=", disposed)
	get_tree().quit(0 if initial and installed and retained and isolated and released and runtime_only and rebound and reverse_clear and disposed else 1)

extends Node

const SCRIPT_2D := "res://scripts/kotlin_custom_texture.kt"
const SCRIPT_LAYERED := "res://scripts/kotlin_texture_layered_probe.kt"


func _ready() -> void:
	var two: Texture2D = load(SCRIPT_2D).new()
	var layered: TextureLayered = load(SCRIPT_LAYERED).new()
	var ids: Array[int] = []
	var passed := two != null and layered != null and DisplayServer.get_name() == "headless"
	for count in range(3):
		var image: Image = two.get_image() if two != null else null
		passed = _verify_image(image, Vector2i(4, 2), Color(0, 0, 0, 0), ids) and passed
	var layers := [0, 1, 0, 5]
	for index in layers:
		var image: Image = layered.get_layer_data(index) if layered != null else null
		var color := Color.BLUE if index % 2 == 0 else Color.YELLOW
		passed = _verify_image(image, Vector2i(4, 4), color, ids) and passed
	var refused := layered != null and layered.get_layer_data(-1) == null and layered.get_layer_data(6) == null
	var scoped := _check_borrowed(two)
	for frame in range(8):
		await get_tree().process_frame
	var live := _live_count(ids)
	var owners_alive := is_instance_valid(two) and is_instance_valid(layered)
	two = null
	layered = null
	for frame in range(8):
		await get_tree().process_frame
	var after_dispose := _live_count(ids)
	print("CPU_TEXTURE_HANDOFF pixels=", passed, " count=", ids.size(), " live=", live, " owners_alive=", owners_alive,
		" layer_bounds=", refused, " after_dispose=", after_dispose)
	passed = passed and scoped and ids.size() == 7 and live == 0 and owners_alive and refused and after_dispose == 0
	print("CPU_TEXTURE_HANDOFF_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)


func _verify_image(image: Image, size: Vector2i, color: Color, ids: Array[int]) -> bool:
	if image == null or ids.has(image.get_instance_id()):
		return false
	ids.append(image.get_instance_id())
	if image.get_size() != size or image.get_format() != Image.FORMAT_RGBA8 or image.get_pixel(0, 0) != color:
		return false
	var png := image.save_png_to_buffer()
	var reloaded := Image.new()
	return not png.is_empty() and reloaded.load_png_from_buffer(png) == OK and reloaded.get_size() == size \
		and reloaded.get_pixel(0, 0) == color


func _live_count(ids: Array[int]) -> int:
	var result := 0
	for id in ids:
		if is_instance_id_valid(id):
			result += 1
	return result


func _check_borrowed(texture: Texture2D) -> bool:
	if texture == null or not texture.has_method(&"kotlin_set_borrowed_image"):
		return true
	var image := Image.create_empty(2, 2, false, Image.FORMAT_RGBA8)
	var id := image.get_instance_id()
	texture.call(&"kotlin_set_borrowed_image", image)
	var rejected: bool = texture.get_image() == null and is_instance_id_valid(id)
	texture.call(&"kotlin_set_borrowed_image", null)
	image = null
	var released := not is_instance_id_valid(id)
	print("CPU_TEXTURE_SCOPE borrowed_rejected=", rejected, " caller_released=", released)
	return rejected and released

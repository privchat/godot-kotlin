extends SceneTree

const EXPECTED := [17, 34, 51, 191]

func _initialize() -> void:
	_probe.call_deferred()

func _write_fixture(path: String, magic: int) -> bool:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return false
	file.store_buffer(PackedByteArray([75, 80, magic]) + PackedByteArray(EXPECTED))
	var wrote := file.get_error() == OK
	file.close()
	return wrote

func _decoded(image: Image, path: String) -> bool:
	return image.load(path) == OK and image.get_size() == Vector2i.ONE 		and image.get_format() == Image.FORMAT_RGBA8 and image.get_data() == PackedByteArray(EXPECTED)

func _probe() -> void:
	var valid := "user://parity-loader-valid-%d.kpix" % OS.get_process_id()
	var corrupt := "user://parity-loader-corrupt-%d.kpix" % OS.get_process_id()
	var wrote := _write_fixture(valid, 49) and _write_fixture(corrupt, 48)
	var loader := ImageFormatLoaderExtension.new()
	loader.set_script(load("res://scripts/kotlin_image_format_loader.kt"))
	var mounted := loader.get_script() != null and loader.has_method("install") and loader.has_method("uninstall")
	if not wrote or not mounted:
		DirAccess.remove_absolute(valid)
		DirAccess.remove_absolute(corrupt)
		print("IMAGE_LOADER_RESULT failures=1 cause=fixture")
		quit(1)
		return

	var dimensions: bool = loader.call("kotlin_image_dimensions")
	var width_refusal := true
	if loader.has_method("kotlin_image_refuse_large_inputs"):
		width_refusal = loader.call("kotlin_image_refuse_large_inputs")
		print("IMAGE_INT32_KOTLIN refused_without_mutation=", width_refusal)
	print("IMAGE_INT32_SHARED dimensions=", dimensions)
	var id := loader.get_instance_id()
	var baseline := loader.get_reference_count()
	var image := Image.new()
	var image_refs := image.get_reference_count()
	var unavailable := image.load(valid) == ERR_FILE_UNRECOGNIZED
	loader.call("install")
	loader.call("install")
	var held := loader.get_reference_count() == baseline + 1
	var decoded := _decoded(image, valid)
	var invalid_image := Image.new()
	var rejected := invalid_image.load(corrupt) == ERR_FILE_CORRUPT and invalid_image.is_empty()
	var immediate := image.get_reference_count() == image_refs
	if loader.has_method("release_image_wrapper"):
		loader.call("release_image_wrapper", image)
	var image_refs_released := image.get_reference_count() == image_refs and image.get_data() == PackedByteArray(EXPECTED)
	loader.call("uninstall")
	loader.call("uninstall")
	var removed := loader.get_reference_count() == baseline and Image.new().load(valid) == ERR_FILE_UNRECOGNIZED
	loader.call("install")
	var reloaded := Image.new()
	var reinstalled := _decoded(reloaded, valid)
	loader.call("uninstall")
	if loader.has_method("release_image_wrapper"):
		loader.call("release_image_wrapper", invalid_image)
		loader.call("release_image_wrapper", reloaded)
	var counted: bool = loader.call("kotlin_state") == "script=KotlinImageFormatLoader installed=false recognized=true loaded=2 rejected=1"
	var disposes := loader.has_method("release_loader_wrapper")
	if disposes:
		loader.call("release_loader_wrapper")
	loader = null
	var freed := not is_instance_id_valid(id)
	var fixtures_removed := DirAccess.remove_absolute(valid) == OK
	fixtures_removed = DirAccess.remove_absolute(corrupt) == OK and fixtures_removed
	print("IMAGE_LOADER_LIFETIME immediate_image_release=", immediate, " managed_dispose=", disposes)
	print("IMAGE_LOADER_SHARED unavailable=", unavailable, " held=", held, " decoded=", decoded, " rejected=", rejected,
		" image_refs_released=", image_refs_released, " removed=", removed, " reinstalled=", reinstalled, " counted=", counted,
		" freed=", freed, " fixtures_removed=", fixtures_removed)
	var passed := unavailable and held and decoded and rejected and image_refs_released and removed and reinstalled 		and counted and freed and fixtures_removed
	passed = passed and dimensions and width_refusal
	print("IMAGE_LOADER_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

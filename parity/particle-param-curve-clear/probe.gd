@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const ANGULAR := ParticleProcessMaterial.PARAM_ANGULAR_VELOCITY
const SCALE := ParticleProcessMaterial.PARAM_SCALE_OVER_VELOCITY
var schema_events := 0

func _enter_tree() -> void:
	verify.call_deferred()

func texture_id(value: Texture2D) -> int:
	return 0 if value == null else value.get_instance_id()

func ids(material: ParticleProcessMaterial) -> Array[int]:
	return [texture_id(material.get_param_texture(ANGULAR)), texture_id(material.get_param_texture(SCALE))]

func install(adapter: EditorPlugin, material: ParticleProcessMaterial, angular: CurveTexture, scaling: CurveTexture) -> void:
	if adapter != null:
		adapter.call("install_curves", material, angular, scaling)
	else:
		material.set_param_texture(ANGULAR, angular)
		material.set_param_texture(SCALE, scaling)

func clear_scale(adapter: EditorPlugin, material: ParticleProcessMaterial) -> void:
	if adapter != null:
		adapter.call("clear_scale", material)
	else:
		material.set_param_texture(SCALE, null)

func roundtrip(material: ParticleProcessMaterial, serial: String) -> bool:
	var path := "user://kotlin-parity-particle-curves." + serial
	if ResourceSaver.save(material, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "ParticleProcessMaterial", ResourceLoader.CACHE_MODE_IGNORE) as ParticleProcessMaterial
	DirAccess.remove_absolute(path)
	if loaded == null or loaded == material or loaded.get_param_texture(SCALE) != null:
		return false
	var angular := loaded.get_param_texture(ANGULAR) as CurveTexture
	return angular != null and angular.curve != null and angular.curve.point_count > 0

func make_texture() -> CurveTexture:
	var texture := CurveTexture.new()
	texture.curve = Curve.new()
	texture.curve.add_point(Vector2(0.0, 0.25))
	texture.curve.add_point(Vector2(1.0, 0.75))
	return texture

func watch_schema() -> void:
	schema_events += 1

func verify() -> void:
	for frame in 120:
		await get_tree().process_frame
	var adapter: EditorPlugin
	if not SCRIPT.is_empty():
		var script := load(SCRIPT) as Script
		if script == null or not script.is_tool() or not script.can_instantiate():
			print("CSHARP_PARTICLE_PARAM_CLEAR script=false")
			get_tree().quit(1)
			return
		adapter = EditorPlugin.new()
		adapter.set_script(script)
		add_child(adapter)
	var material := ParticleProcessMaterial.new()
	var initial := ids(material) == [0, 0]
	material.property_list_changed.connect(watch_schema)
	var angular := make_texture()
	var scaling := make_texture()
	var angular_id := angular.get_instance_id()
	var scale_id := scaling.get_instance_id()
	install(adapter, material, angular, scaling)
	var installed := ids(material) == [angular_id, scale_id] and \
		texture_id(material.get("angular_velocity_curve")) == angular_id and \
		texture_id(material.get("scale_over_velocity_curve")) == scale_id
	angular = null
	scaling = null
	var ownership := is_instance_id_valid(angular_id) and is_instance_id_valid(scale_id)
	var old_events := schema_events
	clear_scale(adapter, material)
	var cleared := ids(material) == [angular_id, 0] and material.get("scale_over_velocity_curve") == null
	var refreshed := schema_events == old_events + 1
	var released := not is_instance_id_valid(scale_id) and is_instance_id_valid(angular_id)
	var persisted := roundtrip(material, "tres") and roundtrip(material, "res")
	var replacement := make_texture()
	var replacement_id := replacement.get_instance_id()
	if adapter != null:
		adapter.call("rebind_scale", material, replacement)
	else:
		material.set_param_texture(SCALE, replacement)
	replacement = null
	var rebound := ids(material) == [angular_id, replacement_id] and is_instance_id_valid(replacement_id)
	material = null
	var disposed := not is_instance_id_valid(replacement_id) and not is_instance_id_valid(angular_id)
	if adapter != null:
		adapter.free()
	print("CSHARP_PARTICLE_PARAM_CLEAR initial=", initial, " installed=", installed, " ownership=", ownership,
		" cleared=", cleared, " refreshed=", refreshed, " released=", released, " persisted=", persisted,
		" rebound=", rebound, " disposed=", disposed)
	get_tree().quit(0 if initial and installed and ownership and cleared and refreshed and released and persisted and rebound and disposed else 1)

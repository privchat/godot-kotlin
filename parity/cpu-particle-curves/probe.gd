@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
const SPEED := 0
const DAMPING := 6

func _enter_tree() -> void:
	verify.call_deferred()

func set_curve(adapter: EditorPlugin, particles: Node, which: int, curve: Curve) -> void:
	if adapter == null:
		particles.call("set_param_curve", which, curve)
	elif particles is CPUParticles2D:
		adapter.call("set_curve_2d", particles, which, curve)
	else:
		adapter.call("set_curve_3d", particles, which, curve)

func curve_id(particles: Node, which: int) -> int:
	var curve := particles.call("get_param_curve", which) as Curve
	return 0 if curve == null else curve.get_instance_id()

func make_curve(value: float) -> Curve:
	var curve := Curve.new()
	curve.add_point(Vector2(0.0, value))
	curve.add_point(Vector2(1.0, value))
	return curve

func roundtrip(particles: Node, extension: String) -> bool:
	var packed := PackedScene.new()
	if packed.pack(particles) != OK:
		return false
	var path := "user://cpu-particle-curve-%s.%s" % [particles.get_class(), extension]
	if ResourceSaver.save(packed, path) != OK:
		return false
	var reloaded := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	DirAccess.remove_absolute(path)
	if reloaded == null:
		return false
	var instance := reloaded.instantiate()
	var curve := instance.call("get_param_curve", DAMPING) as Curve
	var ok := instance.get_class() == particles.get_class() and curve_id(instance, SPEED) == 0 and \
		curve != null and curve.point_count == 2 and is_equal_approx(curve.sample(0.5), 0.75)
	instance.free()
	return ok

func verify_dimension(adapter: EditorPlugin, particles: Node) -> bool:
	var dimension := particles.get_class()
	particles.name = "Particles"
	particles.set("emitting", false)
	var initial := curve_id(particles, SPEED) == 0 and curve_id(particles, DAMPING) == 0
	var first := make_curve(0.25)
	var second := make_curve(0.75)
	var first_id := first.get_instance_id()
	var second_id := second.get_instance_id()
	set_curve(adapter, particles, SPEED, first)
	set_curve(adapter, particles, DAMPING, second)
	first = null
	second = null
	var retained := curve_id(particles, SPEED) == first_id and curve_id(particles, DAMPING) == second_id
	set_curve(adapter, particles, SPEED, null)
	set_curve(adapter, particles, SPEED, null)
	var isolated := curve_id(particles, SPEED) == 0 and curve_id(particles, DAMPING) == second_id
	var released := not is_instance_id_valid(first_id) and is_instance_id_valid(second_id)
	var saved := roundtrip(particles, "tscn") and roundtrip(particles, "scn")
	var replacement := make_curve(0.5)
	var replacement_id := replacement.get_instance_id()
	set_curve(adapter, particles, SPEED, replacement)
	replacement = null
	var rebound := curve_id(particles, SPEED) == replacement_id and curve_id(particles, DAMPING) == second_id
	set_curve(adapter, particles, DAMPING, null)
	var reverse := curve_id(particles, SPEED) == replacement_id and curve_id(particles, DAMPING) == 0 and \
		not is_instance_id_valid(second_id)
	particles.free()
	var disposed := not is_instance_id_valid(replacement_id)
	print("CSHARP_CPU_PARTICLE_CURVES type=", dimension, " initial=", initial, " retained=", retained,
		" isolated=", isolated, " released=", released, " saved=", saved, " rebound=", rebound,
		" reverse=", reverse, " disposed=", disposed)
	return initial and retained and isolated and released and saved and rebound and reverse and disposed

func verify() -> void:
	for frame in 120:
		await get_tree().process_frame
	var adapter: EditorPlugin
	if not SCRIPT.is_empty():
		var script := load(SCRIPT) as Script
		if script == null or not script.is_tool() or not script.can_instantiate():
			print("CSHARP_CPU_PARTICLE_CURVES script=false")
			get_tree().quit(1)
			return
		adapter = EditorPlugin.new()
		adapter.set_script(script)
		add_child(adapter)
	var two_dimensional := verify_dimension(adapter, CPUParticles2D.new())
	var three_dimensional := verify_dimension(adapter, CPUParticles3D.new())
	if adapter != null:
		adapter.free()
	get_tree().quit(0 if two_dimensional and three_dimensional else 1)

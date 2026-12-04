extends SceneTree

func _initialize() -> void:
	call_deferred("_probe")

func _probe() -> void:
	var script := load("res://scripts/kotlin_triangle_mesh_hits.kt")
	if script == null or not script.can_instantiate():
		quit(1)
		return
	var host := Node.new()
	host.set_script(script)
	root.add_child(host)
	var mesh := TriangleMesh.new()
	var empty: bool = host.call("miss", mesh)
	var built := mesh.create_from_faces(PackedVector3Array([
		Vector3(0, 0, 0), Vector3(2, 0, 0), Vector3(0, 2, 0),
		Vector3(4, 0, 0), Vector3(6, 0, 0), Vector3(4, 2, 0),
	]))
	var hits: bool = host.call("read_hits", mesh)
	var legacy := mesh.intersect_ray(Vector3(0.25, 0.25, 3), Vector3(0, 0, -1)) == {
		"position": Vector3(0.25, 0.25, 0), "normal": Vector3(0, 0, 1), "face_index": 0,
	}
	var invalid := true
	if host.has_method("invalid"):
		invalid = host.call("invalid", mesh)
		print("TRIANGLE_MESH_HITS_NATIVE invalid=", invalid)
	var rebuilt := mesh.create_from_faces(PackedVector3Array([
		Vector3(12, 0, 0), Vector3(14, 0, 0), Vector3(12, 2, 0),
	]))
	var missed: bool = host.call("miss", mesh)
	var retained: bool = host.call("original_hits")
	var reference: WeakRef = weakref(mesh)
	mesh = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var lifetime := Node.new()
		lifetime.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _i in range(3):
			lifetime.call("CollectWrappers")
			await process_frame
		lifetime.free()
	var freed := reference.get_ref() == null
	var detached: bool = host.call("original_hits")
	host.free()
	print("TRIANGLE_MESH_HITS_SHARED empty=", empty, " built=", built, " hits=", hits, " legacy=", legacy,
		" rebuilt=", rebuilt, " missed=", missed, " retained=", retained, " freed=", freed, " detached=", detached)
	var passed := empty and built and hits and legacy and invalid and rebuilt and missed and retained and freed and detached
	print("TRIANGLE_MESH_HITS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

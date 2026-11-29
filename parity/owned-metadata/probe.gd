extends SceneTree

const SOURCE := "res://scripts/kotlin_owned_metadata.kt"

func _initialize() -> void:
	_probe.call_deferred()

func _install(source: Node, target: Node) -> WeakRef:
	var resource := Gradient.new()
	source.set_meta(&"resource", resource)
	source.set_meta(&"action", Callable(target, &"set_name"))
	source.set_meta(&"empty", Callable())
	source.set_meta(&"target", target)
	return weakref(resource)

func _clear(source: Node) -> void:
	for name: StringName in [&"resource", &"action", &"empty", &"target"]:
		source.remove_meta(name)

func _collect() -> void:
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame

func _probe() -> void:
	var script := load(SOURCE) as Script
	var owner := script.new() as Node if script and script.can_instantiate() else null
	if owner == null:
		print("OWNED_METADATA_RESULT failures=1 mount=false")
		quit(1)
		return
	var source := Node.new()
	var target := Node.new()
	target.name = "Original"
	var first := _install(source, target)
	var refused := true
	if not "--shared" in OS.get_cmdline_user_args():
		refused = owner.call("refuse_ownerless", source) == true
		print("OWNED_METADATA_KOTLIN ownerless_refused=", refused)
	var retained: bool = owner.call("retain_metadata", source)
	_clear(source)
	await _collect()
	var survived := first.get_ref() != null
	var invoked: bool = owner.call("invoke_metadata") and target.name == &"MetadataInvoked"
	var early: bool = owner.call("release_metadata")
	await _collect()
	var released := early and first.get_ref() == null

	var second := _install(source, target)
	var reacquired: bool = owner.call("retain_metadata", source)
	_clear(source)
	owner.free()
	owner = null
	await _collect()
	var dropped := reacquired and second.get_ref() == null
	source.free()
	target.free()
	print("OWNED_METADATA_SHARED retained=", retained, " survived=", survived, " invoked=", invoked,
		" released=", released, " owner_drop=", dropped)
	var passed := retained and survived and invoked and released and dropped and refused
	print("OWNED_METADATA_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

extends SceneTree

func _initialize() -> void:
	var authored := Node3D.new()
	authored.position = Vector3(1, 2, 3)
	var authored_id := authored.get_instance_id()
	var nested: Dictionary[Node3D, String] = {authored: "node-key"}
	var source := {nested: "dictionary"}
	var safe := bytes_to_var(var_to_bytes({{authored: "node-key"}: "dictionary"})) as Dictionary
	var safe_inner: Dictionary = safe.keys()[0]
	var safe_id: EncodedObjectAsID = safe_inner.keys()[0]
	var full := bytes_to_var_with_objects(var_to_bytes_with_objects(source)) as Dictionary
	var inner: Dictionary = full.keys()[0]
	var decoded: Node3D = inner.keys()[0]
	var decoded_id := decoded.get_instance_id()
	var lookup: bool = full.get({decoded: "node-key"}) == "dictionary"
	var owns_neither := authored_id != decoded_id and decoded.position == authored.position
	var safe_preserved := safe_id.get_object_id() == authored_id
	full.clear()
	inner.clear()
	var decoded_survived_clear := is_instance_id_valid(decoded_id)
	decoded.free()
	authored.free()
	var gone := not is_instance_id_valid(decoded_id) and not is_instance_id_valid(authored_id)
	print("BORROWED_COMPOUND_ENGINE safe_id=", safe_preserved, " full_lookup=", lookup,
		" distinct_instance=", owns_neither, " alive_after_clear=", decoded_survived_clear, " explicitly_freed=", gone)
	quit(0 if safe_preserved and lookup and owns_neither and decoded_survived_clear and gone else 1)
